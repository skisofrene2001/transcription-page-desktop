"""Emplacements des fichiers fournis avec l'application (ffmpeg, deno, interface)."""

import os
import sys

VERSION = "1.0.5"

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


def rendre_bibliotheques() -> None:
    """Linux : PyInstaller impose ses bibliotheques par LD_LIBRARY_PATH. Les notres sont deja chargees ; les programmes
    lances ensuite (navigateur du systeme) doivent retrouver les leurs, sinon ils peuvent refuser de demarrer."""
    if getattr(sys, "frozen", False) and sys.platform.startswith("linux"):
        avant = os.environ.pop("LD_LIBRARY_PATH_ORIG", None)
        os.environ.pop("LD_LIBRARY_PATH", None)
        if avant:
            os.environ["LD_LIBRARY_PATH"] = avant


def certificats() -> None:
    """Linux minimal sans certificats racine : ceux fournis avec l'application (certifi), pour les telechargements."""
    if not (getattr(sys, "frozen", False) and sys.platform.startswith("linux")):
        return
    import ssl
    lieux = ssl.get_default_verify_paths()      # None si l'emplacement n'existe pas
    if lieux.cafile or (lieux.capath and os.listdir(lieux.capath)):
        return
    import certifi
    os.environ["SSL_CERT_FILE"] = certifi.where()
    print("[i] Aucun certificat racine sur ce systeme : certificats de l'application utilises.")
