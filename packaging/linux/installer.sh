#!/bin/sh
# Ajoute transcription.page au menu des applications (pour l'utilisateur courant).
set -e
DIR="$(cd "$(dirname "$0")" && pwd)"
mkdir -p "$HOME/.local/share/applications"
cat > "$HOME/.local/share/applications/transcription-page.desktop" <<DESKTOP
[Desktop Entry]
Type=Application
Name=transcription.page
Comment=Vidéo en texte (YouTube, Instagram, TikTok, Facebook)
Exec="$DIR/transcription-page"
Icon=$DIR/icon.png
Terminal=false
Categories=AudioVideo;Utility;
DESKTOP
echo "transcription.page ajouté au menu des applications."
