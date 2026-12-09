"""FastAPI server: REST + Server-Sent Events + static UI.  Run: python -m app.main"""

from __future__ import annotations

import asyncio
import json
import shutil
import subprocess
import time
import uuid
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request, UploadFile
from fastapi.responses import FileResponse, HTMLResponse, PlainTextResponse, Response, StreamingResponse
from fastapi.staticfiles import StaticFiles

from . import (__version__, db, engines, events, jobs, keychain, notes, plaud, profiles, settings, support, system,
               transcripts, updater, writers)

SYNC_STATE: dict = {"ok": None, "at": None, "error": None, "auth_required": False,
                    "running": False, "user": None, "count": 0, "new": 0}
_sync_lock = asyncio.Lock()
_sync_wakeup: asyncio.Event | None = None


# ---------------- Plaud polling ----------------

async def sync_once() -> dict:
    async with _sync_lock:
        SYNC_STATE.update(running=True)
        events.publish("sync", SYNC_STATE)
        s = settings.get()
        since = int((time.time() - s["lookback_days"] * 86400) * 1000)
        try:
            async with plaud.client() as c:
                if not SYNC_STATE.get("user"):
                    try:
                        u = await c.current_user()
                        SYNC_STATE["user"] = u.get("name") or u.get("nickname") or u.get("email") or "connecté"
                    except plaud.PlaudError as e:
                        if e.auth_required:
                            raise
                recs = await c.list_recordings(since_ms=since)
            new = []
            for r in recs:
                if r.get("id") and db.upsert_recording(r):
                    new.append(r)
            _hide_deleted({r["id"] for r in recs if r.get("id")}, since)
            for r in new:
                events.publish("recording", db.get_recording(r["id"]))
                _auto_actions(r, s)
            SYNC_STATE.update(ok=True, error=None, auth_required=False, count=len(recs), new=len(new))
        except plaud.PlaudError as e:
            SYNC_STATE.update(ok=False, error=str(e), auth_required=e.auth_required)
        except Exception as e:  # network, npx, ...
            msg = str(e) or type(e).__name__
            SYNC_STATE.update(ok=False, error=msg[:400],
                              auth_required="authoriz" in msg.lower() or "login" in msg.lower())
        finally:
            SYNC_STATE.update(running=False, at=time.time())
            events.publish("sync", SYNC_STATE)
        return dict(SYNC_STATE)


def _hide_deleted(seen: set[str], since_ms: int) -> None:
    """Hide Plaud recordings that disappeared from Plaud, unless work was done on them here."""
    for row in db.list_recordings():
        if row.get("source") != "plaud" or row["id"] in seen:
            continue
        if not row.get("start_ms") or row["start_ms"] < since_ms:
            continue      # outside the sync window: not a deletion
        has_work = row.get("transcript_status") in ("done", "running", "queued") or any(
            n["recording_id"] == row["id"] for n in db.list_notes())
        if has_work or db.active_job_for(row["id"], "download"):
            continue
        db.update_recording(row["id"], hidden=1)
        events.publish("recording_removed", {"id": row["id"]})


def _auto_actions(r: dict, s: dict) -> None:
    long_enough = (r.get("duration_ms") or 0) >= s["auto_min_minutes"] * 60000
    if not (s["auto_download"] and long_enough):
        return
    params: dict = {}
    if s["auto_transcribe"]:
        t: dict = {"language": s["default_language"]}
        if s["auto_note"]:
            # Note type and format come from the recording's profile (lecture, meeting, call...).
            t["then_note"] = {"note_language": s["note_language"]}
        params["then_transcribe"] = t
    jobs.enqueue(r["id"], "download", params)


async def poller() -> None:
    global _sync_wakeup
    _sync_wakeup = asyncio.Event()
    await asyncio.sleep(1)
    while True:
        await sync_once()
        try:
            await asyncio.wait_for(_sync_wakeup.wait(), timeout=max(1, settings.get()["poll_minutes"]) * 60)
        except asyncio.TimeoutError:
            pass
        _sync_wakeup.clear()


async def stats_loop() -> None:
    while True:
        events.publish("stats", system.live(jobs.worker_pids()))
        await asyncio.sleep(2)


@asynccontextmanager
async def lifespan(app: FastAPI):
    settings.ensure_dirs()
    db.conn()
    events.bind_loop(asyncio.get_running_loop())
    jobs.start()
    tasks = [asyncio.create_task(poller()), asyncio.create_task(stats_loop())]
    if settings.get().get("remote_access") and not settings.MOCK:
        asyncio.get_running_loop().run_in_executor(None, _ensure_remote)
    yield
    for t in tasks:
        t.cancel()


def _ensure_remote() -> None:
    try:
        st = system.remote_status(settings.PORT)
        if st.get("installed") and st.get("running") and not st.get("serving"):
            system.remote_enable(settings.PORT)
    except Exception:
        pass


app = FastAPI(title="Notepin Studio", version=__version__, lifespan=lifespan)
app.mount("/static", StaticFiles(directory=settings.WEB_DIR), name="static")


# ---------------- state ----------------

def _models_payload() -> list[dict]:
    s = settings.get()
    return engines.catalogue(system.static_info()["ram_gb"], s["allow_heavy_models"])


@app.get("/", response_class=HTMLResponse)
def index() -> HTMLResponse:
    """Serve the page with versioned asset URLs, so an update is never hidden by the browser cache."""
    html = (settings.WEB_DIR / "index.html").read_text("utf-8")
    for name in ("app.js", "icons.js", "style.css"):
        f = settings.WEB_DIR / name
        if f.exists():
            html = html.replace(f"/static/{name}", f"/static/{name}?v={int(f.stat().st_mtime)}")
    return HTMLResponse(html, headers={"Cache-Control": "no-cache"})


@app.get("/manifest.webmanifest")
def manifest() -> FileResponse:
    return FileResponse(settings.WEB_DIR / "manifest.webmanifest", media_type="application/manifest+json")


@app.get("/apple-touch-icon.png")
@app.get("/apple-touch-icon-precomposed.png")
def touch_icon() -> FileResponse:
    return FileResponse(settings.WEB_DIR / "apple-touch-icon.png", media_type="image/png")


@app.get("/favicon.ico")
def favicon() -> FileResponse:
    return FileResponse(settings.WEB_DIR / "logo.svg", media_type="image/svg+xml")


@app.get("/api/state")
def state() -> dict:
    s = settings.get()
    return {
        "version": __version__,
        "mock": settings.MOCK,
        "recordings": db.list_recordings(),
        "jobs": [jobs.public_job(j) for j in db.recent_jobs()],
        "notes": db.list_notes(),
        "settings": s,
        "languages": engines.LANGUAGES,
        "models": _models_payload(),
        "skills": notes.list_skills(),
        "profiles": profiles.all_profiles(),
        "writers": writers.status(),
        "api_presets": writers.API_PRESETS,
        "templates": notes.list_templates(),
        "system": system.static_info(),
        "tools": system.tools(),
        "live": system.live(jobs.worker_pids()),
        "sync": SYNC_STATE,
        "login_command": plaud.login_command(),
        "output_dir": str(settings.OUTPUT_DIR),
        "service": __import__("os").environ.get("NOTEPIN_SERVICE") == "1",
    }


@app.get("/api/models")
def models() -> list[dict]:
    return _models_payload()


@app.get("/api/suggest")
def suggest(language: str) -> dict:
    s = settings.get()
    key = engines.suggest(language, s["language_models"], system.static_info()["ram_gb"],
                          s["allow_heavy_models"], s["fallback_model"])
    return {"model": key}


@app.get("/api/events")
async def sse(request: Request) -> StreamingResponse:
    q = events.subscribe()

    async def stream():
        try:
            yield "retry: 2000\n\n"
            while True:
                if await request.is_disconnected():
                    break
                try:
                    payload = await asyncio.wait_for(q.get(), timeout=15)
                    yield f"data: {payload}\n\n"
                except asyncio.TimeoutError:
                    yield ": ping\n\n"
        finally:
            events.unsubscribe(q)

    return StreamingResponse(stream(), media_type="text/event-stream",
                             headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"})


# ---------------- actions ----------------

@app.post("/api/sync")
async def sync_now() -> dict:
    return await sync_once()


@app.post("/api/plaud/login")
def plaud_login() -> dict:
    ok = plaud.open_login_terminal()
    return {"opened": ok, "command": plaud.login_command()}


@app.post("/api/recordings/{rid}")
async def edit_recording(rid: str, request: Request) -> dict:
    body = await request.json()
    allowed = {k: body[k] for k in ("title", "course", "hotwords", "language", "hidden", "profile", "participants", "diarize")
               if k in body}
    rec = db.get_recording(rid)
    if not rec:
        raise HTTPException(404)
    if "profile" in allowed and allowed["profile"] not in {p["key"] for p in profiles.all_profiles()}:
        raise HTTPException(400, "Type d'enregistrement inconnu.")
    if "diarize" in allowed:
        allowed["diarize"] = None if allowed["diarize"] is None else int(bool(allowed["diarize"]))
    db.update_recording(rid, **allowed)
    if {"title", "course"} & allowed.keys() and transcripts.json_path(rid).exists():
        transcripts.rerender(rid)
    jobs.publish_recording(rid)
    return db.get_recording(rid)


@app.get("/api/recordings/{rid}/speakers")
def speakers(rid: str) -> dict:
    rec = db.get_recording(rid)
    if not rec:
        raise HTTPException(404)
    return transcripts.summary(rec)


@app.post("/api/recordings/{rid}/speakers")
async def name_speakers(rid: str, request: Request) -> dict:
    """Name the detected voices: {"0": "Alex", "1": "Marie"}. An empty name goes back to "Intervenant N"."""
    body = await request.json()
    rec = db.get_recording(rid)
    if not rec:
        raise HTTPException(404)
    names = transcripts.names_of(rec)
    for k, v in (body or {}).items():
        v = str(v or "").strip()[:60]
        if v:
            names[str(int(k))] = v
        else:
            names.pop(str(int(k)), None)
    db.update_recording(rid, speakers=json.dumps(names, ensure_ascii=False))
    transcripts.rerender(rid)
    jobs.publish_recording(rid)
    return transcripts.summary(db.get_recording(rid))


@app.post("/api/recordings/{rid}/download")
def download(rid: str) -> dict:
    if not db.get_recording(rid):
        raise HTTPException(404)
    existing = db.active_job_for(rid, "download")
    return {"job_id": existing["id"] if existing else jobs.enqueue(rid, "download", {})}


@app.post("/api/recordings/{rid}/transcribe")
async def transcribe(rid: str, request: Request) -> dict:
    body = await request.json()
    rec = db.get_recording(rid)
    if not rec:
        raise HTTPException(404)
    if db.active_job_for(rid, "transcribe"):
        raise HTTPException(409, "Une transcription est déjà en cours pour cet enregistrement.")
    lang = body.get("language") or settings.get()["default_language"]
    model = body.get("model")
    if model and not engines.supports(model, lang):
        raise HTTPException(400, f"{engines.MODELS[model]['label']} ne gère pas cette langue.")
    if "hotwords" in body:
        db.update_recording(rid, hotwords=body["hotwords"])
    params = {"language": lang, "model": model, "hotwords": body.get("hotwords")}
    if body.get("diarize") is not None:
        params["diarize"] = bool(body["diarize"])
        db.update_recording(rid, diarize=int(bool(body["diarize"])))
    if body.get("then_note"):
        params["then_note"] = body["then_note"]
    return {"job_id": jobs.enqueue(rid, "transcribe", params)}


@app.post("/api/recordings/{rid}/notes")
async def make_note(rid: str, request: Request) -> dict:
    body = await request.json()
    rec = db.get_recording(rid)
    if not rec:
        raise HTTPException(404)
    if rec["transcript_status"] != "done":
        raise HTTPException(400, "Transcris d'abord l'enregistrement.")
    params = {k: body.get(k) for k in ("skill", "format", "template", "instructions", "note_language", "writer") if body.get(k)}
    return {"job_id": jobs.enqueue(rid, "note", params)}


@app.post("/api/notes/{nid}/revise")
async def revise(nid: int, request: Request) -> dict:
    body = await request.json()
    note = db.get_note(nid)
    if not note:
        raise HTTPException(404)
    if not (body.get("feedback") or "").strip():
        raise HTTPException(400, "Écris ce qu'il faut changer.")
    return {"job_id": jobs.enqueue(note["recording_id"], "revise", {"note_id": nid, "feedback": body["feedback"]})}


@app.post("/api/jobs/{jid}/cancel")
def cancel(jid: int) -> dict:
    jobs.cancel(jid)
    return {"ok": True}


@app.post("/api/models/{key}/download")
def model_download(key: str) -> dict:
    if not engines.lookup(key):
        raise HTTPException(404)
    return {"job_id": jobs.enqueue(None, "model", {"model": key})}


@app.get("/api/recordings/{rid}/transcript", response_class=PlainTextResponse)
def transcript(rid: str) -> str:
    rec = db.get_recording(rid)
    if not rec or not rec.get("transcript_path") or not Path(rec["transcript_path"]).exists():
        raise HTTPException(404)
    return Path(rec["transcript_path"]).read_text("utf-8")


@app.get("/api/recordings/{rid}/audio")
def recording_audio(rid: str) -> FileResponse:
    rec = db.get_recording(rid)
    if not rec or not rec.get("audio_path") or not Path(rec["audio_path"]).exists():
        raise HTTPException(404)
    return FileResponse(rec["audio_path"])


@app.get("/api/notes/{nid}/file")
def note_file(nid: int) -> FileResponse:
    note = db.get_note(nid)
    path = note and (note.get("pdf_path") or note.get("source_path"))
    if not path or not Path(path).exists():
        raise HTTPException(404)
    media = "application/pdf" if path.endswith(".pdf") else "text/plain; charset=utf-8"
    return FileResponse(path, media_type=media, filename=Path(path).name,
                        content_disposition_type="inline")


@app.post("/api/notes/{nid}/reveal")
def reveal(nid: int) -> dict:
    note = db.get_note(nid)
    path = note and (note.get("pdf_path") or note.get("source_path") or note.get("workdir"))
    if not path:
        raise HTTPException(404)
    try:
        subprocess.Popen(["open", "-R", path])
    except FileNotFoundError:
        pass
    return {"ok": True}


@app.post("/api/notes/{nid}/workdir")
def open_workdir(nid: int) -> dict:
    note = db.get_note(nid)
    if not note:
        raise HTTPException(404)
    try:
        subprocess.Popen(["open", note["workdir"]])
    except FileNotFoundError:
        pass
    return {"ok": True}


@app.post("/api/open-output")
def open_output() -> dict:
    try:
        subprocess.Popen(["open", str(settings.OUTPUT_DIR)])
    except FileNotFoundError:
        pass
    return {"ok": True}


@app.post("/api/upload")
async def upload(file: UploadFile) -> dict:
    """Import any audio file (outside Plaud) as a recording."""
    rid = "local_" + uuid.uuid4().hex[:10]
    ext = Path(file.filename or "audio").suffix or ".audio"
    dest = settings.AUDIO_DIR / f"{rid}{ext}"
    with open(dest, "wb") as f:
        shutil.copyfileobj(file.file, f)
    from . import audio as audio_mod
    try:
        audio_mod.repair_raw_opus(dest)
        dur = int(audio_mod.duration_s(dest) * 1000)
    except Exception:
        dur = None
    db.upsert_recording({"id": rid, "source": "upload", "plaud_name": file.filename,
                         "title": Path(file.filename or "Import").stem, "start_ms": int(time.time() * 1000),
                         "duration_ms": dur})
    db.update_recording(rid, audio_path=str(dest), audio_status="ready")
    jobs.publish_recording(rid)
    return db.get_recording(rid)


# ---------------- course support documents ----------------

@app.get("/api/recordings/{rid}/support")
def support_list(rid: str) -> dict:
    return {"files": support.list_files(rid), "vocabulary": support.vocabulary(rid)}


@app.post("/api/recordings/{rid}/support")
async def support_upload(rid: str, files: list[UploadFile]) -> dict:
    if not db.get_recording(rid):
        raise HTTPException(404)
    added, errors = [], []
    for f in files:
        try:
            added.append(support.save(rid, f.filename or "support", f.file))
        except ValueError as e:
            errors.append(str(e))
    events.publish("support", {"recording_id": rid})
    return {"added": added, "errors": errors, "files": support.list_files(rid), "vocabulary": support.vocabulary(rid)}


@app.delete("/api/recordings/{rid}/support/{name}")
def support_delete(rid: str, name: str) -> dict:
    support.remove(rid, name)
    events.publish("support", {"recording_id": rid})
    return {"files": support.list_files(rid), "vocabulary": support.vocabulary(rid)}


@app.get("/api/recordings/{rid}/support/{name}")
def support_file(rid: str, name: str) -> FileResponse:
    p = support.path_of(rid, name)
    if not p:
        raise HTTPException(404)
    return FileResponse(p, filename=p.name, content_disposition_type="inline")


# ---------------- remote access ----------------

@app.get("/api/remote")
def remote() -> dict:
    return {**system.remote_status(settings.PORT), "enabled": settings.get().get("remote_access")}


@app.post("/api/remote")
async def remote_toggle(request: Request) -> dict:
    body = await request.json()
    enable = bool(body.get("enable"))
    settings.update({"remote_access": enable})
    loop = asyncio.get_running_loop()
    if enable:
        res = await loop.run_in_executor(None, system.remote_enable, settings.PORT)
    else:
        res = await loop.run_in_executor(None, system.remote_disable, settings.PORT)
    return {**res, **system.remote_status(settings.PORT), "enabled": enable}


@app.get("/api/remote/qr.svg")
def remote_qr() -> Response:
    st = system.remote_status(settings.PORT)
    if not st.get("url"):
        raise HTTPException(404)
    import io
    import qrcode
    import qrcode.image.svg
    img = qrcode.make(st["url"], image_factory=qrcode.image.svg.SvgPathImage, border=2)
    buf = io.BytesIO()
    img.save(buf)
    return Response(buf.getvalue(), media_type="image/svg+xml")


@app.post("/api/restart")
def restart() -> dict:
    """Restart the server (to load an update). Only under the background service, which relaunches it."""
    import os
    import threading
    if os.environ.get("NOTEPIN_SERVICE") != "1":
        raise HTTPException(400, "Lancé depuis le Terminal : fais Ctrl+C puis relance Notepin Studio.command.")
    threading.Timer(0.6, lambda: os._exit(0)).start()
    return {"restarting": True}


# ---------------- note writers (Claude, ChatGPT, API) ----------------

@app.get("/api/writers")
async def writers_status() -> dict:
    loop = asyncio.get_running_loop()
    return {"writers": await loop.run_in_executor(None, writers.status, True), "presets": writers.API_PRESETS}


@app.post("/api/writers/key")
async def writers_key(request: Request) -> dict:
    """Save ({account, key}) or delete ({account, key: ""}) an API key in the macOS keychain."""
    body = await request.json()
    account = str(body.get("account") or "")
    if account != "anthropic" and not (account.startswith("api:") and account[4:] in writers.API_PRESETS):
        raise HTTPException(400, "Clé inconnue.")
    try:
        if (body.get("key") or "").strip():
            keychain.put(account, body["key"])
        else:
            keychain.delete(account)
    except (ValueError, RuntimeError) as e:
        raise HTTPException(400, str(e))
    writers.invalidate()
    return {"writers": writers.status(force=True)}


@app.post("/api/writers/{key}/login")
def writers_login(key: str) -> dict:
    """Open Terminal to install / sign in to Claude Code or Codex (both need an interactive window)."""
    if key not in ("claude", "codex"):
        raise HTTPException(400)
    writers.invalidate()
    cmd = writers.login_command(key)
    return {"opened": writers.open_terminal(cmd), "command": cmd}


@app.get("/api/writers/api/models")
async def writers_models() -> dict:
    try:
        return {"models": await asyncio.get_running_loop().run_in_executor(None, writers.list_models)}
    except RuntimeError as e:
        raise HTTPException(400, str(e))


@app.get("/api/update")
async def update_check(force: bool = False) -> dict:
    return await asyncio.get_running_loop().run_in_executor(None, updater.check, force)


@app.post("/api/update")
async def update_apply() -> dict:
    """Install the latest version from GitHub, then restart (background service only)."""
    import os
    import threading
    busy = [j for j in db.recent_jobs() if j["status"] == "running"]
    if busy:
        raise HTTPException(409, "Une tâche est en cours : attends qu'elle se termine avant de mettre à jour.")
    try:
        res = await asyncio.get_running_loop().run_in_executor(None, updater.apply)
    except RuntimeError as e:
        raise HTTPException(400, str(e))
    if os.environ.get("NOTEPIN_SERVICE") == "1":
        threading.Timer(0.6, lambda: os._exit(0)).start()
        res["restarting"] = True
    return res


@app.get("/api/settings")
def get_settings() -> dict:
    return settings.get()


@app.post("/api/settings")
async def set_settings(request: Request) -> dict:
    new = settings.update(await request.json())
    writers.invalidate()
    events.publish("settings", new)
    if _sync_wakeup is not None:
        _sync_wakeup.set()
    return new


def run() -> None:
    import uvicorn
    uvicorn.run(app, host="127.0.0.1", port=settings.PORT, log_level="warning")


if __name__ == "__main__":
    run()
