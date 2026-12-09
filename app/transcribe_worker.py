"""Subprocess that loads one MLX model and transcribes a list of chunks.

Run:  python -m app.transcribe_worker <job.json>
Prints one JSON event per line on stdout; the parent turns them into progress.
Chunks whose .txt already exists are skipped, so a crashed job resumes where it stopped.
Also usable as a pure model downloader with {"download_only": true}.
"""

from __future__ import annotations

import inspect
import json
import os
import re
import shutil
import sys
import threading
import time
from pathlib import Path


def emit(event: str, **data) -> None:
    sys.stdout.write(json.dumps({"event": event, **data}, ensure_ascii=False) + "\n")
    sys.stdout.flush()


def _dir_size(p: Path) -> int:
    total = 0
    for root, _d, files in os.walk(p):
        for f in files:
            fp = Path(root) / f
            if not fp.is_symlink():
                try:
                    total += fp.stat().st_size
                except OSError:
                    pass
    return total


def ensure_weights(repo: str) -> str:
    """Download the model snapshot with a byte-level progress estimate."""
    from huggingface_hub import HfApi, snapshot_download
    from huggingface_hub.constants import HF_HUB_CACHE

    try:
        local = snapshot_download(repo, local_files_only=True)
        emit("weights_ready", cached=True)
        return local
    except Exception:
        pass

    total = 0
    try:
        info = HfApi().model_info(repo, files_metadata=True)
        total = sum((s.size or 0) for s in (info.siblings or []))
    except Exception:
        total = 0
    cache = Path(HF_HUB_CACHE) / ("models--" + repo.replace("/", "--"))
    start = _dir_size(cache) if cache.exists() else 0
    stop = threading.Event()

    def monitor():
        while not stop.is_set():
            done = (_dir_size(cache) if cache.exists() else 0) - start
            emit("download", done=max(done, 0), total=total)
            stop.wait(1.0)

    t = threading.Thread(target=monitor, daemon=True)
    t.start()
    try:
        local = snapshot_download(repo)
    finally:
        stop.set()
        t.join(timeout=2)
    emit("download", done=total, total=total)
    emit("weights_ready", cached=False)
    return local


def memory_gb() -> float | None:
    try:
        import mlx.core as mx
        fn = getattr(mx, "get_active_memory", None) or mx.metal.get_active_memory
        return round(fn() / 2**30, 2)
    except Exception:
        return None


CLEAN_TAGS = re.compile(r"<(?:spk|ev|sty|lang)[^>]*>|<\|[^|]*\|>")
# A short phrase repeated 8+ times in a row: the signature of a model stuck in a loop.
LOOP = re.compile(r"(.{4,80}?)\1{7,}", re.S)


def _stop_on_loop(model, hit: dict) -> None:
    """Cut a generation short as soon as its token stream turns periodic (the model is stuck)."""
    inner = getattr(model, "stream_generate", None)
    if inner is None:
        return

    def guarded(*args, **kwargs):
        seen: list[int] = []
        for item in inner(*args, **kwargs):
            yield item
            try:
                seen.append(int(item[0]))
            except (TypeError, ValueError):
                continue
            for period in range(1, 33):
                reps = max(8, -(-24 // period))
                n = period * reps
                if len(seen) >= n and seen[-n:] == seen[-period:] * reps:
                    hit["v"] = True
                    return

    model.stream_generate = guarded


def run(job: dict) -> None:
    family = job["family"]
    repo = job["repo"]

    if family == "mock":
        chunks = job.get("chunks", [])
        emit("loaded", seconds=0.1)
        for i, ch in enumerate(chunks):
            out = Path(ch["out"])
            if out.exists():
                emit("chunk_done", i=i, n=len(chunks), skipped=True, audio_s=ch["end"] - ch["start"], wall_s=0)
                continue
            emit("chunk_start", i=i, n=len(chunks))
            time.sleep(float(os.environ.get("NOTEPIN_MOCK_DELAY", "0.6")))
            text = (
                f"[Segment {i + 1}] Aujourd'hui on continue sur la régression logistique. "
                "On rappelle que la fonction sigmoïde est définie par sigma de z égale un sur un plus exponentielle de moins z. "
                "Ensuite on dérive la log-vraisemblance et on obtient le gradient."
            )
            if ch.get("turns"):
                lines = ["On fait le point sur le lancement : la date du 15 janvier tient toujours ?",
                         "Oui, à condition d'avoir les maquettes validées vendredi.",
                         "D'accord, je m'en occupe et je vous envoie le lien demain."]
                text = json.dumps([{"start": a, "end": b, "speaker": spk, "text": lines[k % 3]}
                                   for k, (a, b, spk) in enumerate(ch["turns"])], ensure_ascii=False)
            out.write_text(text, "utf-8")
            emit("chunk_done", i=i, n=len(chunks), audio_s=ch["end"] - ch["start"], wall_s=0.6, chars=len(text))
        emit("done")
        return

    if family == "apple":
        if job.get("download_only"):
            build_apple()
            emit("done")
            return
        run_apple(job)
        return

    t0 = time.time()
    emit("stage", label="Vérification des poids du modèle")
    local = ensure_weights(repo)
    if job.get("download_only"):
        emit("done")
        return

    if family == "diarize":
        run_diarize(job, local, t0)
        return

    emit("stage", label="Chargement du modèle en mémoire")
    from mlx_audio.stt import load

    model = load(local)
    emit("loaded", seconds=round(time.time() - t0, 1), mem_gb=memory_gb())
    loop_hit = {"v": False}
    if family == "voxtral":
        _stop_on_loop(model, loop_hit)

    accepted = set()
    try:
        sig = inspect.signature(model.generate)
        accepted = {n for n, p in sig.parameters.items() if p.kind in (p.KEYWORD_ONLY, p.POSITIONAL_OR_KEYWORD)}
    except (TypeError, ValueError):
        pass

    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
    from app.engines import generate_kwargs  # noqa: E402

    from app import audio  # noqa: E402

    def clear() -> None:
        try:
            import mlx.core as mx
            mx.clear_cache()
        except Exception:
            pass

    def split(path: Path, dur: float, target: float, tmp: Path) -> list[tuple[Path, float]]:
        """Cut `path` at silences into pieces of roughly `target` seconds."""
        plan = audio.plan_chunks(dur, audio.silences(path), target, window=target / 4)
        if len(plan) < 2:
            return [(path, dur)]
        tmp.mkdir(parents=True, exist_ok=True)
        return [(audio.cut(path, a, b, tmp / f"{path.stem}-{k}.wav"), b - a) for k, (a, b) in enumerate(plan)]

    def transcribe(path: Path, dur: float, prev_tail: str, tmp: Path, flags: set, depth: int = 0) -> str:
        kwargs = generate_kwargs(family, job["language"], job.get("hotwords") or [], prev_tail)
        if kwargs.get("max_tokens"):
            # Speech is ~6 tokens/s: a tight cap keeps a runaway generation short and its memory bounded.
            kwargs["max_tokens"] = min(kwargs["max_tokens"], int(dur * 10) + 128)
        kwargs = {k: v for k, v in kwargs.items() if v is not None and (not accepted or k in accepted)}
        loop_hit["v"] = False
        result = model.generate(str(path), **kwargs)
        text = getattr(result, "text", None)
        if text is None and isinstance(result, list):
            text = " ".join(getattr(r, "text", str(r)) for r in result)
        text = CLEAN_TAGS.sub("", str(text or "")).strip()
        if getattr(result, "finish_reason", None) == "length":
            flags.add("length")
        clear()
        if loop_hit["v"] or LOOP.search(text):
            # The model got stuck repeating itself: retry on shorter audio, else drop the repeats.
            halves = split(path, dur, dur / 2, tmp) if dur > 40 and depth < 2 else []
            if len(halves) > 1:
                flags.add("loop_retry")
                parts = []
                for hp, hd in halves:
                    parts.append(transcribe(hp, hd, (parts[-1] if parts else prev_tail)[-200:], tmp, flags, depth + 1))
                return " ".join(t for t in parts if t)
            flags.add("loop_trimmed")
            text = LOOP.sub(r"\1", text).strip()
        return text

    piece_s = job.get("piece_s")
    chunks = job["chunks"]
    prev_tail = ""
    for i, ch in enumerate(chunks):
        out = Path(ch["out"])
        dur = ch["end"] - ch["start"]
        if out.exists() and out.stat().st_size > 0:
            done = out.read_text("utf-8")
            if not LOOP.search(done):
                if ch.get("turns"):
                    try:
                        rows = json.loads(done)
                        done = rows[-1]["text"] if rows else ""
                    except (json.JSONDecodeError, KeyError, IndexError, TypeError):
                        done = ""
                prev_tail = done[-200:]
                emit("chunk_done", i=i, n=len(chunks), skipped=True, audio_s=dur, wall_s=0)
                continue
        emit("chunk_start", i=i, n=len(chunks))
        t = time.time()
        src = Path(ch["path"])
        tmp = src.parent / f"pieces-{src.stem}"
        flags: set = set()

        def one_piece(path: Path, d: float) -> str:
            nonlocal prev_tail
            parts = []
            for pp, pd in (split(path, d, piece_s, tmp) if piece_s and d > piece_s * 1.25 else [(path, d)]):
                parts.append(transcribe(pp, pd, prev_tail, tmp, flags))
                prev_tail = parts[-1][-200:] or prev_tail
            return " ".join(p for p in parts if p)

        if ch.get("turns"):
            text = json.dumps(by_turns(ch, tmp, one_piece), ensure_ascii=False)
        else:
            text = one_piece(src, dur)
        shutil.rmtree(tmp, ignore_errors=True)
        out.write_text(text, "utf-8")
        emit(
            "chunk_done", i=i, n=len(chunks), audio_s=dur,
            wall_s=round(time.time() - t, 2), chars=len(text), mem_gb=memory_gb(),
            finish="length" if "length" in flags else None, flags=sorted(flags),
        )
    emit("done")


def by_turns(ch: dict, tmp: Path, transcribe_piece) -> list[dict]:
    """Transcribe a chunk speaker turn by speaker turn. Turns carry absolute times."""
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
    from app import audio  # noqa: E402

    tmp.mkdir(parents=True, exist_ok=True)
    src, base = Path(ch["path"]), float(ch["start"])
    rows = []
    for k, (a, b, spk) in enumerate(ch["turns"]):
        rel_a, rel_b = max(0.0, a - base), min(b, ch["end"]) - base
        if rel_b - rel_a < 0.2:
            continue
        piece = audio.cut(src, rel_a, rel_b, tmp / f"turn-{k:04d}.wav")
        text = transcribe_piece(piece, rel_b - rel_a).strip()
        if text:
            rows.append({"start": a, "end": b, "speaker": spk, "text": text})
    return rows


def run_diarize(job: dict, local: str, t0: float) -> None:
    """Who speaks when, over the whole recording. Writes [{start, end, speaker}] to job["out"]."""
    emit("stage", label="Chargement du modèle de séparation des voix")
    from mlx_audio.vad import load

    model = load(local)
    emit("loaded", seconds=round(time.time() - t0, 1), mem_gb=memory_gb())
    emit("stage", label="Repérage des voix (qui parle quand)")
    t = time.time()
    result = model.generate(job["wav"], threshold=job.get("threshold", 0.5), min_duration=0.2, merge_gap=0.3)
    segs = [{"start": round(float(sg.start), 2), "end": round(float(sg.end), 2), "speaker": int(sg.speaker)}
            for sg in result.segments]
    Path(job["out"]).write_text(json.dumps(segs), "utf-8")
    emit("diarized", segments=len(segs), speakers=len({sg["speaker"] for sg in segs}),
         wall_s=round(time.time() - t, 1), mem_gb=memory_gb())
    emit("done")


ROOT = Path(__file__).resolve().parent.parent
APPLE_BIN = ROOT / "bin" / "apple-transcribe"
APPLE_SRC = ROOT / "native" / "AppleTranscribe.swift"
APPLE_PLIST = ROOT / "native" / "Info.plist"


def build_apple() -> Path:
    """Compile the SpeechAnalyzer helper once (needs Xcode command line tools, macOS 26 SDK)."""
    import shutil
    import subprocess
    if APPLE_BIN.exists() and APPLE_BIN.stat().st_mtime >= APPLE_SRC.stat().st_mtime:
        return APPLE_BIN
    emit("stage", label="Compilation du moteur Apple (une seule fois)")
    APPLE_BIN.parent.mkdir(exist_ok=True)
    swiftc = shutil.which("swiftc")
    cmd = [swiftc] if swiftc else ["xcrun", "swiftc"]
    cmd += ["-parse-as-library", "-swift-version", "5", "-O", str(APPLE_SRC), "-o", str(APPLE_BIN),
            "-Xlinker", "-sectcreate", "-Xlinker", "__TEXT", "-Xlinker", "__info_plist",
            "-Xlinker", str(APPLE_PLIST)]
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode != 0:
        raise RuntimeError("La compilation du moteur Apple a échoué (macOS 26 et Xcode à jour requis) : "
                           + (r.stderr or r.stdout)[-1200:])
    return APPLE_BIN


def run_apple(job: dict) -> None:
    import subprocess
    sys.path.insert(0, str(ROOT))
    from app.engines import APPLE_LOCALES  # noqa: E402

    lang = job["language"]
    locale = APPLE_LOCALES.get(lang)
    if not locale:
        raise RuntimeError("Le modèle Apple a besoin d'une langue précise (pas de détection automatique).")
    binary = build_apple()
    emit("loaded", seconds=0)
    chunks = job["chunks"]
    for i, ch in enumerate(chunks):
        out = Path(ch["out"])
        if out.exists() and out.stat().st_size > 0:
            emit("chunk_done", i=i, n=len(chunks), skipped=True, audio_s=ch["end"] - ch["start"], wall_s=0)
            continue
        emit("chunk_start", i=i, n=len(chunks))
        t = time.time()

        def apple(path: Path, _dur: float = 0) -> str:
            r = subprocess.run([str(binary), locale, str(path)], capture_output=True, text=True)
            if r.returncode != 0:
                raise RuntimeError((r.stderr or "Erreur du moteur Apple").strip()[-800:])
            return r.stdout.strip()

        if ch.get("turns"):
            tmp = Path(ch["path"]).parent / f"pieces-{Path(ch['path']).stem}"
            text = json.dumps(by_turns(ch, tmp, apple), ensure_ascii=False)
            shutil.rmtree(tmp, ignore_errors=True)
        else:
            text = apple(Path(ch["path"]))
        out.write_text(text, "utf-8")
        emit("chunk_done", i=i, n=len(chunks), audio_s=ch["end"] - ch["start"],
             wall_s=round(time.time() - t, 2), chars=len(text))
    emit("done")


def main() -> None:
    job = json.loads(Path(sys.argv[1]).read_text("utf-8"))
    try:
        run(job)
    except Exception as e:  # surface a readable error to the UI
        import traceback
        emit("error", message=f"{type(e).__name__}: {e}", trace=traceback.format_exc()[-2000:])
        sys.exit(1)


if __name__ == "__main__":
    main()
