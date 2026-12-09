"""In-app updates for installations made with install.sh (a git checkout of the GitHub repository).

check()  fetches the repository and counts the new commits on the tracked branch.
apply()  fast-forwards to them; the background service then restarts and installs new dependencies.
Your data (data/, Notes/, profiles.json, your own skills and templates) is never touched.
"""

from __future__ import annotations

import shutil
import subprocess
import time

from . import settings

_cache: dict = {"at": 0.0, "result": None}


def _git(*args: str, timeout: float = 30) -> subprocess.CompletedProcess:
    return subprocess.run(["git", "-C", str(settings.ROOT), *args], capture_output=True, text=True, timeout=timeout)


def is_checkout() -> bool:
    return bool(shutil.which("git")) and (settings.ROOT / ".git").exists()


def check(force: bool = False) -> dict:
    if not is_checkout():
        return {"supported": False}
    if not force and _cache["result"] and time.time() - _cache["at"] < 3600:
        return _cache["result"]
    res: dict = {"supported": True}
    try:
        res["current"] = _git("rev-parse", "--short", "HEAD").stdout.strip()
        fetch = _git("fetch", "--quiet", timeout=40)
        if fetch.returncode != 0:
            res["error"] = "Impossible de joindre GitHub pour vérifier les mises à jour."
        else:
            count = _git("rev-list", "--count", "HEAD..@{u}").stdout.strip()
            res["available"] = int(count or 0)
            if res["available"]:
                log = _git("log", "--format=%s", "-n", "8", "HEAD..@{u}").stdout.strip()
                res["changes"] = [line for line in log.splitlines() if line][:8]
        res["local_changes"] = [line[3:] for line in _git("status", "--porcelain", "--untracked-files=no").stdout.splitlines()]
    except (OSError, subprocess.TimeoutExpired) as e:
        res["error"] = f"Vérification impossible : {e}"
    _cache.update(at=time.time(), result=res)
    return res


def apply() -> dict:
    if not is_checkout():
        raise RuntimeError("Ce dossier n'a pas été installé avec l'installateur : télécharge la nouvelle version à la main.")
    r = _git("pull", "--ff-only", timeout=120)
    _cache.update(at=0.0, result=None)
    if r.returncode != 0:
        changed = [line[3:] for line in _git("status", "--porcelain", "--untracked-files=no").stdout.splitlines()]
        hint = (" Tu as modifié des fichiers fournis avec Notepin Studio (" + ", ".join(changed[:4]) + ") : "
                "copie tes modifications dans un nouveau dossier (par exemple un nouveau skill), puis annule-les "
                "dans le fichier d'origine." if changed else "")
        raise RuntimeError("La mise à jour a échoué." + hint + " Détail : " + (r.stderr or r.stdout).strip()[-400:])
    return {"updated": True, "current": _git("rev-parse", "--short", "HEAD").stdout.strip()}
