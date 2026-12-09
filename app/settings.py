"""Paths and user settings (stored in data/settings.json, editable from the UI)."""

from __future__ import annotations

import json
import os
import threading
from copy import deepcopy
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA = Path(os.environ.get("NOTEPIN_DATA", ROOT / "data"))
AUDIO_DIR = DATA / "audio"
WORK_DIR = DATA / "work"          # per-recording wav + chunks + transcripts
NOTES_WORK_DIR = DATA / "notes"   # per-note Claude Code workspaces
OUTPUT_DIR = ROOT / "Notes"       # final PDFs, the folder you open in Finder
SKILLS_DIR = ROOT / "skills"
TEMPLATES_DIR = ROOT / "templates"
WEB_DIR = ROOT / "web"
DB_PATH = DATA / "notepin.db"
SETTINGS_PATH = DATA / "settings.json"

PORT = int(os.environ.get("NOTEPIN_PORT", "8765"))
MOCK = os.environ.get("NOTEPIN_MOCK") == "1"   # fake Plaud + fake models, for testing off-Mac

DEFAULTS: dict = {
    # Plaud
    "plaud_mcp_package": "@plaud-ai/mcp@^0.3.17",
    "poll_minutes": 5,
    "lookback_days": 30,
    # Automation
    "auto_download": True,
    "auto_transcribe": False,
    "auto_note": False,
    "auto_min_minutes": 5,          # ignore short memos for automatic actions
    # Kind of recording given to new recordings (see app/profiles.py)
    "default_profile": "cours",
    # Transcription
    "default_language": "fr",
    "language_models": {
        "fr": "voxtral-mini-3b",
        "en": "nemotron-transcribe-4bit",
        "auto": "whisper-large-v3-turbo",
    },
    "fallback_model": "whisper-large-v3-turbo",
    "chunk_minutes": 10,
    "allow_heavy_models": False,
    "diarizer": "nemotron-diarization",   # separates voices for meetings, calls, interviews
    # Notes
    "default_skill": "cours-magistral",
    "default_format": "pdf",
    "note_language": "fr",
    # Who writes the notes (app/writers.py): claude | claude-key | codex | api
    "writer": "claude",
    "claude_model": "opus",
    "claude_effort": "high",
    "codex_model": "",              # empty: Codex's default model
    "codex_effort": "high",
    "api_preset": "openai",         # openai | mistral | gemini | openrouter | ollama | lmstudio | custom
    "api_base_url": "",             # only for "custom"
    "api_model": "",
    "latex_engine": "auto",         # auto | latexmk | xelatex | tectonic
    # Remote access from the phone through Tailscale Serve (private to your devices)
    "remote_access": True,
}

_lock = threading.Lock()
_cache: dict | None = None


def ensure_dirs() -> None:
    for d in (DATA, AUDIO_DIR, WORK_DIR, NOTES_WORK_DIR, OUTPUT_DIR, SKILLS_DIR, TEMPLATES_DIR):
        d.mkdir(parents=True, exist_ok=True)


def _merge(base: dict, override: dict) -> dict:
    out = deepcopy(base)
    for k, v in override.items():
        if isinstance(v, dict) and isinstance(out.get(k), dict):
            out[k] = _merge(out[k], v)
        else:
            out[k] = v
    return out


def get() -> dict:
    global _cache
    with _lock:
        if _cache is None:
            stored = {}
            if SETTINGS_PATH.exists():
                try:
                    stored = json.loads(SETTINGS_PATH.read_text("utf-8"))
                except json.JSONDecodeError:
                    stored = {}
            _cache = _merge(DEFAULTS, stored)
        return deepcopy(_cache)


def update(patch: dict) -> dict:
    global _cache
    current = get()
    allowed = {k: v for k, v in patch.items() if k in DEFAULTS}
    new = _merge(current, allowed)
    with _lock:
        SETTINGS_PATH.parent.mkdir(parents=True, exist_ok=True)
        SETTINGS_PATH.write_text(json.dumps(new, indent=2, ensure_ascii=False), "utf-8")
        _cache = new
    return deepcopy(new)
