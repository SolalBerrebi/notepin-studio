"""Transcripts with several voices.

A diarized transcription is stored as data/work/<id>/transcript.json (speaker turns with text).
transcript.md (read in the interface and by Claude) and transcript.txt are rendered from it,
and rendered again whenever the user names the voices ("Intervenant 2" -> "Marie").
Giving two voices the same name merges them (useful when one person was split in two).
"""

from __future__ import annotations

import json
from pathlib import Path

from . import audio, db, settings

UNKNOWN = "Voix non identifiée"


def work_dir(rid: str) -> Path:
    return settings.WORK_DIR / rid


def json_path(rid: str) -> Path:
    return work_dir(rid) / "transcript.json"


def names_of(rec: dict) -> dict[str, str]:
    try:
        data = json.loads(rec.get("speakers") or "{}")
        return {str(k): str(v).strip() for k, v in data.items() if str(v).strip()} if isinstance(data, dict) else {}
    except (TypeError, json.JSONDecodeError):
        return {}


def display_name(spk: int, names: dict[str, str]) -> str:
    if spk is None or spk < 0:
        return UNKNOWN
    return names.get(str(spk)) or f"Intervenant {spk + 1}"


def load(rid: str) -> dict | None:
    p = json_path(rid)
    if not p.exists():
        return None
    try:
        return json.loads(p.read_text("utf-8"))
    except (OSError, json.JSONDecodeError):
        return None


def renumber(turns: list[dict]) -> list[dict]:
    """Number voices in order of first appearance: the first person to speak is Intervenant 1."""
    order: dict[int, int] = {}
    for t in turns:
        if t["speaker"] >= 0 and t["speaker"] not in order:
            order[t["speaker"]] = len(order)
    return [{**t, "speaker": order.get(t["speaker"], -1)} for t in turns]


def merged(turns: list[dict], names: dict[str, str]) -> list[dict]:
    """Consecutive turns spoken by the same (named) person become one paragraph."""
    out: list[dict] = []
    for t in turns:
        name = display_name(t["speaker"], names)
        text = (t.get("text") or "").strip()
        if not text:
            continue
        if out and out[-1]["name"] == name:
            out[-1]["text"] += " " + text
            out[-1]["end"] = t["end"]
            continue
        out.append({"start": t["start"], "end": t["end"], "speaker": t["speaker"], "name": name, "text": text})
    return out


def _title(rec: dict) -> str:
    return rec.get("title") or rec.get("course") or rec.get("plaud_name") or rec["id"]


def render(rec: dict, data: dict) -> tuple[str, str]:
    names = names_of(rec)
    paras = merged(data.get("turns") or [], names)
    voices = sorted({t["speaker"] for t in data.get("turns") or [] if t["speaker"] >= 0})
    meta = [f"Modèle : {data.get('model_label') or data.get('model') or '?'}",
            f"langue : {data.get('language_label') or data.get('language') or '?'}",
            f"durée : {audio.fmt_ts(data.get('total_s') or 0)}",
            f"{len(voices)} intervenant{'s' if len(voices) > 1 else ''}"]
    md = [f"# Transcription — {_title(rec)}", "", "_" + " · ".join(meta) + "_", ""]
    if voices:
        who = ", ".join(display_name(v, names) for v in voices)
        md += [f"_Intervenants : {who}_", ""]
    txt = []
    for p in paras:
        md += [f"[{audio.fmt_ts(p['start'])}] **{p['name']}** : {p['text']}", ""]
        txt.append(f"{p['name']} : {p['text']}")
    return "\n".join(md), "\n\n".join(txt)


def write(rec: dict, data: dict) -> Path:
    work = work_dir(rec["id"])
    work.mkdir(parents=True, exist_ok=True)
    json_path(rec["id"]).write_text(json.dumps(data, ensure_ascii=False), "utf-8")
    md, txt = render(rec, data)
    (work / "transcript.md").write_text(md, "utf-8")
    (work / "transcript.txt").write_text(txt, "utf-8")
    return work / "transcript.md"


def rerender(rid: str) -> bool:
    rec, data = db.get_recording(rid), load(rid)
    if not rec or not data:
        return False
    write(rec, data)
    return True


def summary(rec: dict) -> dict:
    """Voices of a diarized transcript: talk time, share, a sample to recognise them, and a timeline."""
    data = load(rec["id"])
    if not data:
        return {"diarized": False, "speakers": [], "timeline": []}
    names = names_of(rec)
    stats: dict[int, dict] = {}
    for t in data.get("turns") or []:
        spk = t["speaker"]
        st = stats.setdefault(spk, {"id": spk, "talk_s": 0.0, "turns": 0, "sample": "", "sample_t": t["start"]})
        st["talk_s"] += t["end"] - t["start"]
        st["turns"] += 1
        text = (t.get("text") or "").strip()
        if len(text) > len(st["sample"]) and len(st["sample"]) < 60:
            st["sample"], st["sample_t"] = text, t["start"]
    total = sum(s["talk_s"] for k, s in stats.items() if k >= 0) or 1
    speakers = []
    for k in sorted(stats):
        s = stats[k]
        speakers.append({**s, "talk_s": round(s["talk_s"], 1), "share": round(s["talk_s"] / total, 3) if k >= 0 else None,
                         "name": names.get(str(k), ""), "label": display_name(k, names),
                         "sample": s["sample"][:160]})
    timeline = [[round(t["start"], 1), round(t["end"], 1), t["speaker"]] for t in data.get("turns") or []]
    return {"diarized": True, "speakers": speakers, "timeline": timeline, "total_s": data.get("total_s")}
