# -*- mode: python ; coding: utf-8 -*-
# Construction : pyinstaller packaging/transcription-page.spec  (depuis la racine du depot)
import os
import sys
from PyInstaller.utils.hooks import collect_all, collect_submodules

ROOT = os.path.abspath(os.path.join(SPECPATH, ".."))
APP = os.path.join(ROOT, "app")
BIN = os.path.join(ROOT, "bin")
EXE_EXT = ".exe" if sys.platform == "win32" else ""
ICON = os.path.join(ROOT, "packaging", "icon.ico" if sys.platform == "win32" else "icon.icns" if sys.platform == "darwin" else "icon.png")

datas = [(os.path.join(APP, "web"), "web")]
binaries = [(os.path.join(BIN, name + EXE_EXT), "bin") for name in ("ffmpeg", "deno")]
hiddenimports = ["server", "settings", "paths", "transcription_engine"] + collect_submodules("uvicorn")

for pkg in ("yt_dlp", "yt_dlp_ejs", "faster_whisper", "ctranslate2", "youtube_transcript_api", "webview"):
    d, b, h = collect_all(pkg)
    datas += d
    binaries += b
    hiddenimports += h
datas = [d for d in datas if "youtube_transcript_api" + os.sep + "test" not in d[0]]

a = Analysis(
    [os.path.join(APP, "main.py")],
    pathex=[APP],
    binaries=binaries,
    datas=datas,
    hiddenimports=hiddenimports,
    runtime_hooks=[os.path.join(ROOT, "packaging", "sans_pyav.py")],
    # av, onnxruntime (filtre VAD) et PIL : demandés par des dépendances, jamais utilisés par l'application
    excludes=["tkinter", "matplotlib", "IPython", "pytest", "torch", "av", "onnxruntime", "PIL"],
    noarchive=False,
)
pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name="transcription-page",
    console=sys.platform.startswith("linux"),   # Linux : fenetre de terminal = bouton "arreter"
    icon=ICON,
    upx=False,
)
coll = COLLECT(exe, a.binaries, a.datas, name="transcription-page", upx=False)

if sys.platform == "darwin":
    app = BUNDLE(
        coll,
        name="transcription.page.app",
        icon=ICON,
        bundle_identifier="page.transcription.desktop",
        info_plist={
            "CFBundleName": "transcription.page",
            "CFBundleDisplayName": "transcription.page",
            "CFBundleShortVersionString": os.environ.get("TP_VERSION", "1.0.0"),
            "NSHighResolutionCapable": True,
            "LSMinimumSystemVersion": "11.0",
        },
    )
