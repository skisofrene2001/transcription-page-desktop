"""Emplacements des fichiers fournis avec l'application (ffmpeg, deno, interface)."""

import os
import sys

VERSION = "1.0.2"

if getattr(sys, "frozen", False):          # application construite par PyInstaller
    BASE = sys._MEIPASS
    WEB_DIR = os.path.join(BASE, "web")
    BIN_DIR = os.path.join(BASE, "bin")
else:                                      # depuis les sources
    HERE = os.path.dirname(os.path.abspath(__file__))
    WEB_DIR = os.path.join(HERE, "web")
    BIN_DIR = os.path.join(os.path.dirname(HERE), "bin")


def expose_binaries() -> None:
    """ffmpeg et deno fournis avec l'application passent avant ceux du systeme."""
    if os.path.isdir(BIN_DIR):
        os.environ["PATH"] = BIN_DIR + os.pathsep + os.environ.get("PATH", "")
