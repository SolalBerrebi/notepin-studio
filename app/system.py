"""Mac information, live resource usage and toolchain checks."""

from __future__ import annotations

import platform
import shutil
import subprocess
import time

import psutil

from . import settings

_static: dict | None = None
_tools: dict | None = None
_tools_at = 0.0


def _sysctl(key: str) -> str:
    try:
        return subprocess.run(["sysctl", "-n", key], capture_output=True, text=True, timeout=3).stdout.strip()
    except (FileNotFoundError, subprocess.TimeoutExpired):
        return ""


def static_info() -> dict:
    global _static
    if _static is None:
        ram = int(_sysctl("hw.memsize") or 0) or psutil.virtual_memory().total
        chip = _sysctl("machdep.cpu.brand_string") or platform.processor() or platform.machine()
        _static = {
            "chip": chip,
            "ram_gb": round(ram / 2**30, 1),
            "cores": psutil.cpu_count(logical=False) or psutil.cpu_count(),
            "apple_silicon": platform.system() == "Darwin" and platform.machine() == "arm64",
            "os": f"{platform.system()} {platform.release()}",
        }
    return _static


def live(worker_pids: list[int] | None = None) -> dict:
    vm = psutil.virtual_memory()
    sw = psutil.swap_memory()
    worker_rss = 0
    for pid in worker_pids or []:
        try:
            p = psutil.Process(pid)
            worker_rss += p.memory_info().rss
            for c in p.children(recursive=True):
                worker_rss += c.memory_info().rss
        except psutil.Error:
            pass
    return {
        "t": time.time(),
        "cpu": psutil.cpu_percent(interval=None),
        "ram_used_gb": round((vm.total - vm.available) / 2**30, 1),
        "ram_total_gb": round(vm.total / 2**30, 1),
        "ram_pct": vm.percent,
        "swap_gb": round(sw.used / 2**30, 1),
        "worker_gb": round(worker_rss / 2**30, 2),
    }


def latex_command() -> tuple[str, str] | None:
    """(engine name, compile command template) for the notes.tex in the cwd."""
    pref = settings.get().get("latex_engine", "auto")
    has_latexmk = shutil.which("latexmk") and shutil.which("lualatex")
    has_tectonic = shutil.which("tectonic")
    if pref in ("auto", "latexmk") and has_latexmk:
        return ("latexmk", "latexmk -lualatex -interaction=nonstopmode -halt-on-error -file-line-error notes.tex")
    if pref == "xelatex" and shutil.which("latexmk") and shutil.which("xelatex"):
        return ("xelatex", "latexmk -xelatex -interaction=nonstopmode -halt-on-error -file-line-error notes.tex")
    if pref in ("auto", "tectonic") and has_tectonic:
        return ("tectonic", "tectonic -X compile --keep-logs notes.tex")
    if has_latexmk:
        return ("latexmk", "latexmk -lualatex -interaction=nonstopmode -halt-on-error -file-line-error notes.tex")
    return None


def claude_path() -> str | None:
    found = shutil.which("claude")
    if found:
        return found
    for cand in ("~/.claude/local/claude", "~/.local/bin/claude", "/opt/homebrew/bin/claude", "/usr/local/bin/claude"):
        p = __import__("pathlib").Path(cand).expanduser()
        if p.exists():
            return str(p)
    return None


def tools(force: bool = False) -> dict:
    global _tools, _tools_at
    if _tools is not None and not force and time.time() - _tools_at < 60:
        return _tools
    try:
        import importlib.util
        mlx_ok = importlib.util.find_spec("mlx_audio") is not None
    except (ImportError, ValueError):
        mlx_ok = False
    latex = latex_command()
    _tools = {
        "ffmpeg": bool(shutil.which("ffmpeg")),
        "node": bool(shutil.which("npx")),
        "claude": bool(claude_path()),
        "latex": latex[0] if latex else None,
        "mlx_audio": mlx_ok or settings.MOCK,
    }
    _tools_at = time.time()
    return _tools


# ---------------- remote access (Tailscale Serve) ----------------

def tailscale_cli() -> str | None:
    from pathlib import Path
    for c in (shutil.which("tailscale"), "/Applications/Tailscale.app/Contents/MacOS/Tailscale",
              "/opt/homebrew/bin/tailscale", "/usr/local/bin/tailscale"):
        if c and Path(c).exists():
            return c
    return None


def _run_json(cmd: list[str]) -> dict | None:
    import json
    try:
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=8)
        return json.loads(r.stdout) if r.stdout.strip().startswith("{") else None
    except (subprocess.TimeoutExpired, ValueError, OSError):
        return None


def remote_status(port: int) -> dict:
    cli = tailscale_cli()
    if not cli:
        return {"installed": False}
    st = _run_json([cli, "status", "--json"]) or {}
    dns = ((st.get("Self") or {}).get("DNSName") or "").rstrip(".")
    running = st.get("BackendState") == "Running"
    serve = _run_json([cli, "serve", "status", "--json"]) or {}
    serving = f":{port}" in str(serve) or f"127.0.0.1:{port}" in str(serve)
    return {
        "installed": True,
        "running": running,
        "dns": dns,
        "serving": serving and running,
        "url": f"https://{dns}" if serving and running and dns else None,
    }


_pending_link: dict = {"url": None}


def remote_enable(port: int) -> dict:
    """`tailscale serve --bg <port>`: shares the app with your own devices only (not the internet)."""
    import re
    import threading
    cli = tailscale_cli()
    if not cli:
        return {"ok": False, "error": "Tailscale n'est pas installé."}
    proc = subprocess.Popen([cli, "serve", "--bg", str(port)], stdout=subprocess.PIPE,
                            stderr=subprocess.STDOUT, text=True)
    lines: list[str] = []
    found = threading.Event()

    def reader():
        for line in proc.stdout:  # type: ignore[union-attr]
            lines.append(line)
            m = re.search(r"https://login\.tailscale\.com/\S+", line)
            if m:
                _pending_link["url"] = m.group(0)
                found.set()
        found.set()
    threading.Thread(target=reader, daemon=True).start()
    found.wait(timeout=15)
    try:
        code = proc.wait(timeout=1)
    except subprocess.TimeoutExpired:
        code = None   # still waiting for the user to enable HTTPS in the tailnet
    out = "".join(lines)
    return {"ok": code == 0, "waiting": code is None, "action_url": _pending_link["url"] if code != 0 else None,
            "output": out[-600:]}


def remote_disable(port: int) -> dict:
    cli = tailscale_cli()
    if not cli:
        return {"ok": False}
    r = subprocess.run([cli, "serve", "--https=443", "off"], capture_output=True, text=True, timeout=10)
    return {"ok": r.returncode == 0, "output": (r.stdout + r.stderr)[-400:]}
