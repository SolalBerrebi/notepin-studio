#!/bin/bash
# Installe (ou met à jour) Notepin Studio sur un Mac, en une commande à coller dans le Terminal :
#
#   curl -fsSL https://raw.githubusercontent.com/SolalBerrebi/notepin-studio/main/install.sh | bash
#
# 1. installe Homebrew s'il manque (il installe aussi les outils de développement Apple) ;
# 2. télécharge Notepin Studio dans ~/Applications/Notepin Studio ;
# 3. lance l'assistant de premier démarrage (Notepin Studio.command), qui installe le reste avec ton accord.

set -u
REPO="${NOTEPIN_REPO:-https://github.com/SolalBerrebi/notepin-studio.git}"
DIR="${NOTEPIN_DIR:-$HOME/Applications/Notepin Studio}"

bold() { printf "\n\033[1m%s\033[0m\n" "$*"; }
# Sans Terminal interactif (lancé par un assistant IA ou un script), on ne pose aucune question.
if [[ -n "${NOTEPIN_NONINTERACTIVE:-}" ]] || ! { true </dev/tty; } 2>/dev/null; then INTERACTIVE=0; else INTERACTIVE=1; fi
ask() {
  if (( ! INTERACTIVE )); then return "${2:-1}"; fi
  local a; read -r -p "$1 [O/n] " a </dev/tty; [[ -z "$a" || "$a" =~ ^[oOyY] ]]
}
fail() { printf "\n\033[31m%s\033[0m\n" "$*"; exit 1; }

bold "Installation de Notepin Studio"

[[ "$(uname)" == "Darwin" ]] || fail "Notepin Studio fonctionne uniquement sur Mac."
if [[ "$(uname -m)" != "arm64" ]]; then
  echo "Ce Mac n'a pas de puce Apple (M1, M2, M3, M4…) : la transcription locale ne fonctionnera pas."
  ask "Continuer quand même ?" || exit 1
fi
major="$(sw_vers -productVersion | cut -d. -f1)"
if (( major < 14 )); then
  echo "macOS $(sw_vers -productVersion) détecté. Notepin Studio demande macOS 14 (Sonoma) ou plus récent."
  ask "Continuer quand même ?" || exit 1
fi

# 1. Homebrew : le gestionnaire qui installe ffmpeg, Node, LaTeX…
if [[ -x /opt/homebrew/bin/brew ]]; then
  eval "$(/opt/homebrew/bin/brew shellenv)"
elif [[ -x /usr/local/bin/brew ]]; then
  eval "$(/usr/local/bin/brew shellenv)"
fi
if ! command -v brew >/dev/null 2>&1 && (( ! INTERACTIVE )); then
  bold "Homebrew manque, et son installation demande le mot de passe de la session Mac."
  echo "La personne doit lancer elle-même, dans l'app Terminal (Cmd + Espace, « Terminal »), puis relancer cette installation :"
  echo '  /bin/bash -c "$(curl -fsSL https://raw.githubusercontent.com/Homebrew/install/HEAD/install.sh)"'
  echo "(ou, plus simple, coller directement dans le Terminal la commande d'installation de Notepin Studio : elle s'occupe de tout)."
  exit 2
fi
if ! command -v brew >/dev/null 2>&1; then
  bold "Étape 1/3 : Homebrew"
  echo "Homebrew installe les outils dont Notepin Studio a besoin. C'est l'outil standard sur Mac."
  echo "Il va demander le mot de passe de ta session Mac : c'est normal, et rien ne s'affiche quand tu tapes."
  echo "L'installation peut prendre 5 à 15 minutes (outils de développement Apple compris)."
  ask "Installer Homebrew ?" || fail "Homebrew est nécessaire. Relance cette commande quand tu veux."
  /bin/bash -c "$(curl -fsSL https://raw.githubusercontent.com/Homebrew/install/HEAD/install.sh)" </dev/tty \
    || fail "L'installation de Homebrew a échoué. Relance la commande."
  if [[ -x /opt/homebrew/bin/brew ]]; then eval "$(/opt/homebrew/bin/brew shellenv)"; else eval "$(/usr/local/bin/brew shellenv)"; fi
fi

# git (les outils Apple installés avec Homebrew le fournissent ; sinon on l'installe)
if ! git --version >/dev/null 2>&1; then
  brew install git || fail "Impossible d'installer git."
fi

# 2. Le code de Notepin Studio
bold "Étape 2/3 : téléchargement de Notepin Studio"
if [[ -d "$DIR/.git" ]]; then
  echo "Notepin Studio est déjà installé dans $DIR : mise à jour."
  git -C "$DIR" pull --ff-only || fail "La mise à jour a échoué (fichiers modifiés à la main ?). Ouvre $DIR pour vérifier."
elif [[ -e "$DIR" ]]; then
  fail "Le dossier $DIR existe déjà mais ne vient pas de cet installateur. Renomme-le ou supprime-le, puis relance."
else
  mkdir -p "$(dirname "$DIR")"
  git clone "$REPO" "$DIR" || fail "Téléchargement impossible. Vérifie ta connexion Internet et relance."
fi
chmod +x "$DIR/Notepin Studio.command" "$DIR/scripts/"*.command 2>/dev/null

# 3. Assistant de premier démarrage
bold "Étape 3/3 : configuration"
echo "L'assistant va installer le reste (quelques minutes) et te demander de connecter Plaud et Claude."
cd "$DIR" || exit 1
if (( INTERACTIVE )); then
  exec bash "Notepin Studio.command" </dev/tty
fi
NOTEPIN_NONINTERACTIVE=1 exec bash "Notepin Studio.command" </dev/null
