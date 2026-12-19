#!/bin/bash
# ffmpeg réduit à ce que l'application demande : lire le son de tout format courant, encoder en Opus, et servir de
# téléchargeur de secours à yt-dlp. Tous les décodeurs natifs restent ; les encodeurs vidéo externes disparaissent.
#   bash packaging/ffmpeg.sh <dossier de travail>   ->  <dossier>/ffmpeg(.exe)
set -euo pipefail
FF=8.1.4;   FF_SHA=8155bdaf6640bfcec206d543a152832d1737a225eb64edf7d9e4f912f0f04bac
OPUS=1.5.2; OPUS_SHA=65c1d2f78b9f2fb20082c38cbe47c951ad5839345876e46941612ee87f9a7ce1
mkdir -p "$1"; cd "$1"; W="$PWD"; J=$(getconf _NPROCESSORS_ONLN 2>/dev/null || nproc)
sha() { if command -v sha256sum >/dev/null; then sha256sum "$1"; else shasum -a 256 "$1"; fi | cut -d' ' -f1 | tr -d '\\'; }
prendre() { curl -sfL --retry 5 --retry-all-errors -o "$2" "$1"; [ "$(sha "$2")" = "$3" ] || { echo "empreinte inattendue : $2"; exit 1; }; }
prendre "https://ffmpeg.org/releases/ffmpeg-$FF.tar.xz" ffmpeg.tar.xz $FF_SHA &  a=$!
prendre "https://downloads.xiph.org/releases/opus/opus-$OPUS.tar.gz" opus.tar.gz $OPUS_SHA & b=$!
wait $a; wait $b
tar xf ffmpeg.tar.xz; tar xf opus.tar.gz
R=(); L=""
case "$(uname -s)" in
Darwin) export MACOSX_DEPLOYMENT_TARGET=11.0; R=(--enable-securetransport) ;;
Linux)  R=(--enable-openssl --enable-version3) ;;
*)      R=(--enable-schannel); L="-static" ;;
esac
(cd "opus-$OPUS" && ./configure --quiet --prefix="$W/opus" --disable-shared --enable-static --disable-doc --disable-extra-programs && make -s -j"$J" && make -s install) >opus.log 2>&1 || { tail -40 opus.log; exit 1; }
# openssl en statique (Linux) : le programme doit tourner sur toute distribution
if [ "$(uname -s)" = Linux ]; then
  mkdir -p ssl; D=$(pkg-config --variable=libdir openssl); cp "$D/libssl.a" "$D/libcrypto.a" ssl/; L="-L$W/ssl"
fi
cd "ffmpeg-$FF"
PKG_CONFIG_PATH="$W/opus/lib/pkgconfig" ./configure --pkg-config=pkg-config --pkg-config-flags=--static --extra-ldflags="$L" \
  --disable-autodetect --disable-doc --disable-debug --disable-ffplay --disable-ffprobe --disable-avdevice \
  --disable-encoders --enable-encoder=libopus,aac,flac,pcm_s16le,pcm_f32le --enable-libopus "${R[@]}" >../configure.log 2>&1 \
  || { tail -20 ../configure.log ffbuild/config.log; exit 1; }
make -s -j"$J" >../make.log 2>&1 || { grep -iE "error|undefined" ../make.log | head -30; exit 1; }
F=ffmpeg; [ -f ffmpeg.exe ] && F=ffmpeg.exe
strip "$F"; cp "$F" "$W/"; ls -l "$W/$F"
case "$(uname -s)" in Darwin) otool -L "$W/$F" ;; Linux) ldd "$W/$F" ;; esac
