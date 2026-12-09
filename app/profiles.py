"""Recording profiles: what kind of recording this is (lecture, meeting, call, interview...).

A profile adapts the whole flow to the need: whether voices are separated (diarization),
the wording of the interface, which note types (skills) are offered and how Claude is briefed.

Built-in profiles live below. To customise them or add your own, create `profiles.json`
at the root of Notepin Studio: a list of objects with at least "key" and "label".
An entry whose key matches a built-in profile overrides only the fields it gives.
Skills declare the profiles they belong to in their SKILL.md front matter (`profiles: reunion, appel`);
a skill without that line belongs to the "cours" profile. A profile can also list its note types
itself with "skills": ["recap-express", "verbatim-propre"].
"""

from __future__ import annotations

import json
from copy import deepcopy

from . import settings

BUILTIN: list[dict] = [
    {
        "key": "cours",
        "label": "Cours",
        "icon": "cours",
        "order": 10,
        "diarize": False,
        "default_skill": "cours-magistral",
        "base_skill": "cours-magistral",
        "default_format": "pdf",
        "noun": "ce cours",
        "note_label": "Note de cours",
        "subject_label": "Matière",
        "subject_placeholder": "ex. Apprentissage statistique",
        "show_participants": False,
        "support_label": "Support du cours",
        "support_hint": "diapositives, polycopié ou photo du tableau",
        "vocab_label": "Vocabulaire du cours",
        "vocab_placeholder": "ex. softmax, Kullback-Leibler, Bellman",
        "role": "Tu transformes la transcription d'un cours universitaire en notes de cours de qualité.",
        "audience": "l'étudiant",
    },
    {
        "key": "reunion",
        "label": "Réunion",
        "icon": "reunion",
        "order": 20,
        "diarize": True,
        "default_skill": "reunion-compte-rendu",
        "base_skill": None,
        "default_format": "pdf",
        "noun": "cette réunion",
        "note_label": "Compte rendu",
        "subject_label": "Projet / équipe",
        "subject_placeholder": "ex. Comité produit",
        "show_participants": True,
        "participants_placeholder": "ex. Alex, Marie (produit), Karim (tech)",
        "support_label": "Documents de la réunion",
        "support_hint": "ordre du jour, présentation, document de travail",
        "vocab_label": "Vocabulaire",
        "vocab_placeholder": "ex. noms de produits, de clients, acronymes internes",
        "role": "Tu transformes la transcription d'une réunion à plusieurs voix en compte rendu fiable et actionnable.",
        "audience": "l'utilisateur",
    },
    {
        "key": "appel",
        "label": "Appel",
        "icon": "appel",
        "order": 30,
        "diarize": True,
        "default_skill": "appel-compte-rendu",
        "base_skill": None,
        "default_format": "markdown",
        "noun": "cet appel",
        "note_label": "Compte rendu d'appel",
        "subject_label": "Interlocuteur / sujet",
        "subject_placeholder": "ex. Acme, découverte",
        "show_participants": True,
        "participants_placeholder": "ex. Alex, Julie Martin (Acme, directrice achats)",
        "support_label": "Documents liés",
        "support_hint": "proposition, devis, notes de préparation",
        "vocab_label": "Vocabulaire",
        "vocab_placeholder": "ex. noms de produits, de société, références",
        "role": "Tu transformes la transcription d'un appel téléphonique ou visio en compte rendu clair, avec les engagements de chacun.",
        "audience": "l'utilisateur",
    },
    {
        "key": "entretien",
        "label": "Entretien",
        "icon": "entretien",
        "order": 40,
        "diarize": True,
        "default_skill": "entretien-synthese",
        "base_skill": None,
        "default_format": "pdf",
        "noun": "cet entretien",
        "note_label": "Synthèse d'entretien",
        "subject_label": "Objet de l'entretien",
        "subject_placeholder": "ex. Recherche utilisateur",
        "show_participants": True,
        "participants_placeholder": "ex. Alex (intervieweur), Léa (designer, 5 ans d'expérience)",
        "support_label": "Guide d'entretien",
        "support_hint": "grille de questions, CV, hypothèses à vérifier",
        "vocab_label": "Vocabulaire",
        "vocab_placeholder": "ex. noms propres, outils, jargon métier",
        "role": "Tu transformes la transcription d'un entretien (questions et réponses entre plusieurs personnes) en synthèse fidèle, avec les citations utiles.",
        "audience": "l'utilisateur",
    },
]

DEFAULT_KEY = "cours"
USER_FILE = settings.ROOT / "profiles.json"


def _user_entries() -> list[dict]:
    if not USER_FILE.exists():
        return []
    try:
        data = json.loads(USER_FILE.read_text("utf-8"))
    except (OSError, json.JSONDecodeError):
        return []
    if isinstance(data, dict):
        data = data.get("profiles", [])
    return [p for p in data if isinstance(p, dict) and p.get("key")] if isinstance(data, list) else []


def all_profiles() -> list[dict]:
    out = {p["key"]: deepcopy(p) for p in BUILTIN}
    base = BUILTIN[1]  # a custom profile inherits the meeting wording unless it says otherwise
    for p in _user_entries():
        if p["key"] in out:
            out[p["key"]].update(p)                 # override some fields of a built-in type
        elif p.get("label"):                        # a new type needs at least a label
            out[p["key"]] = {**deepcopy(base), "order": 90, "icon": "default", "noun": "cet enregistrement",
                             "note_label": "Note", **p}
    return sorted(out.values(), key=lambda p: (p.get("order", 50), p["label"]))


def get(key: str | None) -> dict:
    profiles = {p["key"]: p for p in all_profiles()}
    return profiles.get(key or "") or profiles.get(DEFAULT_KEY) or BUILTIN[0]


def of_recording(rec: dict) -> dict:
    return get(rec.get("profile") or settings.get().get("default_profile"))


def wants_diarization(rec: dict, override: bool | None = None) -> bool:
    if override is not None:
        return bool(override)
    if rec.get("diarize") is not None:
        return bool(rec["diarize"])
    return bool(of_recording(rec).get("diarize"))


def participant_names(text: str | None) -> list[str]:
    """'Alex, Marie (produit)' -> ['Alex', 'Marie']: names to help the transcription spell them."""
    import re
    names = []
    for part in re.split(r"[,;\n]", text or ""):
        name = re.sub(r"\(.*?\)", "", part).strip(" -–:")
        if 1 < len(name) <= 40:
            names.append(name)
    return names


def note_defaults(rec: dict) -> dict:
    """Default note type and format for this recording: the settings for lectures, the profile otherwise."""
    s = settings.get()
    prof = of_recording(rec)
    if prof["key"] == DEFAULT_KEY:
        return {"skill": s["default_skill"], "format": s["default_format"]}
    return {"skill": prof.get("default_skill") or s["default_skill"],
            "format": prof.get("default_format") or s["default_format"]}
