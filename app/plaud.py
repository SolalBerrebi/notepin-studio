"""Plaud access through the official local MCP server (@plaud-ai/mcp, stdio).

One-time login, in a terminal:   npx -y @plaud-ai/mcp@^0.3.17 login
Then this module spawns the same package as an MCP stdio server and calls its V2 tools:
  list_recordings  -> recordings metadata
  get_recording(include_downloads=true) -> short-lived audio download URL
Recording audio is downloaded straight to data/audio; Plaud transcription minutes are never used.
"""

from __future__ import annotations

import asyncio
import json
import os
import re
import shutil
import subprocess
import time
from contextlib import asynccontextmanager
from datetime import datetime
from pathlib import Path
from typing import Any, Callable

import httpx

from . import settings


class PlaudError(Exception):
    def __init__(self, message: str, code: str | None = None):
        super().__init__(message)
        self.code = code

    @property
    def auth_required(self) -> bool:
        return self.code in ("AUTH_REQUIRED", "401") or "pas connecté" in str(self)


def npx_path() -> str | None:
    return shutil.which("npx")


def package() -> str:
    return settings.get()["plaud_mcp_package"]


def login_command() -> str:
    return f"npx -y {package()} login"


ERR_CODE = re.compile(r"\b(AUTH_REQUIRED|PERMISSION_DENIED|NOT_FOUND|UNSUPPORTED|CONFIGURATION_REQUIRED|RATE_LIMITED|TIMEOUT|UPSTREAM_ERROR|INVALID_ARGUMENT|INVALID_CURSOR)\b")


def _parse_tool_result(res: Any) -> dict:
    """Return the JSON payload of a tool result, raising PlaudError on any failure.

    The Plaud server sometimes reports errors as plain text without isError
    (e.g. "Failed to get user info: ... AUTH_REQUIRED ..."), so any non-JSON
    answer is treated as an error.
    """
    text = ""
    for c in getattr(res, "content", []) or []:
        if getattr(c, "type", None) == "text":
            text += c.text
    data: Any = getattr(res, "structuredContent", None)
    if not data and text:
        data = _extract_json(text)
    if getattr(res, "isError", False) or not isinstance(data, dict):
        m = ERR_CODE.search(text)
        raise PlaudError(_clean(text) or "Réponse vide du serveur Plaud", m.group(1) if m else None)
    err = data.get("error")
    if err:
        if isinstance(err, dict):
            raise PlaudError(_clean(err.get("message") or text), err.get("code"))
        m = ERR_CODE.search(str(err))
        raise PlaudError(_clean(str(err)), m.group(1) if m else None)
    return data


ENVELOPE = re.compile(r"<untrusted-user-data-(\w+)[^>]*>(.*?)</untrusted-user-data-\1>", re.S)


def _extract_json(text: str) -> Any:
    """Plaud wraps recording data in <untrusted-user-data-…> tags; take the JSON inside."""
    m = ENVELOPE.search(text)
    body = m.group(2) if m else text
    try:
        return json.loads(body)
    except json.JSONDecodeError:
        pass
    i, j = body.find("{"), body.rfind("}")
    if i != -1 and j > i:
        try:
            return json.loads(body[i:j + 1])
        except json.JSONDecodeError:
            pass
    return None


def _clean(msg: str) -> str:
    msg = re.sub(r"RecordingServiceError:\s*", "", msg or "").strip()
    if "AUTH_REQUIRED" in msg:
        return "Plaud n'est pas connecté (ou l'autorisation a expiré). Lance la connexion Plaud."
    return msg[:400]


@asynccontextmanager
async def session():
    """Open one MCP session (spawns the Plaud stdio server for the duration)."""
    from mcp import ClientSession, StdioServerParameters
    from mcp.client.stdio import stdio_client

    npx = npx_path()
    if not npx:
        raise PlaudError("Node.js (npx) est introuvable. Installe Node : brew install node", "NO_NODE")
    params = StdioServerParameters(
        command=npx, args=["-y", package()], env={**os.environ}
    )
    settings.DATA.mkdir(parents=True, exist_ok=True)
    with open(settings.DATA / "plaud-mcp.log", "a", encoding="utf-8") as errlog:
        async with stdio_client(params, errlog=errlog) as (read, write):
            async with ClientSession(read, write) as s:
                await asyncio.wait_for(s.initialize(), timeout=120)
                tools = await asyncio.wait_for(s.list_tools(), timeout=60)
                yield _Client(s, {t.name for t in tools.tools})


class _Client:
    """Works with both tool generations exposed by @plaud-ai/mcp:
    V2 (list_recordings / get_recording) and legacy (list_files / get_file)."""

    def __init__(self, s, tool_names: set[str]):
        self.s = s
        self.tools = tool_names
        self.v2 = "list_recordings" in tool_names and "get_recording" in tool_names

    async def call(self, tool: str, args: dict | None = None) -> dict:
        res = await asyncio.wait_for(self.s.call_tool(tool, args or {}), timeout=120)
        return _parse_tool_result(res)

    async def current_user(self) -> dict:
        return await self.call("get_current_user")

    async def list_recordings(self, since_ms: int | None = None, max_items: int = 400) -> list[dict]:
        out: list[dict] = []
        if self.v2:
            cursor = None
            while True:
                args: dict = {"limit": 50}
                if since_ms is not None:
                    args["start_date"] = int(since_ms)
                if cursor:
                    args["cursor"] = cursor
                data = await self.call("list_recordings", args)
                if "recordings" not in data:
                    raise PlaudError("Réponse inattendue de list_recordings")
                out.extend(data.get("recordings") or [])
                cursor = data.get("next_cursor")
                if not cursor or len(out) >= max_items:
                    break
        else:
            page = 1
            while True:
                args = {"page": page, "page_size": 50}
                if since_ms is not None:
                    args["date_from"] = datetime.fromtimestamp(since_ms / 1000).strftime("%Y-%m-%d")
                data = await self.call("list_files", args)
                items = data.get("data")
                if items is None:
                    items = data.get("files") or data.get("recordings")
                if items is None:
                    raise PlaudError("Réponse inattendue de list_files")
                out.extend(items)
                if len(items) < 50 or len(out) >= max_items:
                    break
                page += 1
        return [normalize(r) for r in out if (r.get("file_id") or r.get("id"))]

    async def audio_link(self, file_id: str) -> dict:
        if not self.v2:
            data = await self.call("get_file", {"file_id": file_id})
            url = data.get("presigned_url")
            if not url:
                raise PlaudError("Aucun audio téléchargeable pour cet enregistrement. Vérifie qu'il est synchronisé dans l'app Plaud.", "NO_AUDIO")
            return {"url": url, "mime": "", "size": None}
        data = await self.call("get_recording", {"file_id": file_id, "include_downloads": True})
        contents = data.get("contents") or []
        audio = [
            c for c in contents
            if str(c.get("content_type", "")).upper() in ("AUDIO", "AUDIO_TRANSCODED")
            and c.get("download_available") and c.get("download_url")
        ]
        if not audio:
            reasons = {c.get("download_unavailable_reason") for c in contents
                       if str(c.get("content_type", "")).upper() in ("AUDIO", "AUDIO_TRANSCODED")}
            reasons.discard(None)
            raise PlaudError(
                "Aucun audio téléchargeable pour cet enregistrement"
                + (f" ({', '.join(sorted(reasons))})" if reasons else "")
                + ". Vérifie qu'il est bien synchronisé depuis l'app Plaud.",
                "NO_AUDIO",
            )
        # Prefer the original over the transcoded copy.
        audio.sort(key=lambda c: 0 if str(c.get("content_type")).upper() == "AUDIO" else 1)
        c = audio[0]
        return {"url": c["download_url"], "mime": c.get("mime_type") or "", "size": c.get("object_size")}


def _parse_ts(v: Any) -> int | None:
    if v is None:
        return None
    if isinstance(v, (int, float)):
        return int(v if v > 1e12 else v * 1000)
    try:
        return int(datetime.fromisoformat(str(v).replace("Z", "+00:00")).timestamp() * 1000)
    except ValueError:
        return None


def normalize(r: dict) -> dict:
    start = (
        _parse_ts(r.get("start_at_ms"))
        or _parse_ts(r.get("start_at"))
        or _parse_ts(r.get("created_at_ms"))
        or _parse_ts(r.get("created_at"))
    )
    return {
        "id": r.get("file_id") or r.get("id"),
        "plaud_name": r.get("name") or "",
        "start_ms": start,
        "duration_ms": r.get("duration_ms") or r.get("duration"),
        "source": "plaud",
    }


def _ext_for(mime: str, url: str) -> str:
    path = url.split("?", 1)[0].lower()
    for ext in (".opus", ".ogg", ".mp3", ".m4a", ".wav", ".aac", ".webm"):
        if path.endswith(ext):
            return ext
    return {
        "audio/ogg": ".ogg", "audio/opus": ".opus", "audio/mpeg": ".mp3",
        "audio/mp4": ".m4a", "audio/wav": ".wav", "audio/x-wav": ".wav",
    }.get(mime.split(";")[0].strip(), ".audio")


def download(url: str, mime: str, dest_stem: Path, on_progress: Callable[[int, int | None], None]) -> Path:
    dest = dest_stem.with_suffix(_ext_for(mime, url))
    tmp = dest.with_suffix(dest.suffix + ".part")
    with httpx.stream("GET", url, timeout=httpx.Timeout(60, read=300), follow_redirects=True) as r:
        r.raise_for_status()
        total = int(r.headers.get("content-length") or 0) or None
        done = 0
        last = 0.0
        with open(tmp, "wb") as f:
            for chunk in r.iter_bytes(1 << 16):
                f.write(chunk)
                done += len(chunk)
                if time.time() - last > 0.25:
                    on_progress(done, total)
                    last = time.time()
        on_progress(done, total)
    from . import audio
    audio.repair_raw_opus(tmp)  # Plaud may serve bare Opus packets without a container
    tmp.replace(dest)
    return dest


def open_login_terminal() -> bool:
    """Open Terminal.app running the Plaud login (needs an interactive terminal)."""
    cmd = login_command().replace('"', '\\"')
    try:
        subprocess.Popen(
            ["osascript", "-e", f'tell application "Terminal" to do script "{cmd}"',
             "-e", 'tell application "Terminal" to activate']
        )
        return True
    except FileNotFoundError:
        return False


# ---------------- mock (NOTEPIN_MOCK=1) ----------------

class MockClient:
    """Fake Plaud for development on a machine without the account."""

    async def current_user(self) -> dict:
        return {"name": "Mock User", "email": "mock@example.com"}

    async def list_recordings(self, since_ms=None, max_items=400) -> list[dict]:
        base = int(time.time() * 1000)
        return [
            {"id": "mock_cours_ml", "plaud_name": "2026-12-01 10:00:00", "start_ms": base - 5 * 86400000, "duration_ms": 95 * 60000, "source": "plaud"},
            {"id": "mock_lecture_en", "plaud_name": "2026-12-03 14:00:00", "start_ms": base - 3 * 86400000, "duration_ms": 80 * 60000, "source": "plaud"},
            {"id": "mock_memo", "plaud_name": "2026-12-06 11:55:50", "start_ms": base - 3600000, "duration_ms": 4680, "source": "plaud"},
        ]

    async def audio_link(self, file_id: str) -> dict:
        return {"url": f"mock://{file_id}", "mime": "audio/ogg", "size": None}


@asynccontextmanager
async def client():
    if settings.MOCK:
        yield MockClient()
    else:
        async with session() as c:
            yield c


def mock_download(file_id: str, dest_stem: Path, on_progress) -> Path:
    """Generate a fake lecture audio (tones separated by silences) with ffmpeg."""
    dest = dest_stem.with_suffix(".ogg")
    secs = 150
    expr = "sin(2*PI*220*t)*0.3*(lt(mod(t\\,30)\\,24))"
    subprocess.run(
        ["ffmpeg", "-y", "-loglevel", "error", "-f", "lavfi", "-i",
         f"aevalsrc={expr}:s=16000:d={secs}", "-c:a", "libopus", str(dest)],
        check=True,
    )
    for i in range(1, 6):
        on_progress(i * 20, 100)
        time.sleep(0.1)
    return dest
