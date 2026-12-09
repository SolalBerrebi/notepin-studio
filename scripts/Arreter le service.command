#!/bin/bash
# Arrête Notepin Studio en arrière-plan et le retire du démarrage de session.
# Tes notes, réglages et modèles ne sont pas touchés. Pour le relancer : Notepin Studio.command.

LABEL="studio.notepin.server"
PLIST="$HOME/Library/LaunchAgents/$LABEL.plist"

if [[ ! -f "$PLIST" ]]; then
  echo "Le service n'est pas installé."
else
  launchctl bootout "gui/$(id -u)" "$PLIST" 2>/dev/null
  rm -f "$PLIST"
  echo "Service arrêté et retiré du démarrage."
fi
cd "$(dirname "$0")/.." && rm -f data/.no-service
echo "Au prochain double-clic sur Notepin Studio.command, il te reproposera le mode arrière-plan."
read -r -p "Appuie sur Entrée pour fermer."
