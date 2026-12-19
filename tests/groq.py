"""Quota Groq épuisé : le modèle turbo prend la suite, puis Whisper local. Sans réseau ni clé. python tests/groq.py"""
import os
import sys
import tempfile
import time

import numpy as np
import requests

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "app"))
import transcription_engine as e  # noqa: E402

TEXTE = {"language": "french", "segments": [{"start": 0, "end": 1, "text": " Bonjour"}]}
epuises, appels = {}, []


class Reponse:
    def __init__(self, code, headers=None):
        self.status_code, self.headers, self.text = code, headers or {}, "erreur"

    def json(self):
        return TEXTE


def post(url, headers, files, data, timeout):
    appels.append(data["model"])
    etat = epuises.get(data["model"])
    return Reponse(200) if etat is None else Reponse(*etat)


requests.post = post
e._opus = lambda samples, path: open(path, "wb").close()
son = np.full(16000 * 5, .1, np.float32)


def essai(translate=False, langue="fr"):
    appels.clear()
    heard = {}
    with tempfile.TemporaryDirectory() as d:
        try:
            segs = e.transcribe_with_groq(son, d, langue, translate, "gsk_essai", None, heard)
            assert segs[0]["text"] == " Bonjour"
        except RuntimeError:
            return None
    return heard["model"]


JOUR = (429, {"retry-after": "864"})
assert essai() == e.GROQ_MODEL and appels == [e.GROQ_MODEL]
epuises[e.GROQ_MODEL] = JOUR
assert essai() == e.GROQ_BACKUP and appels == [e.GROQ_MODEL, e.GROQ_BACKUP]
assert essai(langue=None) == e.GROQ_BACKUP and appels == [e.GROQ_BACKUP], "le modèle épuisé est redemandé"
assert essai(langue="ar") == e.GROQ_BACKUP
assert essai(translate=True) is None and appels == [], "le turbo ne sait pas traduire"
epuises[e.GROQ_BACKUP] = JOUR
assert essai() is None and appels == [e.GROQ_BACKUP]
assert essai() is None and appels == []                                   # les deux en pause : Whisper local
epuises.clear()
e._groq_paused[e.GROQ_MODEL] = time.time() - 1                             # délai passé : retour à large-v3
assert essai() == e.GROQ_MODEL
epuises[e.GROQ_MODEL] = (401, {})
assert essai() is None and appels == [e.GROQ_MODEL], "une clé refusée ne doit pas être réessayée"
print("ok      quota Groq")
