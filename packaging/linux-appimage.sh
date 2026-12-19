#!/bin/bash
# Un seul fichier à télécharger et à lancer, à partir de l'application déjà construite.
#   bash packaging/linux-appimage.sh dist/transcription-page release/transcription-page-1.2.3-linux-x64.AppImage
set -euo pipefail
ICI="$(cd "$(dirname "$0")" && pwd)"; SRC="$1"; SORTIE="$2"; W="$(mktemp -d)"; trap 'rm -rf "$W"' EXIT
OUTIL=1.9.1; MOTEUR=20251108
case "$(uname -m)" in
x86_64)  OUTIL_SHA=ed4ce84f0d9caff66f50bcca6ff6f35aae54ce8135408b3fa33abfc3cb384eb0
         MOTEUR_SHA=2fca8b443c92510f1483a883f60061ad09b46b978b2631c807cd873a47ec260d ;;
aarch64) OUTIL_SHA=f0837e7448a0c1e4e650a93bb3e85802546e60654ef287576f46c71c126a9158
         MOTEUR_SHA=00cbdfcf917cc6c0ff6d3347d59e0ca1f7f45a6df1a428a0d6d8a78664d87444 ;;
*) echo "architecture non prévue : $(uname -m)"; exit 1 ;;
esac
prendre() { curl -sfL --retry 5 --retry-all-errors -o "$2" "$1"; echo "$3  $2" | sha256sum -c - ; }
prendre "https://github.com/AppImage/appimagetool/releases/download/$OUTIL/appimagetool-$(uname -m).AppImage" "$W/outil" $OUTIL_SHA
prendre "https://github.com/AppImage/type2-runtime/releases/download/$MOTEUR/runtime-$(uname -m)" "$W/moteur" $MOTEUR_SHA
chmod +x "$W/outil"

D="$W/AppDir"; mkdir "$D"
cp -a "$SRC/." "$D/"
cp "$ICI/icon.png" "$D/transcription-page.png"; ln -s transcription-page.png "$D/.DirIcon"
ln -s transcription-page "$D/AppRun"
cat > "$D/transcription-page.desktop" <<DESKTOP
[Desktop Entry]
Type=Application
Name=transcription.page
Comment=Video to text (YouTube, Instagram, TikTok, Facebook)
Comment[fr]=Vidéo en texte (YouTube, Instagram, TikTok, Facebook)
Exec=transcription-page
Icon=transcription-page
Terminal=false
Categories=AudioVideo;
X-AppImage-Version=${TP_VERSION:-0.0.0}
DESKTOP
mkdir -p "$(dirname "$SORTIE")"
ARCH="$(uname -m)" APPIMAGE_EXTRACT_AND_RUN=1 "$W/outil" --no-appstream --runtime-file "$W/moteur" "$D" "$SORTIE"
chmod +x "$SORTIE"; ls -l "$SORTIE"
