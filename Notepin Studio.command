#!/bin/bash
# Notepin Studio : double-clique ce fichier dans le Finder.
# Premier lancement : installe ce qui manque (avec ton accord), puis propose de tourner en arrière-plan.
# Ensuite : ouvre simplement l'interface.
# Sans Terminal interactif (lancé par un assistant IA ou un script) : installe tout ce qui ne demande
# pas la personne, puis laisse les connexions (Plaud, IA) à l'écran d'accueil de l'interface.

cd "$(dirname "$0")" || exit 1
cd "$(pwd -P)" || exit 1          # chemin réel (si on passe par le raccourci)
HERE="$(pwd -P)"
export PATH="/opt/homebrew/bin:/usr/local/bin:/Library/TeX/texbin:$HOME/.local/bin:$PATH"
PORT="${NOTEPIN_PORT:-8765}"
PLAUD_PKG="@plaud-ai/mcp@^0.3.17"
URL="http://127.0.0.1:$PORT"
LABEL="${NOTEPIN_LABEL:-studio.notepin.server}"
PLIST="$HOME/Library/LaunchAgents/$LABEL.plist"
LOG="$HOME/Library/Logs/NotepinStudio.log"
[[ "$LABEL" != "studio.notepin.server" ]] && LOG="$HOME/Library/Logs/$LABEL.log"
if [[ -n "${NOTEPIN_NONINTERACTIVE:-}" ]] || ! { true </dev/tty; } 2>/dev/null; then INTERACTIVE=0; else INTERACTIVE=1; fi
TARGET="$HOME/Applications/Notepin Studio"

bold() { printf "\n\033[1m%s\033[0m\n" "$*"; }
# ask "question" [réponse sans Terminal : 0 = oui, 1 = non (défaut)]
ask() {
  if (( ! INTERACTIVE )); then return "${2:-1}"; fi
  local a; read -r -p "$1 [O/n] " a </dev/tty; [[ -z "$a" || "$a" =~ ^[oOyY] ]]
}
pause_exit() { (( INTERACTIVE )) && read -r -p "Appuie sur Entrée pour fermer." </dev/tty; exit "${1:-1}"; }
up() { curl -s -o /dev/null "$URL/api/settings"; }
wait_up() { for _ in $(seq 1 "${1:-60}"); do up && return 0; sleep 0.5; done; return 1; }

# Icône « Notepin Studio » dans ~/Applications (Launchpad, Spotlight, Dock) : ouvre l'interface,
# ou ce lanceur si le serveur ne tourne pas.
make_app() {
  local app="$HOME/Applications/Notepin Studio.app"
  [[ -d "$app" ]] && return 0
  mkdir -p "$HOME/Applications"
  osacompile -o "$app" \
    -e "try" \
    -e "do shell script \"curl -s -m 2 -o /dev/null $URL/api/settings\"" \
    -e "open location \"$URL\"" \
    -e "on error" \
    -e "do shell script \"open -a Terminal \" & quoted form of \"$HERE/Notepin Studio.command\"" \
    -e "end try" >/dev/null 2>&1 || return 0
  if [[ -f web/icon-512.png ]]; then
    sips -s format icns web/icon-512.png --out "$app/Contents/Resources/applet.icns" >/dev/null 2>&1
    rm -f "$app/Contents/Resources/Assets.car"      # sinon macOS garde l'icône AppleScript par défaut
    /usr/libexec/PlistBuddy -c "Delete :CFBundleIconName" "$app/Contents/Info.plist" >/dev/null 2>&1
    codesign --force --sign - "$app" >/dev/null 2>&1   # signature locale, requise sur puce Apple
    touch "$app"
  fi
}
make_app

# Déjà lancé : on ouvre simplement l'interface.
if up; then open "$URL"; exit 0; fi

# Service installé mais arrêté : on le relance.
if [[ -f "$PLIST" ]]; then
  bold "Redémarrage du service Notepin Studio…"
  launchctl kickstart -k "gui/$(id -u)/$LABEL" 2>/dev/null || launchctl bootstrap "gui/$(id -u)" "$PLIST"
  if wait_up 80; then open "$URL"; exit 0; fi
  bold "Le service ne répond pas. Dernières lignes du journal ($LOG) :"
  tail -n 25 "$LOG" 2>/dev/null
  echo
  echo "Si tu vois « Operation not permitted », le dossier est dans un emplacement protégé par macOS."
  echo "Pour désinstaller le service : double-clique scripts/Arreter le service.command"
  pause_exit 1
fi

if [[ "$(uname -m)" != "arm64" ]]; then
  bold "Attention : les modèles de transcription (MLX) demandent un Mac à puce Apple."
fi

# 1. Homebrew et outils système
if ! command -v brew >/dev/null 2>&1 && (( ! INTERACTIVE )); then
  bold "Homebrew manque, et son installation demande le mot de passe de la session Mac."
  echo "La personne doit lancer elle-même, dans l'app Terminal, puis relancer l'installation :"
  echo '  /bin/bash -c "$(curl -fsSL https://raw.githubusercontent.com/Homebrew/install/HEAD/install.sh)"'
  exit 2
fi
if ! command -v brew >/dev/null 2>&1; then
  bold "Homebrew est nécessaire pour installer ffmpeg, Node et LaTeX."
  echo "Il va demander le mot de passe de ta session Mac (rien ne s'affiche quand tu tapes, c'est normal)."
  if ask "Installer Homebrew maintenant ?"; then
    /bin/bash -c "$(curl -fsSL https://raw.githubusercontent.com/Homebrew/install/HEAD/install.sh)" || pause_exit 1
    export PATH="/opt/homebrew/bin:/usr/local/bin:$PATH"
  else
    pause_exit 1
  fi
fi

missing=()
command -v ffmpeg >/dev/null 2>&1 || missing+=(ffmpeg)
command -v npx >/dev/null 2>&1 || missing+=(node)
command -v uv >/dev/null 2>&1 || missing+=(uv)
if ! command -v latexmk >/dev/null 2>&1 && ! command -v tectonic >/dev/null 2>&1; then
  missing+=(tectonic)
fi
if (( ${#missing[@]} )); then
  bold "Outils manquants : ${missing[*]}"
  echo "(tectonic est un LaTeX léger qui télécharge les paquets à la demande ; MacTeX convient aussi.)"
  if ask "Les installer avec Homebrew ?" 0; then
    brew install "${missing[@]}" || pause_exit 1
  else
    echo "Certaines fonctions ne marcheront pas sans ces outils."
  fi
fi

# 2. Environnement Python
setup_venv() {
  if [[ ! -x .venv/bin/python ]]; then
    bold "Création de l'environnement Python…"
    uv venv --python 3.12 .venv || pause_exit 1
  fi
  if [[ ! -f .venv/.installed || requirements.txt -nt .venv/.installed ]]; then
    bold "Installation des dépendances (MLX, serveur, client Plaud, lecture PDF)…"
    uv pip install --python .venv/bin/python -r requirements.txt || pause_exit 1
    touch .venv/.installed
  fi
}
setup_venv

# 3. Qui rédige les notes : Claude, ChatGPT, ou une clé API (réglable ensuite dans Réglages, Rédaction)
mkdir -p data
set_writer() { .venv/bin/python -c "from app import settings; settings.update({'writer': '$1'})" >/dev/null 2>&1; }

setup_claude() {
  if ! command -v claude >/dev/null 2>&1; then
    bold "Installation de Claude Code (l'outil qui fait rédiger Claude)…"
    curl -fsSL https://claude.ai/install.sh | bash
    export PATH="$HOME/.local/bin:$PATH"
  fi
  command -v claude >/dev/null 2>&1 || { echo "Claude Code n'a pas pu être installé : réessaie depuis Réglages, Rédaction."; return; }
  if security find-generic-password -s "Claude Code-credentials" >/dev/null 2>&1 || [[ -f "$HOME/.claude/.credentials.json" ]]; then
    return                     # déjà connecté
  fi
  bold "Connexion de Claude Code à ton compte Claude (une seule fois)"
  echo "Claude Code va s'ouvrir dans cette fenêtre :"
  echo "  1. choisis la connexion avec ton compte Claude et valide dans le navigateur ;"
  echo "  2. une fois connecté, tape /exit puis Entrée pour revenir ici."
  if ask "Lancer la connexion maintenant ?"; then claude </dev/tty; fi
}

setup_codex() {
  if ! command -v codex >/dev/null 2>&1; then
    bold "Installation de Codex (l'outil d'OpenAI qui fait rédiger ChatGPT)…"
    brew install codex || { echo "Codex n'a pas pu être installé : réessaie depuis Réglages, Rédaction."; return; }
  fi
  if codex login status >/dev/null 2>&1; then return; fi
  bold "Connexion de Codex à ton compte ChatGPT (une seule fois)"
  echo "Une page s'ouvre dans le navigateur : choisis « Sign in with ChatGPT » et valide."
  codex login </dev/tty
}

if [[ ! -f data/.writer-ok && ! -f data/.claude-ok ]] && (( ! INTERACTIVE )); then
  echo "Choix de l'IA qui rédige les notes : à faire dans l'interface (écran d'accueil ou Réglages, Rédaction)."
elif [[ ! -f data/.writer-ok && ! -f data/.claude-ok ]]; then
  bold "Qui rédigera tes notes ?"
  echo "  1. Claude, avec ton abonnement Claude (Pro ou Max)       [conseillé]"
  echo "  2. ChatGPT, avec ton abonnement ChatGPT (Plus, Pro…)"
  echo "  3. Autre : clé API (OpenAI, Anthropic, Mistral, Gemini…) ou modèle local gratuit"
  echo "     Ça se règle ensuite dans l'interface : Réglages, Rédaction des notes."
  read -r -p "Ton choix [1] : " choice </dev/tty
  case "$choice" in
    2) setup_codex; set_writer codex ;;
    3) echo "D'accord : ouvre Réglages, Rédaction des notes, une fois l'interface ouverte." ;;
    *) setup_claude; set_writer claude ;;
  esac
  touch data/.writer-ok
fi

# 4. Connexion Plaud (une seule fois)
if [[ ! -f data/.plaud-login ]] && (( ! INTERACTIVE )); then
  echo "Connexion à Plaud : à faire dans l'interface (bouton « Connecter Plaud » de l'écran d'accueil)."
elif [[ ! -f data/.plaud-login ]]; then
  bold "Connexion à Plaud"
  echo "Une page s'ouvre dans le navigateur : connecte-toi à Plaud et autorise l'accès."
  echo "Notepin Studio lit seulement tes enregistrements et télécharge l'audio. Aucune minute de transcription Plaud n'est utilisée."
  if ask "Connecter Plaud maintenant ?"; then
    npx -y "$PLAUD_PKG" login </dev/tty && touch data/.plaud-login
  fi
fi

# 5. Accès depuis le téléphone (facultatif) : Tailscale
TS="$(command -v tailscale || true)"
[[ -z "$TS" && -x /Applications/Tailscale.app/Contents/MacOS/Tailscale ]] && TS=/Applications/Tailscale.app/Contents/MacOS/Tailscale
if [[ -z "$TS" && ! -f data/.no-tailscale ]] && (( INTERACTIVE )); then
  bold "Accès depuis ton téléphone"
  echo "Tailscale relie ton Mac et ton iPhone en privé : l'appli devient accessible de partout, sans être publique."
  if ask "Installer Tailscale maintenant (Homebrew) ?"; then
    brew install --cask tailscale-app && open -a Tailscale
    echo "Connecte-toi dans l'app Tailscale (barre de menus), puis installe Tailscale sur ton iPhone avec le même compte."
  else
    touch data/.no-tailscale
  fi
fi

# 6. Service d'arrière-plan (recommandé)
install_service() {
  local protected=0
  case "$HERE" in
    "$HOME/Desktop"*|"$HOME/Documents"*|"$HOME/Downloads"*|"$HOME/Library/Mobile Documents"*) protected=1 ;;
  esac
  if (( protected )); then
    if [[ -e "$TARGET" ]]; then
      echo "Le dossier $TARGET existe déjà : déplace-le ou supprime-le, puis relance."
      pause_exit 1
    fi
    bold "Déplacement vers $TARGET…"
    mkdir -p "$HOME/Applications"
    mv "$HERE" "$TARGET" || pause_exit 1
    ln -s "$TARGET" "$HERE"
    cd "$TARGET" || pause_exit 1
    HERE="$TARGET"
    echo "Fait. Un raccourci « Notepin Studio » reste à l'ancien emplacement."
    rm -rf .venv            # l'environnement Python contient des chemins absolus : on le recrée
    setup_venv
  fi
  mkdir -p "$HOME/Library/LaunchAgents" "$HOME/Library/Logs"
  cat > "$PLIST" <<PLISTEOF
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
  <key>Label</key><string>$LABEL</string>
  <key>ProgramArguments</key>
  <array>
    <string>$HERE/.venv/bin/python</string>
    <string>-m</string>
    <string>app.service</string>
  </array>
  <key>WorkingDirectory</key><string>$HERE</string>
  <key>EnvironmentVariables</key>
  <dict>
    <key>PATH</key><string>/opt/homebrew/bin:/usr/local/bin:/Library/TeX/texbin:$HOME/.local/bin:/usr/bin:/bin:/usr/sbin:/sbin</string>
    <key>NOTEPIN_PORT</key><string>$PORT</string>
    <key>PYTHONUNBUFFERED</key><string>1</string>
  </dict>
  <key>RunAtLoad</key><true/>
  <key>KeepAlive</key><true/>
  <key>ThrottleInterval</key><integer>3</integer>
  <key>StandardOutPath</key><string>$LOG</string>
  <key>StandardErrorPath</key><string>$LOG</string>
</dict>
</plist>
PLISTEOF
  launchctl bootout "gui/$(id -u)" "$PLIST" 2>/dev/null
  launchctl bootstrap "gui/$(id -u)" "$PLIST" || pause_exit 1
  bold "Démarrage du service…"
  if wait_up 80; then
    open "$URL"
    if (( ! INTERACTIVE )); then
      bold "Notepin Studio est installé et tourne en arrière-plan : $URL"
      echo "Il reste à faire par la personne, dans l'interface qui vient de s'ouvrir (écran d'accueil) :"
      echo "  1. Connecter Plaud (bouton « Connecter Plaud ») ;"
      echo "  2. Choisir qui rédige les notes : Claude, ChatGPT, une clé API ou un modèle local ;"
      echo "  3. Dans l'app Plaud du téléphone, couper l'Auto-Transcribe (Réglages)."
      exit 0
    fi
    bold "Notepin Studio tourne en arrière-plan et redémarrera avec ta session."
    echo "Tu peux fermer cette fenêtre. Pour ouvrir l'interface : double-clique Notepin Studio.command, ou va sur $URL."
    echo "Pour arrêter le service : scripts/Arreter le service.command"
    sleep 3
    exit 0
  fi
  bold "Le service n'a pas démarré. Journal ($LOG) :"
  tail -n 25 "$LOG" 2>/dev/null
  pause_exit 1
}

if [[ ! -f data/.no-service ]]; then
  bold "Faire tourner Notepin Studio en arrière-plan ?"
  echo "Il démarre tout seul avec ta session, redémarre s'il plante, et tu n'as plus besoin de garder le Terminal ouvert."
  case "$HERE" in
    "$HOME/Desktop"*|"$HOME/Documents"*|"$HOME/Downloads"*)
      echo "macOS interdit aux services d'arrière-plan de lire le Bureau : le dossier sera déplacé dans"
      echo "  $TARGET"
      echo "et un raccourci restera ici, au même endroit, avec tes notes et tes réglages." ;;
  esac
  if ask "Installer le service ?" 0; then
    install_service
  else
    touch data/.no-service
  fi
fi

# 7. Démarrage au premier plan (sans service)
bold "Notepin Studio tourne sur $URL"
echo "Garde cette fenêtre ouverte pendant que tu l'utilises. Ctrl+C pour l'arrêter."
( wait_up 60 && open "$URL" ) &
# caffeinate : empêche la mise en veille tant que l'appli tourne (sauf écran rabattu sur batterie)
exec caffeinate -is .venv/bin/python -m app.main
