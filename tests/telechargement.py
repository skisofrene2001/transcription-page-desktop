"""Un refus passager (403) est réessayé, pas les autres erreurs. Sans réseau. python tests/telechargement.py"""
import os
import sys
import tempfile

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "app"))
import transcription_engine as e  # noqa: E402

Erreur = e.yt_dlp.utils.DownloadError
e.time = type("T", (), {"sleep": staticmethod(lambda s: None), "time": staticmethod(e.time.time)})
REFUS = "ERROR: unable to download video data: HTTP Error 403: Forbidden"


def essai(erreurs, signe=lambda: None):
    """Renvoie (nombre d'essais, erreur finale)."""
    suite, vus = list(erreurs), []
    with tempfile.TemporaryDirectory() as d:
        class Faux:
            def __init__(self, opts): pass
            def __enter__(self): return self
            def __exit__(self, *a): return False

            def download(self, urls):
                assert not os.listdir(d), "reste de l'essai précédent"
                vus.append(1)
                open(os.path.join(d, "a.webm.part"), "wb").close()
                if suite:
                    raise Erreur(suite.pop(0))
        vrai, e.yt_dlp.YoutubeDL = e.yt_dlp.YoutubeDL, Faux
        try:
            e._telecharger("https://example.com", {}, d, signe)
            return len(vus), None
        except Exception as exc:
            return len(vus), exc
        finally:
            e.yt_dlp.YoutubeDL = vrai


def annuler():
    raise KeyError("annulé")


assert essai([]) == (1, None)
assert essai([REFUS]) == (2, None)
assert essai([REFUS, REFUS]) == (3, None)
assert essai([REFUS] * 3) == (4, None)
n, exc = essai([REFUS] * 4)
assert n == 4 and isinstance(exc, Erreur)
assert essai(["ERROR: Unsupported URL: https://www.tiktok.com/?_r=1"]) == (2, None)      # lien court TikTok
n, exc = essai(["ERROR: This video is unavailable"])
assert n == 1 and isinstance(exc, Erreur)
n, exc = essai([REFUS], annuler)
assert n == 1 and isinstance(exc, KeyError)
print("ok      téléchargement")
