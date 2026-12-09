"""API keys, stored in the macOS login keychain (never in data/ or settings.json).

Items: service "Notepin Studio", account = the key name ("anthropic", "api:openai", "api:mistral"...).
The key goes to `security` through stdin, so it never appears in the process list.
"""

from __future__ import annotations

import re
import subprocess

SERVICE = "Notepin Studio"
_ACCOUNT = re.compile(r"^[a-z0-9:_\-]{1,40}$")
_KEY = re.compile(r"^[A-Za-z0-9_\-\.:+/=]{8,400}$")
_cache: dict[str, str | None] = {}


def _check_account(account: str) -> None:
    if not _ACCOUNT.match(account):
        raise ValueError("Nom de clé invalide.")


def get(account: str) -> str | None:
    _check_account(account)
    if account in _cache:
        return _cache[account]
    try:
        r = subprocess.run(["security", "find-generic-password", "-s", SERVICE, "-a", account, "-w"],
                           capture_output=True, text=True, timeout=10)
        value = r.stdout.strip() if r.returncode == 0 else None
    except (OSError, subprocess.TimeoutExpired):
        value = None
    _cache[account] = value or None
    return _cache[account]


def put(account: str, key: str) -> None:
    _check_account(account)
    key = key.strip()
    if not _KEY.match(key):
        raise ValueError("Cette clé ne ressemble pas à une clé API (lettres, chiffres, tirets, sans espace).")
    cmd = f'add-generic-password -U -s "{SERVICE}" -a "{account}" -l "{SERVICE} ({account})" -w "{key}"\n'
    r = subprocess.run(["security", "-i"], input=cmd, capture_output=True, text=True, timeout=15)
    if r.returncode != 0 or "error" in (r.stderr or "").lower():
        raise RuntimeError("Impossible d'enregistrer la clé dans le Trousseau : " + (r.stderr or r.stdout).strip()[-200:])
    _cache[account] = key


def delete(account: str) -> None:
    _check_account(account)
    subprocess.run(["security", "delete-generic-password", "-s", SERVICE, "-a", account],
                   capture_output=True, text=True, timeout=10)
    _cache.pop(account, None)


def hint(account: str) -> str | None:
    """'…a1b2' for display: enough to recognise a key, useless to anyone else."""
    k = get(account)
    return f"…{k[-4:]}" if k else None
