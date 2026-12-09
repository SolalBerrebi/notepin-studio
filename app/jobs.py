"""Job queue: three lanes running in parallel, jobs within a lane run one at a time.

  io       downloads from Plaud
  compute  local transcription and model downloads (one model in memory at a time)
  claude   note generation / revision with Claude Code
"""

from __future__ import annotations

import asyncio
import json
import os
import signal
import subprocess
import sys
import threading
import time
import traceback
from pathlib import Path

from . import audio, db, engines, events, notes, plaud, profiles, settings, system, transcripts, writers

LANES = {"download": "io", "transcribe": "compute", "model": "compute", "note": "claude", "revise": "claude"}

_running: dict[int, object] = {}       # job id -> Popen | NoteRun
_cancelled: set[int] = set()
_pids: set[int] = set()
_last_pub: dict[int, float] = {}


class Cancelled(Exception):
    pass


# ---------------- public helpers ----------------

def enqueue(recording_id: str | None, kind: str, params: dict | None = None) -> int:
    jid = db.create_job(recording_id, kind, LANES[kind], params or {})
    if recording_id and kind == "transcribe":
        db.update_recording(recording_id, transcript_status="queued")
        publish_recording(recording_id)
    publish_job(jid, force=True)
    return jid


def cancel(jid: int) -> None:
    job = db.get_job(jid)
    if not job or job["status"] not in ("queued", "running"):
        return
    _cancelled.add(jid)
    if job["status"] == "queued":
        _finish(jid, "cancelled", stage="Annulé")
        _reset_recording_after(job)
        return
    obj = _running.get(jid)
    if isinstance(obj, subprocess.Popen) and obj.poll() is None:
        try:
            os.killpg(obj.pid, signal.SIGTERM)
        except (ProcessLookupError, PermissionError):
            obj.terminate()
    elif isinstance(obj, notes.NoteRun):
        obj.cancel()


def worker_pids() -> list[int]:
    return list(_pids)


def public_job(j: dict) -> dict:
    return {k: j.get(k) for k in (
        "id", "recording_id", "kind", "lane", "status", "stage", "progress", "detail",
        "params", "result", "error", "log", "created_at", "started_at", "finished_at")}


def publish_job(jid: int, force: bool = False) -> None:
    now = time.time()
    if not force and now - _last_pub.get(jid, 0) < 0.25:
        return
    _last_pub[jid] = now
    j = db.get_job(jid)
    if j:
        events.publish("job", public_job(j))


def publish_recording(rid: str) -> None:
    r = db.get_recording(rid)
    if r:
        events.publish("recording", r)


def _update(jid: int, publish: bool = True, **fields) -> None:
    db.update_job(jid, **fields)
    if publish:
        publish_job(jid, force="status" in fields)


def _log(jid: int, line: str) -> None:
    db.append_job_log(jid, line)
    events.publish("log", {"job_id": jid, "line": line})


def _finish(jid: int, status: str, **fields) -> None:
    db.update_job(jid, status=status, finished_at=time.time(), **fields)
    publish_job(jid, force=True)


def _check(jid: int) -> None:
    if jid in _cancelled:
        raise Cancelled()


def _reset_recording_after(job: dict) -> None:
    rid = job.get("recording_id")
    if rid and job["kind"] == "transcribe":
        r = db.get_recording(rid)
        if r and r["transcript_status"] in ("queued", "running"):
            db.update_recording(rid, transcript_status="done" if r.get("transcript_path") else "none")
            publish_recording(rid)


# ---------------- runners ----------------

def run_download(job: dict) -> dict:
    jid, rid = job["id"], job["recording_id"]
    rec = db.get_recording(rid)
    if rec["audio_status"] == "ready" and rec.get("audio_path") and Path(rec["audio_path"]).exists():
        return {"audio_path": rec["audio_path"], "skipped": True}
    db.update_recording(rid, audio_status="downloading")
    publish_recording(rid)
    _update(jid, stage="Lien de téléchargement Plaud", progress=0.02)

    def progress(done: int, total: int | None) -> None:
        _check(jid)
        mb = done / 2**20
        detail = f"{mb:.1f} Mo" + (f" sur {total / 2**20:.1f} Mo" if total else "")
        _update(jid, stage="Téléchargement de l'audio", progress=(done / total) if total else 0.5, detail=detail, publish=True)

    stem = settings.AUDIO_DIR / rid
    try:
        if settings.MOCK:
            path = plaud.mock_download(rid, stem, progress)
        else:
            async def link():
                async with plaud.client() as c:
                    return await c.audio_link(rid)
            info = asyncio.run(link())
            path = plaud.download(info["url"], info["mime"], stem, progress)
    except Exception:
        db.update_recording(rid, audio_status="error")
        publish_recording(rid)
        raise
    db.update_recording(rid, audio_status="ready", audio_path=str(path))
    publish_recording(rid)
    if job["params"].get("then_transcribe"):
        enqueue(rid, "transcribe", job["params"]["then_transcribe"])
    return {"audio_path": str(path), "bytes": path.stat().st_size}


def _spawn_worker(jid: int, payload: dict, on_event) -> None:
    jobfile = settings.DATA / f"worker-{jid}.json"
    jobfile.write_text(json.dumps(payload), "utf-8")
    proc = subprocess.Popen(
        [sys.executable, "-m", "app.transcribe_worker", str(jobfile)],
        cwd=settings.ROOT, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True,
        bufsize=1, start_new_session=True, env={**os.environ, "PYTHONUNBUFFERED": "1"},
    )
    _running[jid] = proc
    _pids.add(proc.pid)
    err_lines: list[str] = []

    def drain_err():
        for line in proc.stderr:  # type: ignore[union-attr]
            err_lines.append(line.rstrip())
            del err_lines[:-40]
    t = threading.Thread(target=drain_err, daemon=True)
    t.start()
    error_msg = None
    try:
        for line in proc.stdout:  # type: ignore[union-attr]
            try:
                ev = json.loads(line)
            except json.JSONDecodeError:
                continue
            if ev.get("event") == "error":
                error_msg = ev.get("message")
                _log(jid, "Erreur : " + (ev.get("trace") or ev.get("message") or "")[-600:])
            else:
                on_event(ev)
        code = proc.wait()
    finally:
        _pids.discard(proc.pid)
        _running.pop(jid, None)
        jobfile.unlink(missing_ok=True)
    _check(jid)
    if code != 0:
        tail = " | ".join(err_lines[-3:])
        raise RuntimeError(error_msg or f"Le moteur de transcription s'est arrêté (code {code}). {tail}")


def _download_event(jid: int, ev: dict, base: float = 0.0, span: float = 1.0) -> bool:
    k = ev.get("event")
    if k == "download":
        total = ev.get("total") or 0
        done = ev.get("done") or 0
        frac = min(done / total, 1.0) if total else 0
        _update(jid, stage="Téléchargement du modèle", progress=base + span * frac,
                detail=f"{done / 2**30:.2f} Go" + (f" sur {total / 2**30:.2f} Go" if total else ""))
        return True
    if k == "stage":
        _update(jid, stage=ev.get("label"), detail=None)
        _log(jid, ev.get("label", ""))
        return True
    return False


def run_model(job: dict) -> dict:
    jid = job["id"]
    key = job["params"]["model"]
    m = engines.lookup(key)
    if not m:
        raise RuntimeError(f"Modèle inconnu : {key}")
    _log(jid, f"Préparation de {m['label']}" if m["family"] == "apple" else f"Téléchargement de {m['label']} ({m['repo']})")
    _spawn_worker(jid, {"family": m["family"], "repo": m["repo"], "download_only": True},
                  lambda ev: _download_event(jid, ev))
    events.publish("models", None)
    return {"model": key}


def run_transcribe(job: dict) -> dict:
    jid, rid = job["id"], job["recording_id"]
    p = job["params"]
    s = settings.get()
    rec = db.get_recording(rid)
    lang = p.get("language") or rec.get("language") or s["default_language"]
    key = p.get("model") or engines.suggest(lang, s["language_models"], system.static_info()["ram_gb"],
                                            s["allow_heavy_models"], s["fallback_model"])
    m = engines.MODELS.get(key)
    if not m:
        raise RuntimeError(f"Modèle inconnu : {key}")
    hotwords = [w.strip() for w in (p.get("hotwords") if p.get("hotwords") is not None else (rec.get("hotwords") or "")).split(",") if w.strip()]
    diarize = profiles.wants_diarization(rec, p.get("diarize"))
    if diarize:
        # Participants' names are the words a meeting transcription most often gets wrong.
        known = {w.lower() for w in hotwords}
        hotwords += [n for n in profiles.participant_names(rec.get("participants")) if n.lower() not in known]
    db.update_recording(rid, transcript_status="running", language=lang, model=key)
    publish_recording(rid)

    # 1. audio
    if not (rec.get("audio_path") and Path(rec["audio_path"]).exists()):
        _update(jid, stage="Récupération de l'audio", progress=0.0)
        run_download({"id": jid, "recording_id": rid, "params": {}})
        rec = db.get_recording(rid)
    _check(jid)
    work = settings.WORK_DIR / rid
    (work / "chunks").mkdir(parents=True, exist_ok=True)
    _update(jid, stage="Préparation de l'audio (16 kHz mono)", progress=0.01, detail=None)
    wav = audio.to_wav16k(Path(rec["audio_path"]), work / "audio16k.wav")
    total = audio.duration_s(wav)
    if not rec.get("duration_ms"):
        db.update_recording(rid, duration_ms=int(total * 1000))
    _check(jid)

    # 2. who speaks when (meetings, calls, interviews)
    turns: list[dict] = []
    base = 0.03
    if diarize:
        turns = _diarize(jid, wav, work, total)
        base = 0.08
        _check(jid)

    # 3. chunks at silences (and between speaker turns)
    _update(jid, stage="Découpage aux silences", progress=base - 0.01)
    sil = audio.silences(wav)
    if turns:
        sil = sorted(sil + [(t["start"] - 0.2, t["start"] + 0.2) for t in turns[1:]])
    plan = audio.plan_chunks(total, sil, s["chunk_minutes"] * 60)
    out_dir = work / (f"text-{key}-{lang}-voix" if diarize else f"text-{key}-{lang}")
    out_dir.mkdir(exist_ok=True)
    chunks = []
    for i, (a, b) in enumerate(plan):
        cp = audio.cut(wav, a, b, work / "chunks" / f"{i:03d}.wav")
        ch = {"path": str(cp), "start": a, "end": b, "out": str(out_dir / f"{i:03d}.{'json' if diarize else 'txt'}")}
        if diarize:
            ch["turns"] = [[max(t["start"], a), min(t["end"], b), t["speaker"]]
                           for t in turns if t["end"] > a + 0.05 and t["start"] < b - 0.05]
        chunks.append(ch)
    _log(jid, f"{len(chunks)} segment(s), {audio.fmt_ts(total)} d'audio, {m['label']}, langue {lang}"
         + (f", {sum(len(c['turns']) for c in chunks)} tours de parole" if diarize else ""))

    # 4. worker
    state = {"done_s": 0.0, "wall": 0.0, "rt_audio": 0.0, "dl": False}
    timeline = {"plan": [[round(c["start"], 1), round(c["end"], 1)] for c in chunks],
                "total_s": round(total, 1), "done": [], "current": None, "model": key, "language": lang,
                "diarized": diarize}
    if diarize:
        timeline["speakers"] = len({t["speaker"] for t in turns if t["speaker"] >= 0})
    _update(jid, result=json.dumps(timeline))

    def on_event(ev: dict) -> None:
        k = ev.get("event")
        if _download_event(jid, ev):
            return
        if k == "loaded":
            _log(jid, f"Modèle chargé en {ev.get('seconds')} s" + (f", {ev['mem_gb']} Go en mémoire" if ev.get("mem_gb") else ""))
            _update(jid, stage="Transcription", progress=base)
        elif k == "chunk_start":
            timeline["current"] = ev["i"]
            _update(jid, stage=f"Transcription du segment {ev['i'] + 1} sur {ev['n']}", result=json.dumps(timeline))
        elif k == "chunk_done":
            state["done_s"] += ev.get("audio_s", 0)
            if not ev.get("skipped"):
                state["wall"] += ev.get("wall_s", 0)
                state["rt_audio"] += ev.get("audio_s", 0)
            timeline["done"].append(ev["i"])
            timeline["current"] = None
            frac = state["done_s"] / total if total else 1
            detail = f"{audio.fmt_ts(state['done_s'])} sur {audio.fmt_ts(total)}"
            if state["wall"] > 0:
                rtf = state["rt_audio"] / state["wall"]
                remain = (total - state["done_s"]) / rtf if rtf else 0
                timeline["rtf"] = round(rtf, 1)
                detail += f", {rtf:.1f}".replace(".", ",") + f"× plus vite que le temps réel, encore ~{max(1, round(remain / 60))} min"
            _update(jid, stage=f"Segment {ev['i'] + 1} sur {ev['n']} transcrit", progress=base + (0.97 - base) * frac,
                    detail=detail, result=json.dumps(timeline))
            if ev.get("finish") == "length":
                _log(jid, f"⚠ Segment {ev['i'] + 1} tronqué (limite de tokens atteinte)")
            if "loop_retry" in (ev.get("flags") or []):
                _log(jid, f"Segment {ev['i'] + 1} : répétitions détectées, passage relancé sur des extraits plus courts")
            if "loop_trimmed" in (ev.get("flags") or []):
                _log(jid, f"⚠ Segment {ev['i'] + 1} : répétitions du modèle supprimées, passage à vérifier")

    _spawn_worker(jid, {
        "family": m["family"], "repo": m["repo"], "language": lang,
        "hotwords": hotwords, "chunks": chunks, "piece_s": m.get("piece_s"),
    }, on_event)

    # 5. assemble
    _update(jid, stage="Assemblage de la transcription", progress=0.98)
    rec = db.get_recording(rid)
    if diarize:
        rows = []
        for ch in chunks:
            rows += json.loads(Path(ch["out"]).read_text("utf-8") or "[]")
        rows = transcripts.renumber(rows)
        data = {"version": 1, "model": key, "model_label": m["label"], "language": lang,
                "language_label": engines.LANGUAGES.get(lang, lang), "total_s": round(total, 1), "turns": rows}
        tpath = transcripts.write(rec, data)
        plain = [r["text"] for r in rows]
        voices = len({r["speaker"] for r in rows if r["speaker"] >= 0})
        db.update_recording(rid, transcript_status="done", transcript_path=str(tpath), num_speakers=voices)
        timeline["speakers"] = voices
        _log(jid, f"{voices} voix distinctes, {len(rows)} tours de parole")
    else:
        title = notes.recording_title(rec)
        md = [f"# Transcription — {title}", "",
              f"_Modèle : {m['label']} · langue : {engines.LANGUAGES.get(lang, lang)} · durée : {audio.fmt_ts(total)}_", ""]
        plain = []
        for ch in chunks:
            text = Path(ch["out"]).read_text("utf-8").strip()
            md += [f"## [{audio.fmt_ts(ch['start'])} – {audio.fmt_ts(ch['end'])}]", "", text, ""]
            plain.append(text)
        tpath = work / "transcript.md"
        tpath.write_text("\n".join(md), "utf-8")
        (work / "transcript.txt").write_text("\n\n".join(plain), "utf-8")
        transcripts.json_path(rid).unlink(missing_ok=True)
        db.update_recording(rid, transcript_status="done", transcript_path=str(tpath), num_speakers=None)
    publish_recording(rid)
    if p.get("then_note"):
        enqueue(rid, "note", p["then_note"])
    timeline.update(done=list(range(len(chunks))), current=None)
    return {**timeline, "transcript_path": str(tpath), "chars": sum(len(t) for t in plain)}


def _diarize(jid: int, wav: Path, work: Path, total: float) -> list[dict]:
    """Run (or reuse) the diarization of this recording and turn it into speaker turns."""
    key = settings.get().get("diarizer") or "nemotron-diarization"
    d = engines.DIARIZERS.get(key) or next(iter(engines.DIARIZERS.values()))
    out = work / f"diarization-{key}.json"
    if not (out.exists() and out.stat().st_mtime >= wav.stat().st_mtime):
        _update(jid, stage="Repérage des voix (qui parle quand)", progress=0.02, detail=None)
        _log(jid, f"Séparation des voix avec {d['label']}")
        if settings.MOCK:
            segs, pos, spk = [], 0.0, 0
            while pos < total:
                seg = min(total, pos + 25 + 15 * spk)
                segs.append({"start": pos, "end": seg, "speaker": spk})
                pos, spk = seg + 0.6, (spk + 1) % 3
            out.write_text(json.dumps(segs), "utf-8")
        else:
            def on_event(ev: dict) -> None:
                if _download_event(jid, ev, base=0.02, span=0.04):
                    return
                if ev.get("event") == "diarized":
                    _log(jid, f"{ev.get('speakers')} voix repérées en {ev.get('wall_s')} s")
            _spawn_worker(jid, {"family": "diarize", "repo": d["repo"], "wav": str(wav), "out": str(out)}, on_event)
            events.publish("models", None)
    segs = json.loads(out.read_text("utf-8"))
    return audio.speaker_turns(segs, total)


def run_note(job: dict) -> dict:
    jid, rid = job["id"], job["recording_id"]
    rec = db.get_recording(rid)
    p = {**profiles.note_defaults(rec), "note_language": settings.get()["note_language"],
         **{k: v for k, v in job["params"].items() if v}}
    if not rec.get("transcript_path") or not Path(rec["transcript_path"]).exists():
        raise RuntimeError("Pas encore de transcription pour cet enregistrement.")
    skills = {s["key"]: s for s in notes.list_skills()}
    if p["skill"] not in skills:
        raise RuntimeError(f"Skill introuvable : {p['skill']}")
    writer = writers.get(p.get("writer") or settings.get().get("writer"))
    writers.ready_or_raise(writer["key"])
    engine = writer["engine"]
    ws = notes.prepare_workspace(rec, p, engine)
    nid = db.create_note(recording_id=rid, job_id=jid, skill=p["skill"], format=p["format"],
                         template=p.get("template"), workdir=str(ws), status="running", writer=writer["key"])
    events.publish("note", db.get_note(nid))
    _update(jid, stage="Préparation du dossier de travail", progress=0.02, result=json.dumps({"note_id": nid}))
    runner = notes.NoteRun(jid, lambda **f: _update(jid, **f), lambda line: _log(jid, line), writer=writer["key"])
    _running[jid] = runner
    try:
        if settings.MOCK:
            _mock_claude(ws, runner)
        else:
            runner.run(ws, notes.build_prompt(p, rec, engine), fmt=p["format"])
        _check(jid)
        pdf, src = notes.publish_output(rec, p, ws, skills[p["skill"]]["label"])
    except BaseException:
        db.update_note(nid, status="error", session_id=runner.session_id)
        events.publish("note", db.get_note(nid))
        raise
    finally:
        _running.pop(jid, None)
    db.update_note(nid, status="done", pdf_path=str(pdf) if pdf else None, source_path=str(src) if src else None,
                   session_id=runner.session_id, cost_usd=runner.cost, tokens=runner.tokens)
    events.publish("note", db.get_note(nid))
    if runner.result_text:
        _log(jid, "✓ " + runner.result_text[:300])
    return {"note_id": nid, "pdf": str(pdf) if pdf else None, "cost_usd": runner.cost}


def run_revise(job: dict) -> dict:
    jid = job["id"]
    nid = job["params"]["note_id"]
    note = db.get_note(nid)
    if not note or not note.get("session_id"):
        raise RuntimeError("Cette note n'a pas de session Claude à reprendre.")
    rec = db.get_recording(note["recording_id"])
    ws = Path(note["workdir"])
    db.update_note(nid, status="running")
    events.publish("note", db.get_note(nid))
    writer = writers.get(note.get("writer") or "claude")
    if not settings.MOCK:
        writers.ready_or_raise(writer["key"])
    runner = notes.NoteRun(jid, lambda **f: _update(jid, **f), lambda line: _log(jid, line), writer=writer["key"])
    _running[jid] = runner
    if note["format"] != "pdf":
        target = "mets à jour notes.md"
    elif writer["engine"] == "claude":
        target = "recompile jusqu'à un PDF sans erreur"
    else:
        target = "mets à jour notes.tex (Notepin Studio s'occupe de la compilation)"
    prompt = (f"Retouche la note selon cette demande de l'utilisateur, puis {target} :\n\n"
              + job["params"]["feedback"].strip())
    try:
        if settings.MOCK:
            _mock_claude(ws, runner)
        else:
            runner.run(ws, prompt, resume=note["session_id"], fmt=note["format"])
        _check(jid)
        skills = {s["key"]: s for s in notes.list_skills()}
        label = skills.get(note["skill"], {}).get("label", note["skill"])
        pdf, src = notes.publish_output(rec, {"format": note["format"]}, ws, label)
    except BaseException:
        db.update_note(nid, status="done")
        events.publish("note", db.get_note(nid))
        raise
    finally:
        _running.pop(jid, None)
    db.update_note(nid, status="done", pdf_path=str(pdf) if pdf else note.get("pdf_path"),
                   session_id=runner.session_id or note["session_id"],
                   cost_usd=(note.get("cost_usd") or 0) + (runner.cost or 0))
    events.publish("note", db.get_note(nid))
    return {"note_id": nid}


def _mock_claude(ws: Path, runner: notes.NoteRun) -> None:
    """Simulated Claude run: compiles the bundled example so the full flow can be tested."""
    import shutil
    example = settings.SKILLS_DIR / notes.DESIGN_SKILL / "example.tex"
    preamble = settings.SKILLS_DIR / notes.DESIGN_SKILL / "preamble.tex"
    fake = [
        {"type": "system", "subtype": "init", "session_id": "mock-session", "model": "mock"},
        {"type": "assistant", "message": {"content": [{"type": "tool_use", "name": "Read", "input": {"file_path": str(ws / "CONTEXT.md")}}]}},
        {"type": "assistant", "message": {"content": [{"type": "tool_use", "name": "Skill", "input": {"skill": "cours-magistral"}}]}},
        {"type": "assistant", "message": {"content": [{"type": "tool_use", "name": "Read", "input": {"file_path": str(ws / "transcript.md")}}]}},
        {"type": "assistant", "message": {"content": [{"type": "text", "text": "Je structure le cours en 3 parties avec une figure de la sigmoïde."}]}},
        {"type": "assistant", "message": {"content": [{"type": "tool_use", "name": "Write", "input": {"file_path": str(ws / "notes.tex")}}]}},
        {"type": "assistant", "message": {"content": [{"type": "tool_use", "name": "Bash", "input": {"command": "latexmk -lualatex notes.tex"}}]}},
    ]
    for ev in fake:
        runner.handle(ev)
        time.sleep(0.4)
    shutil.copy(example, ws / "notes.tex")
    shutil.copy(preamble, ws / "preamble.tex")
    latex = system.latex_command()
    if latex:
        subprocess.run(latex[1], shell=True, cwd=ws, capture_output=True, timeout=300)
    runner.handle({"type": "result", "subtype": "success", "is_error": False,
                   "result": "Note de 4 pages avec 2 figures.", "total_cost_usd": 0.0, "session_id": "mock-session"})


RUNNERS = {"download": run_download, "transcribe": run_transcribe, "model": run_model,
           "note": run_note, "revise": run_revise}


def _lane_loop(lane: str) -> None:
    while True:
        job = db.next_queued(lane)
        if not job:
            time.sleep(0.8)
            continue
        jid = job["id"]
        _update(jid, status="running", started_at=time.time(), stage="Démarrage", progress=0.0)
        try:
            result = RUNNERS[job["kind"]](job)
            _finish(jid, "done", stage="Terminé", progress=1.0, detail=None, result=json.dumps(result or {}))
        except Cancelled:
            _finish(jid, "cancelled", stage="Annulé")
            _reset_recording_after(job)
        except Exception as e:
            if jid in _cancelled:
                _finish(jid, "cancelled", stage="Annulé")
            else:
                _log(jid, traceback.format_exc()[-1500:])
                _finish(jid, "error", stage="Erreur", error=str(e)[:800])
            _reset_recording_after(job)
            if job["kind"] == "transcribe" and job.get("recording_id") and jid not in _cancelled:
                db.update_recording(job["recording_id"], transcript_status="error")
                publish_recording(job["recording_id"])
        finally:
            _cancelled.discard(jid)


def start() -> None:
    for lane in ("io", "compute", "claude"):
        threading.Thread(target=_lane_loop, args=(lane,), daemon=True, name=f"lane-{lane}").start()
