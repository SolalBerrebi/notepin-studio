"""Course support documents (slides PDF, photos of the board, handouts) attached to a recording.

  data/support/<recording>/<file>          the original files
  data/support/<recording>/_text/<file>.txt extracted text, page by page

They serve twice:
  - transcription: key terms become the model's vocabulary (Whisper, Qwen3-ASR, Nemotron)
  - note: copied into Claude's workspace (support/) to align titles, notations, formulas and figures
"""

from __future__ import annotations

import math
import re
import shutil
import subprocess
from collections import Counter
from pathlib import Path

from . import settings

ALLOWED = {".pdf", ".png", ".jpg", ".jpeg", ".webp", ".gif", ".heic", ".txt", ".md", ".tex", ".pptx", ".docx"}
IMAGE = {".png", ".jpg", ".jpeg", ".webp", ".gif"}


def root() -> Path:
    return settings.DATA / "support"


def dir_for(rid: str) -> Path:
    return root() / rid


def safe_name(name: str) -> str:
    name = Path(name or "support").name
    stem, ext = Path(name).stem, Path(name).suffix.lower()
    stem = re.sub(r"[^\w.\- ]", "_", stem, flags=re.UNICODE).strip(" .") or "support"
    return f"{stem[:80]}{ext}"


def list_files(rid: str) -> list[dict]:
    d = dir_for(rid)
    if not d.exists():
        return []
    out = []
    for f in sorted(d.iterdir()):
        if not f.is_file() or f.name.startswith("."):
            continue
        txt = d / "_text" / (f.name + ".txt")
        pages = None
        if txt.exists():
            pages = len(re.findall(r"^## Page \d+", txt.read_text("utf-8", errors="ignore"), re.M)) or None
        out.append({
            "name": f.name,
            "size": f.stat().st_size,
            "kind": "image" if f.suffix.lower() in IMAGE else f.suffix.lower().lstrip("."),
            "pages": pages,
            "has_text": txt.exists() and txt.stat().st_size > 20,
        })
    return out


def save(rid: str, filename: str, fileobj) -> dict:
    ext = Path(filename or "").suffix.lower()
    if ext not in ALLOWED:
        raise ValueError(f"Format non pris en charge ({ext or 'sans extension'}). "
                         "Accepté : PDF, images, PowerPoint, Word, texte.")
    d = dir_for(rid)
    (d / "_text").mkdir(parents=True, exist_ok=True)
    name = safe_name(filename)
    dest = d / name
    i = 2
    while dest.exists():
        dest = d / f"{Path(name).stem} ({i}){Path(name).suffix}"
        i += 1
    with open(dest, "wb") as f:
        shutil.copyfileobj(fileobj, f)
    if dest.suffix.lower() == ".heic":   # iPhone photos: convert so Claude can read them
        jpg = dest.with_suffix(".jpg")
        if shutil.which("sips"):
            subprocess.run(["sips", "-s", "format", "jpeg", str(dest), "--out", str(jpg)],
                           capture_output=True)
        if jpg.exists():
            dest.unlink()
            dest = jpg
    text = extract_text(dest)
    if text:
        (d / "_text" / (dest.name + ".txt")).write_text(text, "utf-8")
    return next(x for x in list_files(rid) if x["name"] == dest.name)


def remove(rid: str, name: str) -> None:
    d = dir_for(rid)
    f = (d / Path(name).name)
    if f.exists() and f.is_file():
        f.unlink()
    t = d / "_text" / (Path(name).name + ".txt")
    if t.exists():
        t.unlink()


def path_of(rid: str, name: str) -> Path | None:
    f = dir_for(rid) / Path(name).name
    return f if f.exists() and f.is_file() else None


def extract_text(path: Path) -> str | None:
    ext = path.suffix.lower()
    try:
        if ext == ".pdf":
            from pypdf import PdfReader
            reader = PdfReader(str(path))
            parts = []
            for i, page in enumerate(reader.pages, 1):
                parts.append(f"\n## Page {i}\n\n{(page.extract_text() or '').strip()}")
            return "\n".join(parts).strip()
        if ext == ".pptx":
            from pptx import Presentation
            prs = Presentation(str(path))
            parts = []
            for i, slide in enumerate(prs.slides, 1):
                texts = [sh.text_frame.text for sh in slide.shapes if getattr(sh, "has_text_frame", False)]
                notes = ""
                if slide.has_notes_slide and slide.notes_slide.notes_text_frame:
                    notes = slide.notes_slide.notes_text_frame.text
                parts.append(f"\n## Page {i}\n\n" + "\n".join(t for t in texts if t.strip())
                             + (f"\n\n[Notes de l'enseignant] {notes}" if notes.strip() else ""))
            return "\n".join(parts).strip()
        if ext == ".docx":
            from docx import Document
            return "\n".join(p.text for p in Document(str(path)).paragraphs if p.text.strip())
        if ext in (".txt", ".md", ".tex"):
            return path.read_text("utf-8", errors="ignore")
    except Exception as e:  # a broken file must not block the upload
        return f"[texte non extrait : {type(e).__name__}]"
    return None


# ---------------- vocabulary ----------------

STOP = set("""
le la les un une des du de et ou en à au aux pour par sur dans avec sans ce cet cette ces que qui quoi
dont où est sont être avoir a ont on nous vous ils elles il elle se sa son ses leur leurs plus moins très
tout tous toute toutes comme mais donc or ni car si alors ainsi aussi entre vers chez pas ne même cas
soit soient fait faire peut peuvent doit doivent cela ceci chaque pourquoi parce quand comment
page cours chapitre partie section exemple exercice définition théorème proposition lemme remarque
preuve démonstration figure tableau diapositive slide séance attention méthode intuition complément
the of and to in is are for with on as by an be this that it from or at which we can not if then let
""".split())

LATIN = re.compile(r"^[A-Za-zÀ-ÖØ-öø-ÿ][A-Za-zÀ-ÖØ-öø-ÿ0-9\-]*[A-Za-zÀ-ÖØ-öø-ÿ0-9]$")
SENT = re.compile(r"[.!?;:]\s+|\s[—–-]\s|[\n•·▪◦()«»\"“”\[\]{}|]")
ELISION = re.compile(r"\b(?:[lLdDjJmMnNsStTcC]|[qQ]u)[’']")


def vocabulary(rid: str, limit: int = 40) -> list[str]:
    """Key terms of the support: acronyms, proper names, compounds, repeated technical words."""
    d = dir_for(rid) / "_text"
    if not d.exists():
        return []
    text = "\n".join(f.read_text("utf-8", errors="ignore") for f in d.glob("*.txt"))
    text = re.sub(r"^## Page \d+$", " ", text, flags=re.M)
    text = ELISION.sub("", text)
    total: Counter = Counter()        # all occurrences (case-insensitive)
    mid: Counter = Counter()          # occurrences not at a sentence start
    mid_cap: Counter = Counter()      # ... of which capitalised
    forms: dict[str, Counter] = {}
    for sentence in SENT.split(text):
        tokens = [t.strip("-") for t in sentence.split()]
        for idx, tok in enumerate(tokens):
            tok = tok.strip(",'’")
            if len(tok) < 3 or not LATIN.match(tok):
                continue
            low = tok.lower()
            if low in STOP:
                continue
            total[low] += 1
            forms.setdefault(low, Counter())[tok] += 1
            if idx > 0:
                mid[low] += 1
                if tok[0].isupper():
                    mid_cap[low] += 1
    scored: dict[str, float] = {}
    for low, n in total.items():
        form = forms[low].most_common(1)[0][0]
        s = 0.0
        if re.fullmatch(r"[A-Z][A-Z0-9]{1,5}s?", form):
            s = 3                                           # SGD, MSE, ReLU-like acronyms
        elif any(c.isupper() for c in form[1:]) and any(c.islower() for c in form):
            s = 2.5                                         # PyTorch, ReLU, NumPy
        elif mid[low] and mid_cap[low] / mid[low] >= 0.8 and form[0].isupper() and not form.isupper():
            s = 2.5                                         # Bellman, Bernoulli: always capitalised
        elif "-" in form and all(len(x) > 1 for x in form.split("-")):
            s = 2                                           # Kullback-Leibler, log-vraisemblance
        elif len(form) >= 10 and n >= 2 and not low.endswith("ment"):
            s = 1                                           # régularisation, vraisemblance
        if s:
            scored[low] = s * math.log1p(n)
    ranked = sorted(scored, key=lambda k: -scored[k])
    out = [forms[k].most_common(1)[0][0] for k in ranked[:limit]]
    return out


def copy_into(rid: str, dest: Path) -> list[str]:
    """Copy the support files (and extracted text) into a note workspace. Returns file names."""
    files = list_files(rid)
    if not files:
        return []
    (dest / "_text").mkdir(parents=True, exist_ok=True)
    src = dir_for(rid)
    for f in files:
        shutil.copy(src / f["name"], dest / f["name"])
        t = src / "_text" / (f["name"] + ".txt")
        if t.exists():
            shutil.copy(t, dest / "_text" / t.name)
    return [f["name"] for f in files]
