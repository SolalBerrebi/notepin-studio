"""ffmpeg helpers: decode to 16 kHz mono WAV and cut into chunks at silences."""

from __future__ import annotations

import re
import shutil
import struct
import subprocess
import zlib
from pathlib import Path


def ffmpeg() -> str:
    exe = shutil.which("ffmpeg")
    if not exe:
        raise RuntimeError("ffmpeg est introuvable. Installe-le : brew install ffmpeg")
    return exe


def duration_s(path: Path) -> float:
    probe = shutil.which("ffprobe")
    if probe:
        out = subprocess.run(
            [probe, "-v", "error", "-show_entries", "format=duration", "-of", "default=nw=1:nk=1", str(path)],
            capture_output=True, text=True,
        ).stdout.strip()
        try:
            return float(out)
        except ValueError:
            pass
    # Fallback: parse ffmpeg banner.
    err = subprocess.run([ffmpeg(), "-i", str(path)], capture_output=True, text=True).stderr
    m = re.search(r"Duration: (\d+):(\d+):(\d+\.\d+)", err)
    if not m:
        raise RuntimeError(f"Durée illisible pour {path.name}")
    h, mnt, s = m.groups()
    return int(h) * 3600 + int(mnt) * 60 + float(s)


# ---- raw Opus repair -------------------------------------------------------
# Plaud sometimes serves the original recording as bare fixed-size Opus packets
# (no Ogg container), which ffmpeg and browsers cannot open. We detect that
# layout and wrap the packets into a regular Ogg Opus file, without re-encoding.

_MAGICS = (b"OggS", b"RIFF", b"fLaC", b"ID3", b"\x1aE\xdf\xa3", b"FORM", b"caff", b"#!AMR")
_BITREV = bytes(int(f"{i:08b}"[::-1], 2) for i in range(256))


def _ogg_crc(data: bytes) -> int:
    """Ogg CRC-32 (poly 0x04C11DB7, unreflected), computed with zlib on bit-reversed data."""
    c = zlib.crc32(data.translate(_BITREV), 0xFFFFFFFF) ^ 0xFFFFFFFF
    return int.from_bytes(c.to_bytes(4, "big").translate(_BITREV), "little")


def _ogg_page(serial: int, seq: int, granule: int, flags: int, packets: list[bytes]) -> bytes:
    lacing = b"".join(b"\xff" * (len(p) // 255) + bytes([len(p) % 255]) for p in packets)
    head = struct.pack("<4sBBqIIIB", b"OggS", 0, flags, granule, serial, seq, 0, len(lacing)) + lacing
    body = b"".join(packets)
    return head[:22] + struct.pack("<I", _ogg_crc(head + body)) + head[26:] + body


def _raw_opus_layout(data: bytes) -> tuple[int, int] | None:
    """(packet size, 48 kHz samples per packet) if `data` is bare fixed-size Opus packets."""
    if len(data) < 4096 or data.startswith(_MAGICS) or data[4:8] == b"ftyp":
        return None
    toc = data[0]
    size = next((n for n in range(8, 1276)
                 if len(data) >= n * 256 and set(data[:n * 256:n]) == {toc}), None)
    if not size:
        return None
    tocs = data[:len(data) - len(data) % size:size]
    if tocs.count(toc) < 0.99 * len(tocs) or toc & 3 == 3:
        return None
    config = toc >> 3
    if config < 12:
        frame = (480, 960, 1920, 2880)[config & 3]
    elif config < 16:
        frame = (480, 960)[config & 1]
    else:
        frame = (120, 240, 480, 960)[config & 3]
    return size, frame * (1 if toc & 3 == 0 else 2)


def repair_raw_opus(path: Path) -> bool:
    """Rewrite `path` in place as Ogg Opus if it holds bare Opus packets. True if rewritten."""
    data = path.read_bytes()
    layout = _raw_opus_layout(data)
    if not layout:
        return False
    size, samples = layout
    channels = 2 if data[0] & 4 else 1
    pre_skip = 312
    serial = zlib.crc32(data[:4096])
    per_page = max(1, min(50, 255 // (size // 255 + 1)))
    count = len(data) // size
    tmp = path.with_name(path.name + ".ogg.part")
    with open(tmp, "wb") as f:
        head = b"OpusHead" + struct.pack("<BBHIhB", 1, channels, pre_skip, 16000, 0, 0)
        vendor = b"Notepin Studio"
        tags = b"OpusTags" + struct.pack("<I", len(vendor)) + vendor + struct.pack("<I", 0)
        f.write(_ogg_page(serial, 0, 0, 0x02, [head]))
        f.write(_ogg_page(serial, 1, 0, 0, [tags]))
        seq = 2
        for i in range(0, count, per_page):
            last = min(i + per_page, count)
            packets = [data[k * size:(k + 1) * size] for k in range(i, last)]
            f.write(_ogg_page(serial, seq, pre_skip + last * samples, 0x04 if last == count else 0, packets))
            seq += 1
    tmp.replace(path)
    return True


def to_wav16k(src: Path, dst: Path) -> Path:
    if dst.exists() and dst.stat().st_mtime >= src.stat().st_mtime:
        return dst
    repair_raw_opus(src)
    tmp = dst.with_suffix(".tmp.wav")
    res = subprocess.run(
        [ffmpeg(), "-y", "-loglevel", "error", "-i", str(src), "-ac", "1", "-ar", "16000",
         "-c:a", "pcm_s16le", str(tmp)],
        capture_output=True, text=True,
    )
    if res.returncode != 0:
        tmp.unlink(missing_ok=True)
        reason = (res.stderr.strip().splitlines() or [f"code {res.returncode}"])[-1]
        raise RuntimeError(f"Fichier audio illisible ({src.name}) : {reason}")
    tmp.replace(dst)
    return dst


def silences(wav: Path, noise_db: int = -35, min_s: float = 0.5) -> list[tuple[float, float]]:
    err = subprocess.run(
        [ffmpeg(), "-hide_banner", "-nostats", "-i", str(wav), "-af",
         f"silencedetect=noise={noise_db}dB:d={min_s}", "-f", "null", "-"],
        capture_output=True, text=True,
    ).stderr
    starts = [float(x) for x in re.findall(r"silence_start: (-?[\d.]+)", err)]
    ends = [float(x) for x in re.findall(r"silence_end: ([\d.]+)", err)]
    return list(zip(starts, ends))


def plan_chunks(total: float, sil: list[tuple[float, float]], target: float, window: float = 45.0) -> list[tuple[float, float]]:
    """Cut roughly every `target` seconds, snapping each cut to the closest silence."""
    if total <= target * 1.25:
        return [(0.0, total)]
    mids = [(a + b) / 2 for a, b in sil if b - a >= 0.3]
    cuts: list[float] = []
    pos = 0.0
    while total - pos > target * 1.25:
        ideal = pos + target
        near = [m for m in mids if abs(m - ideal) <= window and m > pos + target * 0.5]
        cut = min(near, key=lambda m: abs(m - ideal)) if near else ideal
        cuts.append(cut)
        pos = cut
    bounds = [0.0, *cuts, total]
    return [(bounds[i], bounds[i + 1]) for i in range(len(bounds) - 1)]


def speaker_turns(segments: list[dict], total: float, join_gap: float = 1.0,
                  min_turn: float = 0.6, bridge: float = 8.0) -> list[dict]:
    """Diarization segments -> speaker turns that cover the audio, ready to be transcribed one by one.

    - overlapping speech: whoever holds the floor keeps it; an interruption starts when they stop,
      and a short backchannel inside someone else's turn ("oui", "d'accord") is absorbed;
    - same speaker after a short pause: one turn;
    - turns shorter than `min_turn` are merged into the previous one (too short to transcribe well);
    - pauses up to `bridge` seconds are shared between the two neighbours, so no word is lost;
      longer stretches without a detected voice become turns of speaker -1 (unidentified).
    """
    segs = sorted((s for s in segments if s["end"] > s["start"]), key=lambda s: (s["start"], s["end"]))
    turns: list[dict] = []
    for s in segs:
        a, b, spk = max(0.0, float(s["start"])), min(float(s["end"]), total), int(s["speaker"])
        if b <= a:
            continue
        if turns:
            t = turns[-1]
            if spk == t["speaker"] and a - t["end"] <= join_gap:
                t["end"] = max(t["end"], b)
                continue
            if spk != t["speaker"]:
                if b <= t["end"]:
                    continue
                a = max(a, t["end"])
        turns.append({"start": a, "end": b, "speaker": spk})

    merged: list[dict] = []
    for t in turns:
        if merged and (t["end"] - t["start"] < min_turn
                       or (t["speaker"] == merged[-1]["speaker"] and t["start"] - merged[-1]["end"] <= bridge)):
            merged[-1]["end"] = max(merged[-1]["end"], t["end"])
            continue
        merged.append(dict(t))

    # Cover the whole recording: split short pauses, keep long ones as unidentified stretches.
    out: list[dict] = []
    pos = 0.0
    for i, t in enumerate(merged):
        gap = t["start"] - pos
        if gap > bridge:
            out.append({"start": pos, "end": t["start"] - 1.0, "speaker": -1})
            start = t["start"] - 1.0
        elif out:
            mid = pos + gap / 2
            out[-1]["end"] = mid
            start = mid
        else:
            start = 0.0 if gap <= bridge else t["start"]
        out.append({"start": start, "end": t["end"], "speaker": t["speaker"]})
        pos = t["end"]
    if out and total - pos > bridge:
        out.append({"start": pos, "end": total, "speaker": -1})
    elif out:
        out[-1]["end"] = total
    elif total > 0:
        out.append({"start": 0.0, "end": total, "speaker": -1})
    return [{**t, "start": round(t["start"], 2), "end": round(t["end"], 2)}
            for t in out if t["end"] - t["start"] >= 0.2]


def cut(wav: Path, start: float, end: float, out: Path) -> Path:
    if out.exists() and out.stat().st_size > 1000:
        return out
    tmp = out.with_suffix(".tmp.wav")
    subprocess.run(
        [ffmpeg(), "-y", "-loglevel", "error", "-ss", f"{start:.3f}", "-to", f"{end:.3f}",
         "-i", str(wav), "-c", "copy", str(tmp)],
        check=True,
    )
    tmp.replace(out)
    return out


def fmt_ts(s: float) -> str:
    s = int(round(s))
    h, rem = divmod(s, 3600)
    m, sec = divmod(rem, 60)
    return f"{h}:{m:02d}:{sec:02d}" if h else f"{m:02d}:{sec:02d}"
