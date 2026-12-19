"""Vidéos doublées par YouTube : la langue d'origine, jamais celle du doublage. Sans réseau. python tests/doublage.py"""
import os
import sys
from types import SimpleNamespace as N

sys.path.insert(0, os.environ.get("MOTEUR") or os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "app"))
import transcription_engine as e  # noqa: E402


def son(*langues):
    """Pistes audio ; la première est celle d'origine."""
    return {"formats": [{"language": l, "language_preference": 10 if i == 0 else -1, "acodec": "opus"} for i, l in enumerate(langues)]}


def piste(code, auto=True):
    return N(language_code=code, is_generated=auto, is_translatable=False, fetch=lambda: [{"text": "texte " + code, "start": 0, "duration": 1}])


assert e.langue_doublee(son("ar", "en-US")) == "ar"
assert e.langue_doublee(son("en-US")) is None and e.langue_doublee(son("en-US", "en-GB")) is None
assert e.langue_doublee(None) is None and e.langue_doublee({}) is None
# (pistes de l'API, audio, sous-titres yt-dlp, automatiques yt-dlp, langue demandée) -> (résultat, langue)
AUTO = {k: [{"ext": "json3", "url": "x"}] for k in ("en", "en-orig", "fr", "de")}
CAS = [
    ([piste("en")], son("fr", "en-US"), {}, AUTO, "auto", "whisper", "fr"),          # seule piste : celle du doublage
    ([piste("en")], son("fr", "en-US"), {}, AUTO, "fr", "whisper", "fr"),            # « fr » automatique = doublage retraduit
    ([piste("en")], son("fr", "en-US"), {}, AUTO, "en", "texte en", "en"),           # doublage demandé exprès
    ([piste("en"), piste("fr", False)], son("fr", "en-US"), {}, {}, "auto", "texte fr", "fr"),
    ([piste("ar"), piste("en"), piste("fr")], son("en-US", "ar", "fr-FR"), {}, {}, "auto", "texte en", "en"),
    ([piste("en")], son("en-US"), {}, {}, "auto", "texte en", "en"),                 # vidéo ordinaire : inchangé
]
e.groq_api_key = lambda: None
e.transcribe_with_whisper = lambda url, language="fr", info=None, **k: (info.update(lang=language), ("whisper", []))[1]
for pistes, audio, manuels, autos, demande, attendu, langue in CAS:
    e._yt_api_tracks = lambda v, p=pistes: p
    info = {}
    texte, _ = e.transcribe_youtube("x", language=demande, info=info, lang_hint=audio["formats"][0]["language"],
                                    raw_info={**audio, "subtitles": manuels, "automatic_captions": autos})
    assert (texte, e._base(info["lang"])) == (attendu, langue), (demande, texte, info)
print("ok      doublage :", len(CAS), "cas")
