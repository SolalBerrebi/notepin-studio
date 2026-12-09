"""Who writes the notes: Claude Code, Codex (ChatGPT subscription) or any OpenAI-compatible chat API.

  claude      Claude Code with the user's Claude subscription (Pro, Max)
  claude-key  Claude Code with an Anthropic API key (pay per use)
  codex       OpenAI Codex CLI with the user's ChatGPT subscription (Plus, Pro, Business…)
  api         one-pass writing through an OpenAI-compatible API: OpenAI, Mistral, Gemini, OpenRouter,
              or a local model (Ollama, LM Studio). No agent: Notepin Studio pastes the files in.

Claude Code compiles the LaTeX and reads the PDF itself. For the other writers Notepin Studio
compiles notes.tex and sends the errors back to the model (up to MAX_FIXES rounds).
"""

from __future__ import annotations

import json
import os
import re
import shutil
import signal
import subprocess
import time
from pathlib import Path
from typing import TYPE_CHECKING

from . import keychain, settings, system

if TYPE_CHECKING:  # pragma: no cover
    from .notes import NoteRun

MAX_FIXES = 3

WRITERS: list[dict] = [
    {
        "key": "claude", "engine": "claude", "label": "Claude", "sub": "abonnement Claude (Pro ou Max)",
        "blurb": "Le plus soigné : Claude Code rédige, compile le PDF, le relit et corrige lui-même.",
    },
    {
        "key": "claude-key", "engine": "claude", "label": "Claude", "sub": "clé API Anthropic",
        "key_account": "anthropic", "key_url": "https://console.anthropic.com/settings/keys",
        "blurb": "Même qualité que l'abonnement, facturé à l'usage sur ton compte Anthropic.",
    },
    {
        "key": "codex", "engine": "codex", "label": "ChatGPT", "sub": "abonnement ChatGPT (Plus, Pro…)",
        "blurb": "Via Codex, l'agent d'OpenAI, avec ton compte ChatGPT. Notepin Studio compile le PDF et lui renvoie les erreurs.",
    },
    {
        "key": "api", "engine": "api", "label": "Autre modèle", "sub": "clé API ou modèle local",
        "blurb": "OpenAI, Mistral, Gemini, OpenRouter… ou un modèle gratuit sur ton Mac (Ollama, LM Studio). Rédaction en une passe.",
    },
]

API_PRESETS: dict[str, dict] = {
    "openai": {"label": "OpenAI", "base_url": "https://api.openai.com/v1", "key_url": "https://platform.openai.com/api-keys"},
    "mistral": {"label": "Mistral", "base_url": "https://api.mistral.ai/v1", "key_url": "https://console.mistral.ai/api-keys"},
    "gemini": {"label": "Google Gemini", "base_url": "https://generativelanguage.googleapis.com/v1beta/openai",
               "key_url": "https://aistudio.google.com/apikey"},
    "openrouter": {"label": "OpenRouter", "base_url": "https://openrouter.ai/api/v1", "key_url": "https://openrouter.ai/keys"},
    "ollama": {"label": "Ollama (local)", "base_url": "http://localhost:11434/v1", "local": True,
               "help": "Installe et ouvre l'app Ollama (ollama.com), puis télécharge un modèle dans le Terminal, par exemple : ollama pull qwen3:14b"},
    "lmstudio": {"label": "LM Studio (local)", "base_url": "http://localhost:1234/v1", "local": True,
                 "help": "Lance LM Studio, charge un modèle et active le serveur local (onglet Developer)."},
    "custom": {"label": "Autre (URL compatible OpenAI)", "base_url": "", "optional_key": True},
}


def get(key: str | None) -> dict:
    return next((w for w in WRITERS if w["key"] == key), WRITERS[0])


def current() -> dict:
    return get(settings.get().get("writer"))


# ---------------- detection ----------------

def codex_path() -> str | None:
    found = shutil.which("codex")
    if found:
        return found
    for cand in ("/opt/homebrew/bin/codex", "/usr/local/bin/codex", "~/.local/bin/codex", "~/.npm-global/bin/codex"):
        p = Path(cand).expanduser()
        if p.exists():
            return str(p)
    return None


def claude_logged_in() -> bool:
    if (Path.home() / ".claude" / ".credentials.json").exists():
        return True
    try:
        return subprocess.run(["security", "find-generic-password", "-s", "Claude Code-credentials"],
                              capture_output=True, timeout=5).returncode == 0
    except (OSError, subprocess.TimeoutExpired):
        return False


def codex_logged_in() -> tuple[bool, str]:
    exe = codex_path()
    if not exe:
        return False, ""
    try:
        r = subprocess.run([exe, "login", "status"], capture_output=True, text=True, timeout=15)
        out = (r.stdout + r.stderr).strip()
        return r.returncode == 0 and "not logged" not in out.lower(), out.splitlines()[-1] if out else ""
    except (OSError, subprocess.TimeoutExpired):
        return False, ""


def api_config() -> dict:
    s = settings.get()
    preset_key = s.get("api_preset") or "openai"
    preset = API_PRESETS.get(preset_key, API_PRESETS["custom"])
    base = (s.get("api_base_url") or "").strip() if preset_key == "custom" else preset["base_url"]
    return {"preset": preset_key, "base_url": base.rstrip("/"), "model": (s.get("api_model") or "").strip(),
            "account": f"api:{preset_key}", "local": bool(preset.get("local")),
            "optional_key": bool(preset.get("optional_key"))}


_status_cache: dict = {"at": 0.0, "data": None}


def status(force: bool = False) -> list[dict]:
    """Each writer with ready / reason, for the settings and the note step."""
    if not force and _status_cache["data"] and time.time() - _status_cache["at"] < 20:
        return _status_cache["data"]
    has_claude = bool(system.claude_path())
    out = []
    for w in WRITERS:
        st: dict = {**w}
        if w["key"] == "claude":
            st["installed"] = has_claude
            st["logged_in"] = has_claude and claude_logged_in()
            st["ready"] = st["logged_in"]
            st["reason"] = ("" if st["ready"] else "Claude Code n'est pas installé." if not has_claude
                            else "Claude Code n'est pas connecté à ton compte.")
        elif w["key"] == "claude-key":
            st["installed"] = has_claude
            st["key_hint"] = keychain.hint("anthropic")
            st["ready"] = has_claude and bool(st["key_hint"])
            st["reason"] = ("" if st["ready"] else "Claude Code n'est pas installé." if not has_claude
                            else "Ajoute ta clé API Anthropic.")
        elif w["key"] == "codex":
            st["installed"] = bool(codex_path())
            ok, detail = codex_logged_in()
            st["logged_in"] = ok
            st["detail"] = ("Connecté avec ton compte ChatGPT." if "chatgpt" in detail.lower()
                            else "Connecté avec une clé API OpenAI." if "api key" in detail.lower() else detail)
            st["ready"] = ok
            st["reason"] = ("" if ok else "Codex n'est pas installé." if not st["installed"]
                            else "Codex n'est pas connecté à ton compte ChatGPT.")
        else:
            cfg = api_config()
            st.update(cfg)
            st["key_hint"] = keychain.hint(cfg["account"])
            need_key = not cfg["local"] and not cfg["optional_key"]
            missing = ("Choisis l'adresse de l'API." if not cfg["base_url"] else "Choisis un modèle." if not cfg["model"]
                       else "Ajoute ta clé API." if need_key and not st["key_hint"] else "")
            st["ready"], st["reason"] = not missing, missing
        out.append(st)
    _status_cache.update(at=time.time(), data=out)
    return out


def invalidate() -> None:
    _status_cache.update(at=0.0, data=None)


def ready_or_raise(key: str) -> dict:
    st = next(s for s in status(force=True) if s["key"] == get(key)["key"])
    if not st["ready"] and not settings.MOCK:
        raise RuntimeError(f"{st['label']} ({st['sub']}) n'est pas prêt : {st['reason']} Voir Réglages, Rédaction.")
    return st


# ---------------- LaTeX compile & fix loop (writers other than Claude Code) ----------------

def compile_pdf(ws: Path) -> tuple[bool, str]:
    latex = system.latex_command()
    if not latex:
        return False, "Aucun moteur LaTeX installé (installe Tectonic : brew install tectonic)."
    env = {**os.environ, "PATH": ":".join(["/Library/TeX/texbin", "/opt/homebrew/bin", "/usr/local/bin", os.environ.get("PATH", "")])}
    (ws / "notes.pdf").unlink(missing_ok=True)
    try:
        r = subprocess.run(latex[1], shell=True, cwd=ws, capture_output=True, text=True, timeout=600, env=env)
    except subprocess.TimeoutExpired:
        return False, "La compilation a dépassé 10 minutes (boucle infinie dans une figure ?)."
    if r.returncode == 0 and (ws / "notes.pdf").exists():
        return True, ""
    log = (ws / "notes.log").read_text("utf-8", errors="replace") if (ws / "notes.log").exists() else ""
    log = log or (r.stdout + r.stderr)
    lines = log.splitlines()
    errs = [i for i, line in enumerate(lines) if line.startswith("!") or re.match(r"^\S*\.tex:\d+: ", line)
            or line.lower().startswith("error:")]
    if errs:
        i = errs[0]
        excerpt = "\n".join(lines[i: i + 14])
    else:
        excerpt = "\n".join(lines[-30:])
    return False, excerpt[-3000:]


def fix_prompt(error: str, engine: str) -> str:
    how = ("Corrige `notes.tex` (ne compile pas toi-même)." if engine == "codex"
           else "Renvoie le fichier `notes.tex` complet corrigé, dans un seul bloc ```latex.")
    return (f"La compilation de notes.tex a échoué. Extrait du journal :\n\n```\n{error}\n```\n\n"
            f"{how} Garde tout le contenu ; corrige seulement ce qui empêche la compilation "
            "(simplifie la figure fautive si besoin).")


# ---------------- Codex ----------------

class CodexWriter:
    def __init__(self, run: "NoteRun"):
        self.run = run

    def handle(self, ev: dict) -> None:
        r, t = self.run, ev.get("type")
        if t == "thread.started":
            r.session_id = ev.get("thread_id") or r.session_id
            r._bump("Codex démarre", 0.05)
            r.on_log("Codex (ChatGPT) · session " + str(r.session_id or "?")[:8])
        elif t in ("item.started", "item.completed"):
            item = ev.get("item") or {}
            kind = item.get("type")
            if kind == "command_execution" and t == "item.started":
                r._tool("Bash", {"command": item.get("command", "")})
            elif kind == "file_change" and t == "item.completed":
                for ch in item.get("changes") or []:
                    r._tool("Write" if ch.get("kind") == "add" else "Edit", {"file_path": ch.get("path", "")})
            elif kind == "agent_message" and t == "item.completed":
                text = re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", (item.get("text") or "")).strip()  # [notes.tex](/abs/path)
                if text:
                    r.result_text = text
                    r.on_log("💬 " + text.replace("\n", " ")[:220])
            elif kind == "reasoning" and t == "item.completed":
                r._bump("Réflexion", max(r.progress, 0.15))
            elif kind == "error":
                r.on_log("⚠ " + str(item.get("message", ""))[:220])
        elif t == "turn.completed":
            u = ev.get("usage") or {}
            r.tokens = (r.tokens or 0) + int(u.get("input_tokens") or 0) + int(u.get("output_tokens") or 0)
        elif t in ("turn.failed", "error"):
            r.is_error = True
            err = ev.get("error") or {}
            r.result_text = str(err.get("message") if isinstance(err, dict) else err or ev.get("message") or "Codex a échoué.")

    def turn(self, ws: Path, prompt: str, resume: str | None) -> None:
        exe = codex_path()
        if not exe:
            raise RuntimeError("Codex n'est pas installé (Réglages, Rédaction).")
        s = settings.get()
        cmd = [exe, "exec", "--json", "--skip-git-repo-check", "--ignore-user-config", "-s", "workspace-write", "-C", str(ws)]
        if s.get("codex_model"):
            cmd += ["-m", s["codex_model"]]
        if s.get("codex_effort"):
            cmd += ["-c", f'model_reasoning_effort="{s["codex_effort"]}"']
        if resume:
            cmd += ["resume", resume]
        cmd += ["-"]
        self.run.is_error = False
        self.run.stream(cmd, ws, prompt, self.handle, os.environ.copy())
        if self.run.is_error:
            raise RuntimeError("Codex : " + (self.run.result_text or "erreur inconnue"))


# ---------------- OpenAI-compatible API ----------------

def _read(p: Path, limit: int | None = None) -> str:
    try:
        t = p.read_text("utf-8", errors="replace")
    except OSError:
        return ""
    return t if limit is None or len(t) <= limit else t[:limit] + "\n[… tronqué …]"


def api_messages(ws: Path, prompt: str, fmt: str) -> list[dict]:
    """System: rules + skills + layout guide. User: context, transcript, support text."""
    skills_dir = ws / ".claude" / "skills"
    parts = [_read(ws / "INSTRUCTIONS.md")]
    for skill in sorted(skills_dir.iterdir()) if skills_dir.exists() else []:
        if skill.name == "latex-notes-design" and fmt != "pdf":
            continue
        parts.append(f"\n\n---\n# Fichier .claude/skills/{skill.name}/SKILL.md\n\n" + _read(skill / "SKILL.md"))
        if skill.name == "latex-notes-design":
            parts.append("\n\n## Exemple de rendu attendu (example.tex)\n\n```latex\n" + _read(skill / "example.tex", 12000) + "\n```")
    if (ws / "template.tex").exists():
        parts.append("\n\n---\n# Gabarit imposé (template.tex)\n\n```latex\n" + _read(ws / "template.tex", 15000) + "\n```")
    user = [prompt, "", "---", "# CONTEXT.md", "", _read(ws / "CONTEXT.md"), "", "---", "# transcript.md", "", _read(ws / "transcript.md")]
    texts = sorted((ws / "support" / "_text").glob("*.txt")) if (ws / "support" / "_text").exists() else []
    budget = 60000
    for t in texts:
        body = _read(t, budget)
        budget -= len(body)
        user += ["", "---", f"# support/_text/{t.name}", "", body]
        if budget <= 0:
            break
    return [{"role": "system", "content": "".join(parts)}, {"role": "user", "content": "\n".join(user)}]


FENCE = re.compile(r"```(?:latex|tex|markdown|md)?[ \t]*\n(.*?)```", re.S)


def extract_file(reply: str, fmt: str) -> str:
    blocks = FENCE.findall(reply)
    if blocks:
        best = max(blocks, key=len)
    else:
        best = reply.strip()
        if fmt == "pdf" and "\\documentclass" in best:
            best = best[best.index("\\documentclass"):]
    if fmt == "pdf" and "\\documentclass" not in best:
        raise RuntimeError("Le modèle n'a pas renvoyé de document LaTeX complet. Essaie un modèle plus capable.")
    return best.strip() + "\n"


class ApiWriter:
    """Stateless chat API; the conversation is kept in .notepin-chat.json for fixes and revisions."""

    def __init__(self, run: "NoteRun"):
        self.run = run
        self.cfg = api_config()

    def _key(self) -> str | None:
        return keychain.get(self.cfg["account"])

    def chat(self, messages: list[dict]) -> str:
        import httpx
        cfg, run = self.cfg, self.run
        headers = {"Content-Type": "application/json"}
        key = self._key()
        if key:
            headers["Authorization"] = f"Bearer {key}"
        if cfg["preset"] == "openrouter":
            headers["X-Title"] = "Notepin Studio"
        body = {"model": cfg["model"], "messages": messages, "stream": True}
        out: list[str] = []
        last = 0.0
        run.on_log(f"Requête à {API_PRESETS.get(cfg['preset'], {}).get('label', cfg['base_url'])} · modèle {cfg['model']}")
        try:
            with httpx.Client(timeout=httpx.Timeout(30.0, read=600.0)) as client:
                with client.stream("POST", cfg["base_url"] + "/chat/completions", headers=headers, json=body) as resp:
                    if resp.status_code >= 400:
                        detail = resp.read().decode("utf-8", "replace")[:500]
                        raise RuntimeError(f"L'API a répondu {resp.status_code} : {detail}")
                    for line in resp.iter_lines():
                        if run.cancelled:
                            raise RuntimeError("Annulé")
                        if not line.startswith("data:"):
                            continue
                        data = line[5:].strip()
                        if data == "[DONE]":
                            break
                        try:
                            ev = json.loads(data)
                        except json.JSONDecodeError:
                            continue
                        if ev.get("usage"):
                            u = ev["usage"]
                            run.tokens = (run.tokens or 0) + int(u.get("prompt_tokens") or 0) + int(u.get("completion_tokens") or 0)
                        for ch in ev.get("choices") or []:
                            piece = (ch.get("delta") or {}).get("content")
                            if piece:
                                out.append(piece)
                        if time.time() - last > 1.0:
                            last = time.time()
                            words = len("".join(out).split())
                            run._bump(f"Rédaction de la note ({words} mots)", 0.2 + 0.55 * min(1.0, words / 4000))
        except httpx.ConnectError:
            hint = API_PRESETS.get(cfg["preset"], {}).get("help", "")
            raise RuntimeError(f"Impossible de joindre {cfg['base_url']}. {hint}".strip())
        except httpx.TimeoutException:
            raise RuntimeError("L'API n'a pas répondu à temps (modèle trop lent ou surchargé).")
        return "".join(out)

    def turn(self, ws: Path, prompt: str, resume: str | None, fmt: str) -> None:
        chat_file = ws / ".notepin-chat.json"
        if resume and chat_file.exists():
            messages = json.loads(chat_file.read_text("utf-8"))
            # Only the latest version of the file matters: older answers become a placeholder and the
            # last one holds the file as it is now (the user may have edited it by hand).
            # Roles keep alternating user / assistant, as every API requires.
            answers = [i for i, m in enumerate(messages) if m["role"] == "assistant"]
            for i in answers[:-1]:
                messages[i]["content"] = "[version précédente du fichier, remplacée par la suivante]"
            current = ws / ("notes.tex" if fmt == "pdf" else "notes.md")
            if answers and current.exists():
                messages[answers[-1]]["content"] = f"```{'latex' if fmt == 'pdf' else 'markdown'}\n{_read(current)}```"
            want = "notes.tex" if fmt == "pdf" else "notes.md"
            messages.append({"role": "user", "content": prompt + f"\n\nRenvoie le fichier `{want}` complet, dans un seul bloc de code."})
        else:
            messages = api_messages(ws, prompt, fmt)
        self.run._bump("Envoi de la transcription au modèle", 0.1)
        reply = self.chat(messages)
        text = extract_file(reply, fmt)
        (ws / ("notes.tex" if fmt == "pdf" else "notes.md")).write_text(text, "utf-8")
        self.run.on_log(f"✎ {'notes.tex' if fmt == 'pdf' else 'notes.md'} ({len(text.split())} mots)")
        messages.append({"role": "assistant", "content": reply})
        chat_file.write_text(json.dumps(messages, ensure_ascii=False), "utf-8")
        self.run.session_id = "api"
        self.run.result_text = f"Note rédigée par {self.cfg['model']}."


def list_models() -> list[str]:
    import httpx
    cfg = api_config()
    if not cfg["base_url"]:
        raise RuntimeError("Choisis d'abord l'adresse de l'API.")
    headers = {}
    key = keychain.get(cfg["account"])
    if key:
        headers["Authorization"] = f"Bearer {key}"
    try:
        r = httpx.get(cfg["base_url"] + "/models", headers=headers, timeout=15)
    except httpx.HTTPError as e:
        hint = API_PRESETS.get(cfg["preset"], {}).get("help", "")
        raise RuntimeError(f"Impossible de joindre {cfg['base_url']} ({type(e).__name__}). {hint}".strip())
    if r.status_code >= 400:
        raise RuntimeError(f"L'API a répondu {r.status_code} : {r.text[:300]}")
    data = r.json().get("data") or r.json().get("models") or []
    ids = [str(m.get("id") or m.get("name")).removeprefix("models/") for m in data if isinstance(m, dict)]
    return sorted(set(i for i in ids if i and i != "None"))


# ---------------- terminal helpers (logins) ----------------

def open_terminal(command: str) -> bool:
    cmd = command.replace("\\", "\\\\").replace('"', '\\"')
    try:
        subprocess.Popen(["osascript", "-e", f'tell application "Terminal" to do script "{cmd}"',
                          "-e", 'tell application "Terminal" to activate'])
        return True
    except FileNotFoundError:
        return False


def login_command(key: str) -> str:
    path = 'export PATH="/opt/homebrew/bin:/usr/local/bin:$HOME/.local/bin:$PATH"; '
    if key == "codex":
        install = "" if codex_path() else "brew install codex && "
        return path + install + "codex login && echo && echo 'Connecté. Tu peux fermer cette fenêtre et revenir dans Notepin Studio.'"
    install = "" if system.claude_path() else "curl -fsSL https://claude.ai/install.sh | bash && "
    return (path + install + "echo 'Connecte-toi à ton compte Claude, puis tape /exit et Entrée.' && claude")


def kill(proc: subprocess.Popen | None) -> None:
    if proc and proc.poll() is None:
        try:
            os.killpg(proc.pid, signal.SIGTERM)
        except (ProcessLookupError, PermissionError):
            proc.terminate()
