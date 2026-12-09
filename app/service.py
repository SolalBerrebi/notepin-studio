"""Entry point of the background service (macOS LaunchAgent).

launchd runs:  <projet>/.venv/bin/python -m app.service
- installs new dependencies when requirements.txt changed (after an update)
- keeps the Mac awake while the server runs (caffeinate -w <pid>)
- starts the server; if it stops, launchd restarts it (KeepAlive)
"""

from __future__ import annotations

import os
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def ensure_requirements() -> None:
    req = ROOT / "requirements.txt"
    marker = ROOT / ".venv" / ".installed"
    if marker.exists() and marker.stat().st_mtime >= req.stat().st_mtime:
        return
    uv = shutil.which("uv") or "/opt/homebrew/bin/uv"
    print("Mise à jour des dépendances…", flush=True)
    try:
        r = subprocess.run([uv, "pip", "install", "--python", sys.executable, "-r", str(req)])
    except OSError as e:
        print(f"uv introuvable ({e}) : dépendances non mises à jour", flush=True)
        return
    if r.returncode == 0 and marker.parent.exists():
        marker.touch()


def keep_awake() -> None:
    if shutil.which("caffeinate"):
        subprocess.Popen(["caffeinate", "-is", "-w", str(os.getpid())])


def main() -> None:
    os.chdir(ROOT)
    os.environ["NOTEPIN_SERVICE"] = "1"
    ensure_requirements()
    keep_awake()
    from app.main import run
    run()


if __name__ == "__main__":
    main()
