"""
preparer_binaires.py
Place dans bin/ les programmes fournis avec l'application, pour le systeme courant :
- ffmpeg (paquet imageio-ffmpeg, avec Opus)
- deno (moteur JavaScript dont yt-dlp a besoin pour YouTube), telecharge depuis GitHub.
"""

import http.client
import io
import os
import platform
import shutil
import stat
import sys
import time
import urllib.request
import zipfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BIN = os.path.join(ROOT, "bin")
DENO_VERSION = os.environ.get("DENO_VERSION", "")   # vide : derniere version
EXE = ".exe" if sys.platform == "win32" else ""


def deno_target() -> str:
    arch = platform.machine().lower()
    arm = arch in ("arm64", "aarch64")
    if sys.platform == "win32":
        return "x86_64-pc-windows-msvc"
    if sys.platform == "darwin":
        return "aarch64-apple-darwin" if arm else "x86_64-apple-darwin"
    return "aarch64-unknown-linux-gnu" if arm else "x86_64-unknown-linux-gnu"


def make_exec(path: str) -> None:
    os.chmod(path, os.stat(path).st_mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)


def telecharger(url: str, essais: int = 5) -> bytes:
    """Une coupure reseau passagere ne doit pas faire echouer toute une construction."""
    for n in range(1, essais + 1):
        try:
            with urllib.request.urlopen(url, timeout=300) as r:
                return r.read()
        except (OSError, http.client.HTTPException) as e:
            if n == essais or getattr(e, "code", 0) == 404:
                raise
            print(f"Echec ({e}), nouvel essai {n + 1}/{essais}")
            time.sleep(3 * n)


def main():
    os.makedirs(BIN, exist_ok=True)

    import imageio_ffmpeg
    ffmpeg = os.path.join(BIN, "ffmpeg" + EXE)
    shutil.copy2(imageio_ffmpeg.get_ffmpeg_exe(), ffmpeg)
    make_exec(ffmpeg)
    print(f"ffmpeg -> {ffmpeg}")

    deno = os.path.join(BIN, "deno" + EXE)
    if not os.path.isfile(deno):
        base = f"download/{DENO_VERSION}" if DENO_VERSION else "latest/download"
        url = f"https://github.com/denoland/deno/releases/{base}/deno-{deno_target()}.zip"
        print(f"Telechargement de {url}")
        data = telecharger(url)
        with zipfile.ZipFile(io.BytesIO(data)) as z:
            with z.open("deno" + EXE) as src, open(deno, "wb") as dst:
                shutil.copyfileobj(src, dst)
        make_exec(deno)
    print(f"deno -> {deno}")


if __name__ == "__main__":
    main()
