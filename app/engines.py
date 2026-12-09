"""Transcription model catalogue, language routing and RAM gating.

All models run locally on Apple Silicon through mlx-audio (https://github.com/Blaizzy/mlx-audio).
Weights are downloaded from Hugging Face on first use into ~/.cache/huggingface/hub.
Sizes are approximate (weights only).
"""

from __future__ import annotations

import os
from pathlib import Path

LANGUAGES: dict[str, str] = {
    "fr": "Français",
    "en": "English",
    "es": "Español",
    "de": "Deutsch",
    "it": "Italiano",
    "pt": "Português",
    "nl": "Nederlands",
    "he": "עברית",
    "auto": "Détection auto",
}

EU25 = ["fr", "en", "es", "de", "it", "pt", "nl"]  # subset shown in the UI

MODELS: dict[str, dict] = {
    "voxtral-mini-3b": {
        "label": "Voxtral Mini 3B",
        "vendor": "Mistral",
        "repo": "mlx-community/Voxtral-Mini-3B-2507-bf16",
        "family": "voxtral",
        "piece_s": 150,  # transcribe in short pieces: long audio makes it loop and exhausts memory
        "langs": ["fr", "en", "es", "de", "it", "pt", "nl"],
        "size_gb": 9.4,
        "min_ram_gb": 16,
        "blurb": "Le plus naturel en français, ponctuation soignée.",
    },
    "nemotron-transcribe-4bit": {
        "label": "Nemotron 3.5 Transcribe",
        "vendor": "NVIDIA",
        "repo": "nativ-community/Nemotron-3.5-Transcribe-30B-A4B-EA-4bit",
        "family": "nemotron_transcribe",
        "langs": ["*"],
        "size_gb": 19.3,
        "min_ram_gb": 32,
        "blurb": "Meilleur modèle ouvert du moment (40 langues). Lourd : 32 Go de RAM.",
    },
    "nemotron-transcribe-8bit": {
        "label": "Nemotron 3.5 Transcribe 8-bit",
        "vendor": "NVIDIA",
        "repo": "nativ-community/Nemotron-3.5-Transcribe-30B-A4B-EA-8bit",
        "family": "nemotron_transcribe",
        "langs": ["*"],
        "size_gb": 35.1,
        "min_ram_gb": 64,
        "blurb": "Version 8 bits, un peu plus précise. Réservée aux Mac 64 Go+.",
    },
    "qwen3-asr-1.7b": {
        "label": "Qwen3-ASR 1.7B",
        "vendor": "Alibaba",
        "repo": "mlx-community/Qwen3-ASR-1.7B-8bit",
        "family": "qwen3_asr",
        "langs": ["*"],
        "size_gb": 2.5,
        "min_ram_gb": 8,
        "blurb": "Très précis pour sa taille, multilingue, rapide.",
    },
    "nemotron-asr-0.6b": {
        "label": "Nemotron 3.5 ASR 0.6B",
        "vendor": "NVIDIA",
        "repo": "mlx-community/nemotron-3.5-asr-streaming-0.6b",
        "family": "nemotron_asr",
        "langs": ["*"],
        "size_gb": 2.4,
        "min_ram_gb": 8,
        "blurb": "Petit frère léger de Nemotron, très rapide.",
    },
    "parakeet-v3": {
        "label": "Parakeet TDT 0.6B v3",
        "vendor": "NVIDIA",
        "repo": "mlx-community/parakeet-tdt-0.6b-v3",
        "family": "parakeet",
        "langs": EU25,
        "size_gb": 1.2,
        "min_ram_gb": 8,
        "blurb": "Ultra rapide, langues européennes, langue détectée seule.",
    },
    "whisper-large-v3-turbo": {
        "label": "Whisper large-v3 turbo",
        "vendor": "OpenAI",
        "repo": "mlx-community/whisper-large-v3-turbo-asr-fp16",
        "family": "whisper",
        "langs": ["*"],
        "size_gb": 1.6,
        "min_ram_gb": 8,
        "blurb": "Le classique robuste, détection de langue automatique.",
    },
}

MODELS["apple-speech"] = {
    "label": "Apple (intégré à macOS)",
    "vendor": "Apple",
    "repo": None,
    "family": "apple",
    "langs": ["fr", "en", "es", "de", "it", "pt"],
    "size_gb": 0.0,
    "min_ram_gb": 8,
    "blurb": "Le modèle de dictée de macOS 26 (SpeechAnalyzer) : aucun poids à gérer, tourne sur le Neural Engine, très rapide. Expérimental.",
}

# Speaker diarization ("who speaks when"), used for meetings, calls and interviews.
# Language-agnostic; runs before transcription, then each speaker turn is transcribed on its own.
DIARIZERS: dict[str, dict] = {
    "nemotron-diarization": {
        "label": "Nemotron 3 Diarization",
        "vendor": "NVIDIA",
        "repo": "mlx-community/Nemotron-3-Diarization",
        "family": "diarize",
        "role": "diarizer",
        "langs": ["*"],
        "size_gb": 0.18,
        "min_ram_gb": 8,
        "max_speakers": 8,
        "blurb": "Sépare les voix : qui parle quand, jusqu'à 8 personnes. Toutes langues, ~100× plus vite que le temps réel.",
    },
}


def lookup(key: str) -> dict | None:
    """A transcription model or a diarizer."""
    return MODELS.get(key) or DIARIZERS.get(key)


APPLE_LOCALES = {"fr": "fr-FR", "en": "en-US", "es": "es-ES", "de": "de-DE", "it": "it-IT", "pt": "pt-BR"}

if os.environ.get("NOTEPIN_MOCK") == "1":
    MODELS["mock-fast"] = {
        "label": "Modèle simulé", "vendor": "Test", "repo": "mock/mock", "family": "mock",
        "langs": ["*"], "size_gb": 0.0, "min_ram_gb": 0, "blurb": "Pour tester l'interface.",
    }


def supports(model_key: str, lang: str) -> bool:
    m = MODELS.get(model_key)
    if not m:
        return False
    if lang == "auto":
        return m["family"] in ("whisper", "nemotron_transcribe", "nemotron_asr", "parakeet", "qwen3_asr", "mock")
    return "*" in m["langs"] or lang in m["langs"]


def hf_cache_dir() -> Path:
    if os.environ.get("HF_HUB_CACHE"):
        return Path(os.environ["HF_HUB_CACHE"])
    home = Path(os.environ.get("HF_HOME", Path.home() / ".cache" / "huggingface"))
    return home / "hub"


def repo_dir(repo: str) -> Path:
    return hf_cache_dir() / ("models--" + repo.replace("/", "--"))


def dir_size(p: Path) -> int:
    total = 0
    if not p.exists():
        return 0
    for root, _dirs, files in os.walk(p):
        for f in files:
            fp = Path(root) / f
            try:
                if not fp.is_symlink():
                    total += fp.stat().st_size
            except OSError:
                pass
    return total


def is_downloaded(repo: str) -> bool:
    d = repo_dir(repo)
    snaps = d / "snapshots"
    if not snaps.exists():
        return False
    blobs = d / "blobs"
    if blobs.exists() and any(b.name.endswith(".incomplete") for b in blobs.iterdir()):
        return False
    for snap in snaps.iterdir():
        if any(snap.glob("*.safetensors")) or any(snap.glob("*.npz")):
            return True
    return False


def snapshot_size(repo: str) -> int:
    """Size of the downloaded weights (follows the snapshot symlinks into blobs)."""
    snaps = repo_dir(repo) / "snapshots"
    total, seen = 0, set()
    if not snaps.exists():
        return 0
    for root, _dirs, files in os.walk(snaps):
        for f in files:
            try:
                st = (Path(root) / f).stat()
            except OSError:
                continue
            if st.st_ino not in seen:
                seen.add(st.st_ino)
                total += st.st_size
    return total


def apple_status() -> tuple[bool, str]:
    """(available, reason) for Apple's on-device SpeechAnalyzer engine."""
    import platform
    import shutil
    if platform.system() != "Darwin":
        return False, "Réservé à macOS."
    try:
        major = int((platform.mac_ver()[0] or "0").split(".")[0])
    except ValueError:
        major = 0
    if major < 26:
        return False, "Demande macOS 26 ou plus récent."
    if not (shutil.which("swiftc") or shutil.which("xcrun")):
        return False, "Demande les outils de développement Apple : xcode-select --install"
    return True, ""


def catalogue(total_ram_gb: float, allow_heavy: bool) -> list[dict]:
    out = []
    for key, m in MODELS.items():
        fits = m["min_ram_gb"] <= total_ram_gb + 0.5
        extra: dict = {}
        if m["family"] == "apple":
            ok, why = apple_status()
            downloaded = (Path(__file__).resolve().parent.parent / "bin" / "apple-transcribe").exists()
            usable = ok
            extra = {"builtin": True, "unavailable_reason": why}
        else:
            downloaded = m["family"] == "mock" or is_downloaded(m["repo"])
            usable = fits or allow_heavy
        out.append({
            "key": key,
            **m,
            **extra,
            "downloaded": downloaded,
            "fits": fits,
            "usable": usable,
            "disk_bytes": snapshot_size(m["repo"]) if downloaded and m["family"] not in ("mock", "apple") else 0,
        })
    for key, m in DIARIZERS.items():
        downloaded = is_downloaded(m["repo"])
        out.append({"key": key, **m, "downloaded": downloaded, "fits": True, "usable": True,
                    "disk_bytes": snapshot_size(m["repo"]) if downloaded else 0})
    return out


def suggest(lang: str, routing: dict, total_ram_gb: float, allow_heavy: bool, fallback: str) -> str:
    """Pick the configured model for this language, falling back to one that fits this Mac."""
    order = [routing.get(lang), fallback, "qwen3-asr-1.7b", "whisper-large-v3-turbo"]
    for key in order:
        if not key or key not in MODELS:
            continue
        m = MODELS[key]
        if m["family"] == "apple" and not apple_status()[0]:
            continue
        if supports(key, lang) and (m["min_ram_gb"] <= total_ram_gb + 0.5 or allow_heavy):
            return key
    return "whisper-large-v3-turbo"


def generate_kwargs(family: str, lang: str, hotwords: list[str], prev_tail: str) -> dict:
    """Arguments for model.generate(); the worker drops any the model doesn't accept."""
    code = None if lang == "auto" else lang
    if family == "voxtral":
        return {"language": code or "en", "max_tokens": 8192}
    if family == "nemotron_transcribe":
        return {"max_tokens": 16384, "hotwords": hotwords or None}
    if family == "nemotron_asr":
        return {"language": code or "auto"}
    if family == "qwen3_asr":
        return {"language": code, "max_tokens": 8192, "hotwords": hotwords or None}
    if family == "whisper":
        prompt = " ".join(filter(None, [", ".join(hotwords) if hotwords else "", prev_tail]))
        return {"language": code, "initial_prompt": prompt or None, "verbose": False}
    return {}
