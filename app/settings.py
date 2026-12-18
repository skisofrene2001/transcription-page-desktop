"""Reglages de l'utilisateur (cle Groq), dans le dossier de configuration propre a chaque systeme."""

import json
import os
import sys
import threading

APP_NAME = "transcription.page"
_lock = threading.Lock()


def config_dir() -> str:
    if sys.platform == "win32":
        base = os.environ.get("APPDATA") or os.path.expanduser("~")
    elif sys.platform == "darwin":
        base = os.path.expanduser("~/Library/Application Support")
    else:
        base = os.environ.get("XDG_CONFIG_HOME") or os.path.expanduser("~/.config")
    path = os.path.join(base, APP_NAME)
    os.makedirs(path, exist_ok=True)
    return path


SETTINGS_FILE = os.path.join(config_dir(), "settings.json")


def load() -> dict:
    try:
        with open(SETTINGS_FILE, encoding="utf-8") as f:
            data = json.load(f)
            return data if isinstance(data, dict) else {}
    except (OSError, ValueError):
        return {}


def save(data: dict) -> None:
    with _lock:
        tmp = SETTINGS_FILE + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=2)
        try:
            os.chmod(tmp, 0o600)       # lisible par l'utilisateur seulement (macOS, Linux)
        except OSError:
            pass
        os.replace(tmp, SETTINGS_FILE)


def groq_key() -> str:
    return (os.environ.get("GROQ_API_KEY") or load().get("groq_api_key") or "").strip()


def set_groq_key(key: str) -> None:
    data = load()
    if key:
        data["groq_api_key"] = key
    else:
        data.pop("groq_api_key", None)
    save(data)
