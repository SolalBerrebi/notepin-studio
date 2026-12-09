<p align="center">
  <img src="web/logo.svg" width="96" height="96" alt="Logo de Notepin Studio">
</p>

<h1 align="center">Notepin Studio</h1>

Ton Plaud enregistre, ton Mac transcrit, l'IA de ton choix rédige (Claude, ChatGPT, une clé API ou un modèle local) : notes de cours en PDF, comptes rendus de réunion, d'appel ou d'entretien, avec qui a dit quoi.

L'audio est récupéré brut depuis ton compte Plaud et transcrit **sur ton Mac** : aucune minute de transcription Plaud n'est utilisée, et l'audio ne quitte pas ta machine.

![Notepin Studio : une réunion transcrite, voix séparées et nommées](docs/capture.png)

*Records from any Plaud device, transcribes locally on Apple Silicon (MLX), separates speakers, and has Claude Code, ChatGPT (Codex) or any OpenAI-compatible model write lecture notes or meeting minutes. French interface.*

```
Plaud ──sync──▶ app Plaud ──▶ Notepin Studio ──MLX──▶ transcription + voix ──IA──▶ note PDF ou Markdown
                              (télécharge l'audio)    (sur ton Mac)               (Claude, ChatGPT, API, local)
```

## Ce qu'il te faut

- Un **Mac à puce Apple** (M1, M2, M3, M4…) avec macOS 14 ou plus récent. 16 Go de mémoire conseillés, 8 Go suffisent avec les petits modèles.
- Un enregistreur **Plaud** (NotePin, Note, Note Pro…) et ton compte Plaud.
- Pour rédiger les notes, **au choix** : un abonnement **Claude** (Pro ou Max, conseillé), un abonnement **ChatGPT** (Plus, Pro…), une **clé API** (Anthropic, OpenAI, Mistral, Gemini, OpenRouter…) ou un **modèle local** gratuit (Ollama, LM Studio). Voir [Qui rédige les notes](#qui-rédige-les-notes).
- Environ 15 Go d'espace libre (outils + un modèle de transcription).

## Installation (une seule commande)

1. Ouvre l'app **Terminal** (Cmd + Espace, tape « Terminal », Entrée).
2. Copie-colle cette ligne, puis Entrée :

   ```bash
   curl -fsSL https://raw.githubusercontent.com/SolalBerrebi/notepin-studio/main/install.sh | bash
   ```

3. Réponds aux questions (Entrée = oui). L'installateur :
   - installe Homebrew si besoin (il demande le mot de passe de ta session Mac ; rien ne s'affiche quand tu tapes, c'est normal) ;
   - télécharge Notepin Studio dans ton dossier `Applications` personnel ;
   - installe ffmpeg, Node, LaTeX (Tectonic) et Python ;
   - te demande qui rédigera tes notes (Claude, ChatGPT, ou autre à régler plus tard) et t'y connecte ;
   - te fait connecter **Plaud** (une page s'ouvre dans le navigateur) ;
   - propose de faire tourner Notepin Studio en arrière-plan : réponds oui.
4. L'interface s'ouvre dans ton navigateur. Compte 10 à 30 minutes la première fois, surtout pour les téléchargements.

Ensuite, ouvre **Notepin Studio** depuis le Launchpad ou Spotlight (Cmd + Espace, « Notepin »), ou va sur http://127.0.0.1:8765. Tu peux le garder dans le Dock.

> Dans l'app Plaud, coupe l'**Auto-Transcribe** (Réglages), sinon Plaud consomme tes minutes à chaque synchronisation.

Le premier usage d'un modèle de transcription le télécharge (1 à 10 Go selon le modèle) : tu peux le précharger dans Réglages, Modèles installés.

### Installer avec Claude (ou une autre IA)

Colle le lien de cette page dans une conversation avec Claude, ChatGPT ou une autre IA, et demande : **« Installe Notepin Studio sur mon Mac et guide-moi. »** Elle suit les instructions ci-dessous.

<details open>
<summary><strong>Instructions pour l'assistant IA</strong></summary>

Tu aides une personne, souvent non technicienne, à installer Notepin Studio sur son Mac. Réponds dans sa langue, étape par étape, sans jargon.

**1. Vérifie les prérequis avec elle** (pose les questions, ne suppose pas) :
- Mac à puce Apple (menu Pomme, « À propos de ce Mac » : puce M1, M2, M3, M4…) et macOS 14 ou plus récent. Sinon, la transcription ne fonctionnera pas : dis-le et arrête-toi.
- Un compte Plaud avec des enregistrements synchronisés dans l'app Plaud.
- Qui rédigera les notes : abonnement Claude (Pro ou Max), abonnement ChatGPT (Plus, Pro…), une clé API, ou un modèle local. Un seul suffit ; ça se choisit après l'installation.
- Environ 15 Go d'espace libre.

**2. Lance l'installation.** Une seule commande, toujours la même :

```bash
curl -fsSL https://raw.githubusercontent.com/SolalBerrebi/notepin-studio/main/install.sh | bash
```

- **Si tu peux exécuter des commandes sur son Mac** (Claude Code, agent avec terminal) : exécute-la toi-même. Sans Terminal interactif, l'installateur ne pose aucune question : il installe tout ce qui ne demande pas la personne (outils, Python, modèle de séparation des voix au premier usage), démarre Notepin Studio en arrière-plan et ouvre l'interface. Compte 5 à 20 minutes ; laisse-la tourner (délai d'attente long). S'il s'arrête avec le code 2, Homebrew manque : son installation demande le mot de passe de la session, donc demande à la personne de coller elle-même la commande ci-dessus dans l'app Terminal, puis reprends.
- **Sinon** (conversation seule) : explique-lui comment ouvrir l'app Terminal (Cmd + Espace, taper « Terminal », Entrée), coller la commande, puis appuyer sur Entrée. Préviens-la que : Entrée = oui à chaque question ; le mot de passe du Mac ne s'affiche pas quand on le tape (c'est normal) ; une page de connexion Plaud puis une connexion à l'IA choisie s'ouvrent dans le navigateur ; avec Claude Code, il faut taper `/exit` une fois connecté pour revenir à l'installation.

**3. Termine dans l'interface** (http://127.0.0.1:8765, elle s'ouvre toute seule ; ensuite, l'app « Notepin Studio » est dans le Launchpad). L'écran d'accueil liste ce qu'il reste à faire, avec un bouton pour chaque étape : connecter Plaud, choisir qui rédige les notes (Réglages, Rédaction des notes), ajouter un premier enregistrement. Rappelle-lui de couper l'**Auto-Transcribe** dans les réglages de l'app Plaud du téléphone.

**À ne pas faire :**
- Ne lance rien avec `sudo`, n'installe pas dans le Bureau, Documents ou Téléchargements (le service d'arrière-plan n'y a pas accès) : l'installateur choisit `~/Applications/Notepin Studio`.
- Ne demande jamais de clé API, mot de passe ou code dans la conversation : la personne les saisit elle-même dans l'interface (les clés vont dans le Trousseau macOS).
- Ne modifie pas les fichiers de l'application : les mises à jour se font depuis l'interface (pastille « Mise à jour disponible »).

**En cas de problème :** le journal est `~/Library/Logs/NotepinStudio.log` (lis les 40 dernières lignes) ; la section [Dépannage](#dépannage) couvre les cas courants. Relancer la commande d'installation est sans risque : elle met à jour et reprend là où ça s'est arrêté, sans toucher aux notes ni aux réglages.

</details>

### Mettre à jour

Quand une nouvelle version sort, une pastille **Mise à jour disponible** apparaît en haut : clique, puis **Mettre à jour**. Tes notes, réglages et modèles sont conservés. Tu peux aussi relancer la commande d'installation.

### Désinstaller

1. Double-clique `scripts/Arreter le service.command` dans le dossier `~/Applications/Notepin Studio`.
2. Mets à la corbeille le dossier `~/Applications/Notepin Studio` (tes notes sont dans son sous-dossier `Notes/` : garde-les si tu veux) et l'app `~/Applications/Notepin Studio.app`.
3. Facultatif : les modèles téléchargés sont dans `~/.cache/huggingface`.

### Installation manuelle (développeurs)

```bash
git clone https://github.com/SolalBerrebi/notepin-studio.git ~/Applications/"Notepin Studio"
open ~/Applications/"Notepin Studio"/"Notepin Studio.command"
```

Le lanceur fait les mêmes vérifications. Le service d'arrière-plan (LaunchAgent macOS) démarre avec ta session et redémarre s'il plante. macOS interdit à un service de lire le Bureau, les Documents et les Téléchargements : si le dossier s'y trouve, le lanceur le déplace dans `~/Applications`.

- Journal du service : `~/Library/Logs/NotepinStudio.log`
- Redémarrer : Réglages, « Redémarrer Notepin Studio »
- Arrêter et retirer du démarrage : `scripts/Arreter le service.command`

## Utilisation

1. Enregistre avec ton Plaud, puis synchronise dans l'app Plaud (téléphone).
2. Dans Notepin Studio, l'enregistrement apparaît tout seul (vérification toutes les 5 min, ou clic sur la pastille Plaud).
3. **Étape 1, Transcription** : choisis la langue. Le modèle conseillé est présélectionné (Voxtral pour le français, Nemotron pour l'anglais si ton Mac a assez de mémoire). Ajoute le vocabulaire du cours si besoin.
4. **Étape 2, Note** : choisis le type de note (cours magistral, maths, TD… ou compte rendu, récap express… selon le type d'enregistrement), le format et d'éventuelles consignes.
5. Le PDF s'affiche à droite et est copié dans le dossier **`Notes/`**. Tu peux demander une retouche (« ajoute un exemple sur… ») : l'IA reprend la même session.

La frise en haut montre l'enregistrement découpé aux silences : chaque segment se remplit quand il est transcrit. Clique un segment pour réécouter ce passage.

Tu peux aussi glisser n'importe quel fichier audio dans la colonne de gauche.

### Qui rédige les notes

Réglages, **Rédaction des notes**. Tu peux aussi changer pour une seule note à l'étape 2 (« Rédigé par »), par exemple pour comparer.

| Option | Ce qu'il faut | Comment ça marche |
|---|---|---|
| **Claude**, abonnement (conseillé) | Claude Pro ou Max | Claude Code rédige, compile le PDF, le relit et le corrige lui-même. Le plus soigné. |
| **Claude**, clé API | une clé [Anthropic](https://console.anthropic.com/settings/keys) | Pareil, facturé à l'usage. |
| **ChatGPT**, abonnement | ChatGPT Plus, Pro, Business… | Via [Codex](https://github.com/openai/codex), l'agent d'OpenAI (bouton « Installer Codex et se connecter »). Notepin Studio compile le PDF et lui renvoie les erreurs. |
| **Autre modèle** | une clé OpenAI, Mistral, Gemini, OpenRouter… ou rien pour un modèle local | Rédaction en une passe par une API compatible OpenAI. « Lister les modèles » montre ceux de ton compte. En local : [Ollama](https://ollama.com) ou [LM Studio](https://lmstudio.ai), gratuit, mais il faut un modèle assez gros (et un Mac avec beaucoup de mémoire) pour de bonnes notes. |

Chaque note retient qui l'a rédigée : les retouches repassent par le même service.

### Réunions, appels et entretiens (plusieurs voix)

Sous le titre, **Type** choisit le type d'enregistrement : **Cours**, **Réunion**, **Appel** ou **Entretien**. Le type adapte tout le reste :

| | Cours | Réunion | Appel | Entretien |
|---|---|---|---|---|
| Séparation des voix | non (activable) | oui | oui | oui |
| Notes proposées | cours magistral, maths, TD… | compte rendu, récap express, verbatim | compte rendu d'appel (+ e-mail de suivi), récap, verbatim | synthèse d'entretien, récap, verbatim |
| Format par défaut | PDF | PDF | Markdown | PDF |

- **Participants** (facultatif) : « Alex, Marie (produit), Karim (tech) ». Leurs noms sont ajoutés au vocabulaire de la transcription et donnés à l'IA qui rédige.
- **Séparer les voix** (étape 1) : le modèle local **Nemotron 3 Diarization** (NVIDIA, 180 Mo, téléchargé au premier usage) repère qui parle quand, jusqu'à 8 personnes, toutes langues, environ 100 fois plus vite que le temps réel. Chaque prise de parole est ensuite transcrite séparément, avec n'importe quel modèle de transcription.
- **Intervenants** (onglet Transcription) : écoute un extrait de chaque voix et donne-lui un nom ; la transcription et les notes suivantes l'utilisent. Donner le même nom à deux voix les fusionne (utile si une personne a été coupée en deux).
- La frise montre qui parle quand, en couleur : clique une prise de parole pour la réécouter.
- Pour un appel, enregistre avec le NotePin en mode appel (contre le téléphone) ou importe le fichier audio de l'appel.

Le type des nouveaux enregistrements se règle dans Réglages, Types d'enregistrement.

### Support de cours (facultatif)

Sous la frise, **Support du cours** accepte les diapositives (PDF, PowerPoint), le polycopié (PDF, Word, texte) ou une photo du tableau (y compris HEIC de l'iPhone).

- **Transcription** : les termes clés du support (acronymes, noms propres, termes composés) sont proposés comme vocabulaire. Whisper, Qwen3-ASR et Nemotron s'en servent ; Voxtral et le modèle Apple non.
- **Note** : le support est copié dans le dossier de travail de l'IA. Il s'en sert pour les titres, les notations et les formules exactes, place des renvois « diapo N » dans la marge, redessine les schémas en TikZ ou insère la page de la diapositive. Ce qui est dans le support mais pas dit en cours va dans une courte section à part.

## Accès depuis le téléphone

Notepin Studio passe par **Tailscale**, un réseau privé entre tes appareils : l'appli n'est jamais publique sur Internet.

1. Sur le Mac : `brew install --cask tailscale-app` (le lanceur le propose), ouvre Tailscale et connecte-toi.
2. Sur l'iPhone : installe Tailscale depuis l'App Store, même compte.
3. Dans Notepin Studio, bouton téléphone en haut à droite, puis « Activer l'accès depuis le téléphone ». La première fois, Tailscale demande d'autoriser HTTPS sur ton réseau.
4. Scanne le QR code avec l'iPhone. Partager, puis « Sur l'écran d'accueil », pour l'avoir comme une app.

Le Mac doit rester allumé avec Notepin Studio lancé : le lanceur empêche la mise en veille tant que l'appli tourne, mais un MacBook fermé sur batterie s'endort quand même.

## Modèles de transcription (locaux, MLX)

| Modèle | Langues | Taille | RAM conseillée | Pour quoi |
|---|---|---|---|---|
| Voxtral Mini 3B (Mistral) | fr, en, es, de, it, pt, nl | ~9 Go | 16 Go | français, très naturel |
| Nemotron 3.5 Transcribe 4-bit (NVIDIA) | 40 langues | ~19 Go | 32 Go | le plus précis, anglais |
| Nemotron 3.5 Transcribe 8-bit | 40 langues | ~35 Go | 64 Go | idem, plus fin |
| Qwen3-ASR 1.7B | multilingue | ~2,5 Go | 8 Go | précis et léger |
| Nemotron 3.5 ASR 0.6B | 40 langues | ~2,4 Go | 8 Go | très rapide |
| Parakeet TDT 0.6B v3 | 25 langues européennes | ~1,2 Go | 8 Go | ultra rapide |
| Whisper large-v3 turbo | ~100 langues | ~1,6 Go | 8 Go | robuste, détection auto |
| Apple (intégré à macOS 26) | fr, en, es, de, it, pt | géré par macOS | 8 Go | très rapide, Neural Engine, expérimental |

Les poids sont téléchargés depuis Hugging Face au premier usage (dans `~/.cache/huggingface`). Tu peux les précharger dans Réglages, Modèles installés. Les modèles trop lourds pour ton Mac sont grisés. Le moteur est [mlx-audio](https://github.com/Blaizzy/mlx-audio).

Le routage langue → modèle se règle dans Réglages, Transcription. Sur un M1 16 Go : Voxtral pour le français, Qwen3-ASR pour l'anglais, Whisper en détection automatique.

Le modèle Apple (SpeechAnalyzer) est celui qu'utilisent Notes et Dictaphone. Notepin Studio compile un petit programme Swift au premier usage (`native/AppleTranscribe.swift`, outils Xcode requis) ; il n'y a aucun poids à télécharger.

## Personnaliser les notes

- **Types de note** : chaque dossier de `skills/` est un skill Claude Code (`SKILL.md`). Modifie-les ou ajoute les tiens (copie un dossier, change `name`, `description` et le titre `#`). La ligne `profiles: reunion, appel` de l'en-tête dit pour quels types d'enregistrement il apparaît (sans cette ligne : Cours).
- **Types d'enregistrement** : crée `profiles.json` à la racine pour modifier un type existant ou en ajouter un. Seuls les champs donnés changent :

  ```json
  [
    {"key": "appel", "default_format": "pdf"},
    {"key": "podcast", "label": "Podcast", "diarize": true, "note_label": "Show notes",
     "noun": "cet épisode", "skills": ["verbatim-propre", "recap-express"], "default_skill": "verbatim-propre"}
  ]
  ```

  Champs utiles : `label`, `diarize` (séparer les voix par défaut), `skills` et `default_skill` (notes proposées), `default_format` (`pdf` ou `markdown`), `note_label`, `subject_label`, `show_participants`, `support_label`, `vocab_placeholder`, `role` (la phrase qui présente la tâche à Claude). La liste complète est dans `app/profiles.py`. Recharge la page après modification.
- **Style LaTeX** : `skills/latex-notes-design/preamble.tex` (couleurs, polices, encadrés, styles TikZ). `example.tex` montre le rendu.
- **Gabarits** : dépose tes `.tex` dans `templates/` (voir `templates/README.md`).
- **IA qui rédige, modèle, effort** : Réglages, Rédaction des notes. **Moteur LaTeX** : Réglages, Notes.

Chaque note a son dossier de travail (bouton **Sources**) avec `notes.tex`, les figures, le log de compilation et la transcription : tu peux y retoucher le LaTeX à la main.

## Où sont les fichiers

| Quoi | Où |
|---|---|
| PDF finaux | `Notes/` |
| Audio téléchargé | `data/audio/` |
| Transcriptions | `data/work/<id>/transcript.md` (et `transcript.json` avec les prises de parole si les voix sont séparées) |
| Dossiers de travail des notes | `data/notes/<id>/` |
| Réglages | `data/settings.json` |
| Journal du serveur MCP Plaud | `data/plaud-mcp.log` |

## Confidentialité

L'audio et la transcription restent sur ton Mac, séparation des voix comprise. Seul le texte de la transcription (et des documents ajoutés) est envoyé au service qui rédige la note : Anthropic pour Claude, OpenAI pour ChatGPT, le fournisseur de l'API choisie, ou personne avec un modèle local. Les clés API sont gardées dans le Trousseau macOS. Préviens les personnes enregistrées et demande leur accord (enseignants, participants à une réunion, interlocuteur d'un appel) : c'est souvent une obligation légale.

## Dépannage

- **« Plaud n'est pas connecté »** : bouton Connecter Plaud dans l'interface, ou `npx -y @plaud-ai/mcp@^0.3.17 login` dans un Terminal.
- **Un enregistrement n'apparaît pas** : il doit être synchronisé dans l'app Plaud (NotePin → téléphone → cloud Plaud). Clique la pastille Plaud pour forcer la vérification.
- **La note échoue tout de suite** : ouvre Réglages, Rédaction des notes : l'option choisie doit afficher « Prêt ». Sinon, suis le bouton de connexion ou ajoute la clé.
- **Le PDF ne compile pas avec un autre modèle que Claude** : Notepin Studio renvoie les erreurs au modèle jusqu'à trois fois. Si ça échoue encore, choisis un modèle plus capable ou le format Markdown.
- **Le PDF ne compile pas** : ouvre le dossier Sources et lis `notes.log`. Avec Tectonic, la première compilation télécharge les paquets LaTeX (connexion nécessaire).
- **Mac qui rame** : choisis un modèle plus léger, ou réduis la taille des segments.
- **Changer de port** : `NOTEPIN_PORT=9000 ./"Notepin Studio.command"`.
- **Mode démo** (sans Plaud ni modèle) : `NOTEPIN_MOCK=1 .venv/bin/python -m app.main`.

## Contribuer

Les contributions sont bienvenues : nouveaux types de note (`skills/`), types d'enregistrement, modèles, corrections. Ouvre une *issue* pour signaler un problème (joins les dernières lignes de `~/Library/Logs/NotepinStudio.log`, sans données personnelles).

Pour tester l'interface sans Plaud ni modèle : `NOTEPIN_MOCK=1 NOTEPIN_PORT=8799 NOTEPIN_DATA=/tmp/notepin-demo .venv/bin/python -m app.main`.

## Licence et mentions

Code sous licence MIT (voir `LICENSE`). Projet indépendant, non affilié à Plaud, Anthropic, NVIDIA, Mistral, Alibaba, OpenAI ou Apple ; les noms de produits appartiennent à leurs propriétaires. Les modèles de transcription téléchargés ont leurs propres licences (voir leurs pages Hugging Face).
