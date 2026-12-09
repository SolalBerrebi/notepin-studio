"""Tiny SQLite layer. One connection, guarded by a lock (the app is single-user)."""

from __future__ import annotations

import json
import sqlite3
import threading
import time
from typing import Any

from . import settings

_conn: sqlite3.Connection | None = None
_lock = threading.RLock()

SCHEMA = """
CREATE TABLE IF NOT EXISTS recordings (
    id TEXT PRIMARY KEY,
    source TEXT DEFAULT 'plaud',
    plaud_name TEXT,
    title TEXT,
    course TEXT,
    start_ms INTEGER,
    duration_ms INTEGER,
    audio_path TEXT,
    audio_status TEXT DEFAULT 'remote',      -- remote | downloading | ready | error
    language TEXT,
    model TEXT,
    hotwords TEXT,
    transcript_path TEXT,
    transcript_status TEXT DEFAULT 'none',   -- none | queued | running | done | error
    hidden INTEGER DEFAULT 0,
    created_at REAL,
    updated_at REAL
);
CREATE TABLE IF NOT EXISTS jobs (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    recording_id TEXT,
    kind TEXT,                 -- download | transcribe | note | revise | model
    lane TEXT,                 -- io | compute | claude
    status TEXT,               -- queued | running | done | error | cancelled
    stage TEXT,
    progress REAL DEFAULT 0,
    detail TEXT,
    params TEXT,
    result TEXT,
    error TEXT,
    log TEXT DEFAULT '',
    created_at REAL,
    started_at REAL,
    finished_at REAL
);
CREATE TABLE IF NOT EXISTS notes (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    recording_id TEXT,
    job_id INTEGER,
    skill TEXT,
    format TEXT,
    template TEXT,
    workdir TEXT,
    pdf_path TEXT,
    source_path TEXT,
    session_id TEXT,
    status TEXT,
    cost_usd REAL,
    created_at REAL,
    updated_at REAL
);
CREATE INDEX IF NOT EXISTS idx_jobs_status ON jobs(status, lane);
CREATE INDEX IF NOT EXISTS idx_notes_rec ON notes(recording_id);
"""

# Columns added after the first release (recordings table).
MIGRATIONS = [
    ("profile", "TEXT"),          # cours | reunion | appel | entretien | custom (app/profiles.py)
    ("participants", "TEXT"),     # free text, e.g. "Alex, Marie (produit)"
    ("speakers", "TEXT"),         # JSON {"0": "Alex", "1": "Marie"}: names given to detected voices
    ("diarize", "INTEGER"),       # NULL = profile default, 0/1 = forced
    ("num_speakers", "INTEGER"),  # voices found in the last diarized transcription
]
NOTE_MIGRATIONS = [
    ("writer", "TEXT"),           # who wrote it: claude | claude-key | codex | api (app/writers.py)
    ("tokens", "INTEGER"),
]


def conn() -> sqlite3.Connection:
    global _conn
    with _lock:
        if _conn is None:
            settings.ensure_dirs()
            _conn = sqlite3.connect(settings.DB_PATH, check_same_thread=False)
            _conn.row_factory = sqlite3.Row
            _conn.execute("PRAGMA journal_mode=WAL")
            _conn.executescript(SCHEMA)
            have = {r[1] for r in _conn.execute("PRAGMA table_info(recordings)")}
            for col, decl in MIGRATIONS:
                if col not in have:
                    _conn.execute(f"ALTER TABLE recordings ADD COLUMN {col} {decl}")
            have = {r[1] for r in _conn.execute("PRAGMA table_info(notes)")}
            for col, decl in NOTE_MIGRATIONS:
                if col not in have:
                    _conn.execute(f"ALTER TABLE notes ADD COLUMN {col} {decl}")
            # Jobs that were running when the app stopped are re-queued.
            _conn.execute(
                "UPDATE jobs SET status='queued', stage='En attente (reprise)' WHERE status='running'"
            )
            _conn.execute(
                "UPDATE recordings SET transcript_status='queued' WHERE transcript_status='running'"
            )
            _conn.execute(
                "UPDATE recordings SET audio_status='remote' WHERE audio_status='downloading'"
            )
            _conn.commit()
        return _conn


def q(sql: str, args: tuple | list = ()) -> list[dict]:
    with _lock:
        cur = conn().execute(sql, args)
        rows = [dict(r) for r in cur.fetchall()]
        return rows


def one(sql: str, args: tuple | list = ()) -> dict | None:
    rows = q(sql, args)
    return rows[0] if rows else None


def x(sql: str, args: tuple | list = ()) -> int:
    with _lock:
        cur = conn().execute(sql, args)
        conn().commit()
        return cur.lastrowid


def now() -> float:
    return time.time()


# ---------- recordings ----------

def upsert_recording(rec: dict) -> bool:
    """Insert a Plaud recording if new. Returns True when it was new."""
    existing = one("SELECT id FROM recordings WHERE id=?", (rec["id"],))
    if existing:
        x(
            "UPDATE recordings SET plaud_name=?, duration_ms=COALESCE(?, duration_ms), "
            "start_ms=COALESCE(?, start_ms), hidden=0 WHERE id=?",
            (rec.get("plaud_name"), rec.get("duration_ms"), rec.get("start_ms"), rec["id"]),
        )
        return False
    t = now()
    x(
        "INSERT INTO recordings (id, source, plaud_name, title, start_ms, duration_ms, profile, created_at, updated_at) "
        "VALUES (?,?,?,?,?,?,?,?,?)",
        (
            rec["id"], rec.get("source", "plaud"), rec.get("plaud_name"), rec.get("title"),
            rec.get("start_ms"), rec.get("duration_ms"), rec.get("profile") or settings.get().get("default_profile"), t, t,
        ),
    )
    return True


def get_recording(rid: str) -> dict | None:
    return one("SELECT * FROM recordings WHERE id=?", (rid,))


def update_recording(rid: str, **fields: Any) -> None:
    if not fields:
        return
    fields["updated_at"] = now()
    cols = ", ".join(f"{k}=?" for k in fields)
    x(f"UPDATE recordings SET {cols} WHERE id=?", (*fields.values(), rid))


def list_recordings(include_hidden: bool = False) -> list[dict]:
    where = "" if include_hidden else "WHERE hidden=0"
    return q(f"SELECT * FROM recordings {where} ORDER BY start_ms DESC LIMIT 500")


# ---------- jobs ----------

def create_job(recording_id: str | None, kind: str, lane: str, params: dict) -> int:
    return x(
        "INSERT INTO jobs (recording_id, kind, lane, status, stage, params, created_at) "
        "VALUES (?,?,?,?,?,?,?)",
        (recording_id, kind, lane, "queued", "En attente", json.dumps(params), now()),
    )


def get_job(jid: int) -> dict | None:
    j = one("SELECT * FROM jobs WHERE id=?", (jid,))
    return _decode_job(j) if j else None


def _decode_job(j: dict) -> dict:
    for k in ("params", "result"):
        if j.get(k):
            try:
                j[k] = json.loads(j[k])
            except (TypeError, json.JSONDecodeError):
                pass
    log = j.get("log") or ""
    j["log"] = log.splitlines()[-80:]
    return j


def update_job(jid: int, **fields: Any) -> None:
    if "result" in fields and not isinstance(fields["result"], str):
        fields["result"] = json.dumps(fields["result"])
    cols = ", ".join(f"{k}=?" for k in fields)
    x(f"UPDATE jobs SET {cols} WHERE id=?", (*fields.values(), jid))


def append_job_log(jid: int, line: str) -> None:
    line = line.replace("\r", "").rstrip()
    if not line:
        return
    with _lock:
        row = conn().execute("SELECT log FROM jobs WHERE id=?", (jid,)).fetchone()
        log = (row["log"] if row else "") or ""
        lines = log.splitlines()[-300:] + [line]
        conn().execute("UPDATE jobs SET log=? WHERE id=?", ("\n".join(lines), jid))
        conn().commit()


def next_queued(lane: str) -> dict | None:
    j = one(
        "SELECT * FROM jobs WHERE status='queued' AND lane=? ORDER BY id LIMIT 1", (lane,)
    )
    return _decode_job(j) if j else None


def recent_jobs(limit: int = 60) -> list[dict]:
    rows = q(
        "SELECT * FROM jobs WHERE status IN ('queued','running') "
        "OR finished_at > ? ORDER BY id DESC LIMIT ?",
        (now() - 3 * 86400, limit),
    )
    return [_decode_job(r) for r in rows]


def active_job_for(recording_id: str, kind: str) -> dict | None:
    j = one(
        "SELECT * FROM jobs WHERE recording_id=? AND kind=? AND status IN ('queued','running') "
        "ORDER BY id DESC LIMIT 1",
        (recording_id, kind),
    )
    return _decode_job(j) if j else None


# ---------- notes ----------

def create_note(**fields: Any) -> int:
    fields.setdefault("created_at", now())
    fields.setdefault("updated_at", now())
    cols = ", ".join(fields)
    marks = ", ".join("?" for _ in fields)
    return x(f"INSERT INTO notes ({cols}) VALUES ({marks})", tuple(fields.values()))


def update_note(nid: int, **fields: Any) -> None:
    fields["updated_at"] = now()
    cols = ", ".join(f"{k}=?" for k in fields)
    x(f"UPDATE notes SET {cols} WHERE id=?", (*fields.values(), nid))


def get_note(nid: int) -> dict | None:
    return one("SELECT * FROM notes WHERE id=?", (nid,))


def list_notes() -> list[dict]:
    return q("SELECT * FROM notes ORDER BY id DESC LIMIT 500")
