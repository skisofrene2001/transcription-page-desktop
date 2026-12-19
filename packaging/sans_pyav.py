"""faster-whisper importe PyAV (environ 78 Mo) pour décoder les fichiers audio. L'application décode elle-même avec
ffmpeg et ne lui donne que des échantillons : un module vide suffit. Lancé par PyInstaller avant main.py."""
import sys
import types

sys.modules.setdefault("av", types.ModuleType("av"))
