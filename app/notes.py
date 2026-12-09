"""Note generation with Claude Code in headless mode (`claude -p`, stream-json).

Each note gets its own workspace:
  data/notes/<recording>/<stamp>-<skill>/
    transcript.md          the lecture transcript (timestamped sections)
    CONTEXT.md             course metadata + your instructions
    CLAUDE.md              hard rules (output names, compile command, honesty)
    template.tex           optional, copied from templates/
    .claude/skills/...     the chosen skill + the shared LaTeX design skill
Claude writes notes.tex (+ figures), compiles it, fixes errors, and we copy notes.pdf to Notes/.
"""

from __future__ import annotations

import json
import os
import re
import shutil
import signal
import subprocess
import time
from datetime import datetime
from pathlib import Path
from typing import Callable

from . import db, keychain, profiles, settings, support, system, transcripts, writers

DESIGN_SKILL = "latex-notes-design"
BASE_SKILL = "cours-magistral"   # lecture skills build on it (each profile names its own base, see profiles.py)

# Passed with --settings from a file outside the workspace: project-level permissions of an
# untrusted folder are ignored by Claude Code, flag settings are not.
PERMISSIONS = {
    "allow": [
        "Read", "Write", "Edit", "MultiEdit", "Glob", "Grep", "Skill", "TodoWrite",
        "Bash(latexmk *)", "Bash(lualatex *)", "Bash(xelatex *)", "Bash(pdflatex *)",
        "Bash(tectonic *)", "Bash(python3 *)", "Bash(ls *)", "Bash(tail *)", "Bash(grep *)",
        "Bash(cat *)", "Bash(cp *)", "Bash(mkdir *)",
    ],
    "deny": ["WebFetch", "WebSearch"],
}


# ---------------- skills & templates ----------------

def _frontmatter(text: str) -> dict:
    m = re.match(r"^---\n(.*?)\n---", text, re.S)
    out: dict = {}
    if m:
        for line in m.group(1).splitlines():
            if ":" in line:
                k, v = line.split(":", 1)
                out[k.strip()] = v.strip().strip('"')
    h1 = re.search(r"^# (.+)$", text, re.M)
    if h1:
        out["label"] = h1.group(1).strip()
    return out


def list_skills() -> list[dict]:
    skills = []
    for d in sorted(settings.SKILLS_DIR.iterdir()) if settings.SKILLS_DIR.exists() else []:
        f = d / "SKILL.md"
        if not f.exists() or d.name == DESIGN_SKILL:
            continue
        meta = _frontmatter(f.read_text("utf-8"))
        profs = [p.strip() for p in (meta.get("profiles") or profiles.DEFAULT_KEY).split(",") if p.strip()]
        skills.append({
            "key": d.name,
            "label": meta.get("label", d.name),
            "description": meta.get("description", ""),
            "icon": meta.get("icon", ""),
            "profiles": profs,
            "order": int(meta.get("order", "50")) if str(meta.get("order", "50")).isdigit() else 50,
        })
    skills.sort(key=lambda s: (s["order"], s["label"]))
    return skills


def list_templates() -> list[dict]:
    out = []
    if settings.TEMPLATES_DIR.exists():
        for f in sorted(settings.TEMPLATES_DIR.glob("*.tex")):
            out.append({"key": f.name, "label": f.stem.replace("-", " ").replace("_", " ")})
    return out


# ---------------- workspace ----------------

def _safe(s: str) -> str:
    s = re.sub(r"[^\w .\-]", " ", s, flags=re.UNICODE)
    return re.sub(r"\s+", " ", s).strip()[:80] or "Cours"


JOURS = ["lundi", "mardi", "mercredi", "jeudi", "vendredi", "samedi", "dimanche"]
MOIS = ["janvier", "février", "mars", "avril", "mai", "juin", "juillet", "août",
        "septembre", "octobre", "novembre", "décembre"]


def french_date(ms: int) -> str:
    d = datetime.fromtimestamp(ms / 1000)
    day = "1er" if d.day == 1 else str(d.day)
    return f"{JOURS[d.weekday()]} {day} {MOIS[d.month - 1]} {d.year}, {d.hour}h{d.minute:02d}"


def recording_title(rec: dict) -> str:
    return rec.get("title") or rec.get("course") or rec.get("plaud_name") or rec["id"]


RULES_FILE = {"claude": "CLAUDE.md", "codex": "AGENTS.md", "api": "INSTRUCTIONS.md"}


def prepare_workspace(rec: dict, params: dict, engine: str = "claude") -> Path:
    """engine: claude (Claude Code), codex (Codex CLI) or api (one-pass chat model, see writers.py)."""
    stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    ws = settings.NOTES_WORK_DIR / rec["id"] / f"{stamp}-{params['skill']}"
    (ws / ".claude" / "skills").mkdir(parents=True, exist_ok=True)
    (ws / "figures").mkdir(exist_ok=True)

    prof = profiles.of_recording(rec)
    shutil.copy(rec["transcript_path"], ws / "transcript.md")
    voices = transcripts.summary(rec) if transcripts.json_path(rec["id"]).exists() else {"diarized": False}
    for name in {params["skill"], prof.get("base_skill") or DESIGN_SKILL, DESIGN_SKILL}:
        src = settings.SKILLS_DIR / name
        if src.exists():
            shutil.copytree(src, ws / ".claude" / "skills" / name, dirs_exist_ok=True)
    preamble = settings.SKILLS_DIR / DESIGN_SKILL / "preamble.tex"
    if preamble.exists():
        shutil.copy(preamble, ws / "preamble.tex")

    support_files = support.copy_into(rec["id"], ws / "support")

    tpl = params.get("template")
    if tpl and (settings.TEMPLATES_DIR / tpl).exists():
        shutil.copy(settings.TEMPLATES_DIR / tpl, ws / "template.tex")

    start = rec.get("start_ms")
    date = french_date(start) if start else "inconnue"
    mins = round((rec.get("duration_ms") or 0) / 60000)
    dur = f"{mins // 60} h {mins % 60:02d}" if mins >= 60 else f"{mins} min"
    ctx = [
        f"# Contexte : {prof['label'].lower()}",
        "",
        f"- Type d'enregistrement : {prof['label']}",
        f"- Titre : {recording_title(rec)}",
        f"- {prof.get('subject_label') or 'Sujet'} : {rec.get('course') or 'non précisé'}",
        f"- Date : {date}",
        f"- Durée de l'enregistrement : {dur}",
        f"- Langue parlée : {rec.get('language') or 'inconnue'} (transcrit avec {rec.get('model') or '?'})",
        f"- Langue de la note : {params.get('note_language', 'fr')}",
        f"- Format demandé : {'PDF LaTeX (notes.pdf)' if params['format'] == 'pdf' else 'Markdown (notes.md)'}",
        f"- Gabarit LaTeX imposé : {'oui, template.tex' if (ws / 'template.tex').exists() else 'non, utiliser le skill ' + DESIGN_SKILL}",
    ]
    if rec.get("participants"):
        ctx.append(f"- Participants annoncés : {rec['participants']}")
    if rec.get("hotwords"):
        ctx.append(f"- Vocabulaire (orthographe de référence) : {rec['hotwords']}")
    if support_files:
        ctx.append(f"- {prof.get('support_label') or 'Documents'} fournis (dossier support/) : " + ", ".join(support_files))
    if voices.get("diarized"):
        ctx += ["", "## Intervenants (séparation automatique des voix)", ""]
        for v in voices["speakers"]:
            if v["id"] < 0:
                continue
            named = f"{v['label']} (nom donné par l'utilisateur)" if v["name"] else f"{v['label']} (nom inconnu)"
            ctx.append(f"- {named} : {round(v['share'] * 100)} % du temps de parole, {v['turns']} prise(s) de parole")
    if params.get("instructions"):
        ctx += ["", f"## Consignes de {prof.get('audience') or 'l’utilisateur'}", "", params["instructions"].strip()]
    (ws / "CONTEXT.md").write_text("\n".join(ctx) + "\n", "utf-8")

    if (ws / "template.tex").exists():
        template_rule = ("Gabarit imposé : `template.tex`. Pars de ce fichier pour écrire `notes.tex` "
                         "(garde son préambule et ses commandes, remplace le contenu d'exemple).")
    else:
        template_rule = "Pas de gabarit imposé : `notes.tex` fait `" + "\\input{preamble}" + "`."
    addition_box = ("un encadré `ajout` (affiché « Complément »)" if params["format"] == "pdf"
                    else "une citation Markdown commençant par « > **Complément** »")
    is_course = prof["key"] == profiles.DEFAULT_KEY
    skills_line = (f"- Skill de structure : `.claude/skills/{params['skill']}/SKILL.md`."
                   + (f" Mise en page : `.claude/skills/{DESIGN_SKILL}/SKILL.md`, avec `preamble.tex` déjà présent à la racine."
                      if params["format"] == "pdf" else ""))
    latex = system.latex_command()
    compile_cmd = latex[1] if latex else "(aucun moteur LaTeX installé : écris seulement notes.tex)"
    support_rule = ""
    if support_files and not is_course:
        support_rule = (
            f"\n## {prof.get('support_label') or 'Documents fournis'}\n\n"
            "Le dossier `support/` contient des documents liés à l'enregistrement "
            f"({prof.get('support_hint') or 'documents de travail'}). Le texte extrait est dans `support/_text/*.txt` "
            "(repères `## Page N`) ; lis les PDF et images avec Read si besoin.\n\n"
            "- L'échange enregistré reste la source principale : la note dit ce qui s'est dit et décidé.\n"
            "- Les documents font foi pour l'orthographe des noms, les chiffres et les intitulés exacts.\n"
            "- Un ordre du jour ou une grille de questions donne le plan : signale les points prévus mais non abordés.\n"
        )
    elif support_files:
        support_rule = (
            "\n## Support de cours\n\n"
            "Le dossier `support/` contient le support de l'enseignant (diapositives, polycopié, photos du tableau). "
            "Le texte extrait page par page est dans `support/_text/*.txt` (repères `## Page N`) ; "
            "lis les PDF et images avec Read pour voir les schémas.\n\n"
            "- L'oral reste la colonne vertébrale : la note suit ce qui a été dit, dans l'ordre du cours.\n"
            "- Le support fait foi pour l'orthographe, les notations, les énoncés exacts et les formules : "
            "corrige la transcription avec lui.\n"
            "- Relie l'oral au support : quand une partie correspond à une diapositive, ajoute un repère discret "
            "dans la marge, par exemple `\\horo{12:34}` suivi de `\\marginnote{\\scriptsize diapo 7}`.\n"
            "- Schémas du support : redessine-les en TikZ s'ils sont simples. Sinon, insère la page : "
            "`\\includegraphics[page=7,width=0.8\\linewidth]{support/<fichier>.pdf}` avec la légende "
            "« Diapositive 7 du support ». Images : `\\includegraphics[width=...]{support/<image>}`.\n"
            "- Ce que le support contient mais qui n'a pas été abordé à l'oral : une section courte "
            "« Dans le support, non traité en cours » à la fin (titres et idées clés seulement).\n"
            "- Ce que l'enseignant a dit en plus du support (exemples, intuitions, mises en garde) est précieux : garde-le.\n"
        )
    fidelity = ("n'invente aucun contenu de cours. Corrige les erreurs évidentes de transcription (termes techniques, formules dictées). "
                "Tout ajout de ta part (rappel, intuition, schéma explicatif non montré par l'enseignant)"
                if is_course else
                "n'invente aucune décision, aucun chiffre, aucune échéance ni aucun engagement. Corrige les erreurs évidentes "
                "de transcription (noms propres, termes métier). Une action sans responsable ou sans date reste « à préciser ». "
                "Tout ajout de ta part (contexte, recommandation, analyse)")
    voices_rule = ""
    if voices.get("diarized"):
        voices_rule = (
            "\n## Plusieurs voix\n\n"
            "`transcript.md` est découpé en prises de parole : `[mm:ss] **Nom** : texte`. Les voix ont été séparées "
            "automatiquement : la séparation est fiable sur les longues prises de parole, moins sur les répliques "
            "très courtes, les voix proches ou quand deux personnes parlent en même temps.\n\n"
            "- Les noms donnés par l'utilisateur (section « Intervenants » de CONTEXT.md) font foi.\n"
            "- Pour les « Intervenant N » sans nom : déduis le nom des échanges (« merci Paul », présentations, "
            "participants annoncés) seulement si c'est sans ambiguïté, et dis-le une fois (« Intervenant 2, probablement Paul ») ; "
            "sinon garde « Intervenant N ».\n"
            "- Si une réplique est manifestement attribuée à la mauvaise personne (elle se répond à elle-même, "
            "le contenu contredit le rôle), attribue-la selon le sens.\n"
            "- « Voix non identifiée » : passage sans voix reconnue (bruit, voix lointaine) ; utilise-le seulement s'il a du sens.\n"
        )
    pdf = params["format"] == "pdf"
    output = ("`notes.tex` compilé en `notes.pdf`" if pdf
              else "`notes.md` (Markdown propre, prêt à coller dans un e-mail ou un outil de notes ; maths en $...$)")
    figures_line = "Figures dans `figures/` si besoin."
    closing = "- À la fin, réponds en une phrase : ce que contient la note et le nombre de pages."
    if engine == "claude":
        compile_line = (f"- Compilation : `{compile_cmd}`. Si elle échoue, lis l'erreur (`tail -n 40 notes.log`), corrige, "
                        "recompile jusqu'à obtenir un PDF sans erreur.\n" if pdf else "")
    elif engine == "codex":
        compile_line = ("- Compilation : ne compile pas toi-même. Notepin Studio compile `notes.tex` après toi (moteur LuaLaTeX ou "
                        "Tectonic) et te renvoie les erreurs s'il y en a : écris un LaTeX qui compile du premier coup.\n" if pdf else "")
    else:  # api: no tools, the files are pasted in the conversation
        skills_line = ("- Le skill de structure" + (" et le guide de mise en page sont" if pdf else " est")
                       + " recopiés plus bas ; `preamble.tex` sera présent à côté de `notes.tex` à la compilation.")
        figures_line = ("Pas de fichier de figure séparé : dessine les schémas en TikZ/pgfplots directement dans notes.tex."
                        if pdf else "")
        compile_line = ("- Compilation : Notepin Studio compile ta réponse et te renvoie les erreurs s'il y en a : "
                        "écris un LaTeX qui compile du premier coup, sans paquet exotique.\n" if pdf else "")
        closing = ("- Réponds uniquement avec le fichier complet `" + ("notes.tex" if pdf else "notes.md")
                   + "` dans un seul bloc de code (```" + ("latex" if pdf else "markdown") + " … ```), sans texte autour.")
    rules = f"""# Règles du dossier (Notepin Studio)

{prof.get('role') or BUILTIN_ROLE}

- Entrées : `transcript.md` (transcription horodatée, peut contenir des erreurs de reconnaissance vocale), `CONTEXT.md` (métadonnées et consignes de {prof.get('audience') or "l'utilisateur"}, prioritaires).
{skills_line}
- {template_rule if pdf else 'Pas de LaTeX : écris directement notes.md.'}
- Sortie {'PDF' if pdf else 'Markdown'} : {output}. {figures_line}
{compile_line}- Fidélité : {fidelity} va dans {addition_box}, clairement signalé.
- Repère les passages inaudibles ou ambigus et signale-les sobrement (« [passage peu clair à 34:10] ») plutôt que de deviner.
- N'utilise ni Internet ni d'autres fichiers que ceux de ce dossier.
{closing}
{voices_rule}{support_rule}"""
    (ws / RULES_FILE.get(engine, "CLAUDE.md")).write_text(rules, "utf-8")
    return ws


BUILTIN_ROLE = "Tu transformes la transcription d'un enregistrement en note de qualité."


def build_prompt(params: dict, rec: dict | None = None, engine: str = "claude") -> str:
    prof = profiles.of_recording(rec or {})
    target = ("notes.pdf (via notes.tex)" if engine == "claude" else "notes.tex") if params["format"] == "pdf" else "notes.md"
    figures = (" Ajoute des schémas TikZ/pgfplots là où une notion se comprend mieux avec une figure."
               if prof["key"] == profiles.DEFAULT_KEY and params["format"] == "pdf" else "")
    skill = (f"le skill `{params['skill']}`" if engine == "claude"
             else f"le skill `.claude/skills/{params['skill']}/SKILL.md` (et `.claude/skills/{DESIGN_SKILL}/SKILL.md` pour la mise en page)"
             if params["format"] == "pdf" else f"le skill `.claude/skills/{params['skill']}/SKILL.md`")
    return (
        f"Rédige la note de {prof.get('noun') or 'cet enregistrement'} en suivant {skill} "
        f"et les règles de {RULES_FILE.get(engine, 'CLAUDE.md')}. Lis d'abord CONTEXT.md puis transcript.md en entier. "
        f"Produis {target}.{figures} Langue de rédaction : {params.get('note_language', 'fr')}."
    )


# ---------------- run ----------------

STAGES = [
    (re.compile(r"SKILL\.md|Skill"), "Lecture du skill", 0.08),
    (re.compile(r"transcript\.md"), "Lecture de la transcription", 0.18),
    (re.compile(r"CONTEXT\.md"), "Lecture du contexte", 0.12),
]


class NoteRun:
    def __init__(self, job_id: int, on_update: Callable[..., None], on_log: Callable[[str], None],
                 writer: str | None = None):
        self.job_id = job_id
        self.on_update = on_update
        self.on_log = on_log
        self.writer = writers.get(writer or settings.get().get("writer"))
        self.proc: subprocess.Popen | None = None
        self.progress = 0.03
        self.session_id: str | None = None
        self.cost: float | None = None
        self.tokens: int | None = None
        self.cancelled = False
        self.result_text = ""
        self.is_error = False
        self.compiles = 0
        self.edits = 0

    def _bump(self, stage: str, target: float) -> None:
        self.progress = max(self.progress, min(target, 0.97))
        self.on_update(stage=stage, progress=self.progress)

    def _tool(self, name: str, inp: dict) -> None:
        path = str(inp.get("file_path") or inp.get("path") or inp.get("pattern") or "")
        cmd = str(inp.get("command") or "")
        if name in ("Write", "Edit", "MultiEdit"):
            self.edits += 1
            fname = Path(path).name
            if fname.startswith("notes."):
                label = "Rédaction de la note" if name == "Write" and self.edits <= 2 else "Retouche de la note"
                self._bump(label, 0.3 + 0.05 * self.edits)
            elif "figures" in path:
                self._bump("Création des schémas", 0.35 + 0.04 * self.edits)
            else:
                self._bump(f"Écriture de {fname}", 0.3 + 0.03 * self.edits)
            self.on_log(f"✎ {name} {fname}")
            return
        if name == "Bash":
            if re.search(r"latexmk|lualatex|tectonic", cmd):
                self.compiles += 1
                self._bump("Compilation LaTeX" + (f" (passe {self.compiles})" if self.compiles > 1 else ""), 0.78 + 0.04 * self.compiles)
            elif "python3" in cmd:
                self._bump("Génération d'une figure", max(self.progress, 0.5))
            self.on_log(f"$ {cmd[:160]}")
            return
        for rx, label, p in STAGES:
            if rx.search(path) or rx.search(name):
                self._bump(label, p)
                break
        self.on_log(f"· {name} {Path(path).name if path else ''}".rstrip())

    def handle(self, ev: dict) -> None:
        t = ev.get("type")
        if t == "system" and ev.get("subtype") == "init":
            self.session_id = ev.get("session_id")
            self._bump("Claude démarre", 0.05)
            self.on_log(f"Claude Code · modèle {ev.get('model', '?')}")
        elif t == "assistant":
            for block in (ev.get("message") or {}).get("content") or []:
                if block.get("type") == "tool_use":
                    self._tool(block.get("name", ""), block.get("input") or {})
                elif block.get("type") == "text" and block.get("text", "").strip():
                    self.on_log("💬 " + block["text"].strip().replace("\n", " ")[:220])
        elif t == "user":
            for block in (ev.get("message") or {}).get("content") or []:
                if isinstance(block, dict) and block.get("type") == "tool_result" and block.get("is_error"):
                    content = block.get("content")
                    if isinstance(content, list):
                        content = " ".join(c.get("text", "") for c in content if isinstance(c, dict))
                    self.on_log("⚠ " + str(content or "erreur d'outil").strip().replace("\n", " ")[:220])
        elif t == "result":
            self.session_id = ev.get("session_id") or self.session_id
            self.cost = ev.get("total_cost_usd")
            self.is_error = bool(ev.get("is_error")) or ev.get("subtype") not in (None, "success")
            self.result_text = str(ev.get("result") or "")

    def stream(self, cmd: list[str], ws: Path, prompt: str, handler: Callable[[dict], None], env: dict) -> int:
        """Run a CLI agent that prints JSON lines, feeding each event to `handler`."""
        env["PATH"] = ":".join([
            "/Library/TeX/texbin", "/opt/homebrew/bin", "/usr/local/bin",
            str(Path.home() / ".local/bin"), env.get("PATH", ""),
        ])
        self.proc = subprocess.Popen(
            cmd, cwd=ws, env=env, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT, text=True, bufsize=1, start_new_session=True,
        )
        assert self.proc.stdin and self.proc.stdout
        self.proc.stdin.write(prompt)
        self.proc.stdin.close()
        for line in self.proc.stdout:
            line = line.strip()
            if not line:
                continue
            try:
                ev = json.loads(line)
            except json.JSONDecodeError:
                self.on_log(line[:300])
                continue
            if isinstance(ev, dict):
                handler(ev)
        code = self.proc.wait()
        if self.cancelled:
            raise RuntimeError("Annulé")
        return code

    def run(self, ws: Path, prompt: str, resume: str | None = None, fmt: str = "pdf") -> None:
        engine = self.writer["engine"]
        if engine == "claude":
            self._run_claude(ws, prompt, resume)
            return
        if engine == "codex":
            agent = writers.CodexWriter(self)
            agent.turn(ws, prompt, resume)
            self.on_log("Rédigé avec Codex" + (f" · {self.tokens} jetons" if self.tokens else ""))
        else:
            agent = writers.ApiWriter(self)
            agent.turn(ws, prompt, resume, fmt)
        if fmt != "pdf":
            return
        # Claude Code compiles and checks the PDF itself; for the others Notepin Studio does it.
        for attempt in range(writers.MAX_FIXES + 1):
            self.compiles += 1
            self._bump("Compilation LaTeX" + (f" (passe {self.compiles})" if self.compiles > 1 else ""), 0.78 + 0.04 * self.compiles)
            ok, error = writers.compile_pdf(ws)
            if ok:
                self.on_log("✓ PDF compilé")
                return
            first = error.strip().splitlines()[0] if error.strip() else "erreur"
            self.on_log("⚠ Compilation : " + first[:200])
            if attempt == writers.MAX_FIXES:
                raise RuntimeError("Le PDF ne compile pas après plusieurs corrections. Ouvre le dossier Sources (notes.log), "
                                   "ou relance avec un modèle plus capable. Dernière erreur : " + first[:300])
            self._bump("Correction de la compilation", 0.6)
            if engine == "codex":
                agent.turn(ws, writers.fix_prompt(error, "codex"), self.session_id)
            else:
                agent.turn(ws, writers.fix_prompt(error, "api"), "api", fmt)

    def _run_claude(self, ws: Path, prompt: str, resume: str | None) -> None:
        exe = system.claude_path()
        if not exe:
            raise RuntimeError(
                "Claude Code est introuvable. Installe-le (Réglages, Rédaction) puis connecte-toi une fois."
            )
        s = settings.get()
        cmd = [exe, "-p", "--output-format", "stream-json", "--verbose",
               "--permission-mode", "acceptEdits",
               "--model", s.get("claude_model") or "opus"]
        if s.get("claude_effort"):
            cmd += ["--effort", s["claude_effort"]]
        if resume:
            cmd += ["--resume", resume]
        perms = settings.DATA / "claude-permissions.json"
        perms.write_text(json.dumps({"permissions": PERMISSIONS}, indent=2), "utf-8")
        cmd += ["--settings", str(perms)]
        env = {**os.environ}
        if self.writer["key"] == "claude-key":
            key = keychain.get("anthropic")
            if not key:
                raise RuntimeError("Aucune clé API Anthropic enregistrée (Réglages, Rédaction).")
            env["ANTHROPIC_API_KEY"] = key
            self.on_log("Lancement de Claude Code (clé API)…")
        else:
            env.pop("ANTHROPIC_API_KEY", None)   # use the subscription, never a stray key from the environment
            self.on_log("Lancement de Claude Code…")
        code = self.stream(cmd, ws, prompt, self.handle, env)
        if code != 0 and not self.result_text:
            raise RuntimeError(f"Claude Code s'est arrêté (code {code}). Vérifie qu'il est connecté (Réglages, Rédaction).")
        if self.is_error:
            raise RuntimeError(self.result_text or "Claude Code a renvoyé une erreur.")

    def cancel(self) -> None:
        self.cancelled = True
        writers.kill(self.proc)


def publish_output(rec: dict, params: dict, ws: Path, skill_label: str) -> tuple[Path | None, Path | None]:
    """Copy the final file into Notes/ with a readable name. Returns (pdf, source)."""
    start = rec.get("start_ms")
    day = datetime.fromtimestamp(start / 1000).strftime("%Y-%m-%d") if start else datetime.now().strftime("%Y-%m-%d")
    fallback = profiles.of_recording(rec)["label"]
    base = _safe(f"{day} {recording_title(rec) if rec.get('title') or rec.get('course') else fallback} - {skill_label}")
    settings.OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    if params["format"] == "pdf":
        pdf = ws / "notes.pdf"
        if not pdf.exists():
            raise RuntimeError("Claude a terminé mais notes.pdf n'existe pas. Ouvre le dossier de travail pour voir notes.log.")
        dest = settings.OUTPUT_DIR / f"{base}.pdf"
        shutil.copy(pdf, dest)
        return dest, ws / "notes.tex"
    md = ws / "notes.md"
    if not md.exists():
        raise RuntimeError("Claude a terminé mais notes.md n'existe pas.")
    dest = settings.OUTPUT_DIR / f"{base}.md"
    shutil.copy(md, dest)
    return None, dest


def wait_ready(ws: Path, timeout: float = 5.0) -> None:
    end = time.time() + timeout
    while time.time() < end and not (ws / "notes.pdf").exists():
        time.sleep(0.2)
