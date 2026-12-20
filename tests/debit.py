"""Débit bridé : une seule reprise, fichier complet. Vrai yt-dlp, serveur local lent puis rapide, sans Internet. python tests/debit.py"""
import http.server
import os
import sys
import tempfile
import threading
import time

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "app"))
import transcription_engine as e  # noqa: E402

# 1. Seuils : (débit en Ko/s, taille en Mo) -> abandon ou non
vrai = e.time


def abandon(kos: float, mo: float) -> bool:
    horloge = [0.0]
    e.time = type("T", (), {"time": staticmethod(lambda: horloge[0])})
    crochet, total = e._surveiller_debit(), int(mo * 1024 ** 2)
    try:
        while horloge[0] * kos * 1024 < total:
            crochet({"status": "downloading", "downloaded_bytes": int(horloge[0] * kos * 1024), "total_bytes": total})
            horloge[0] += .5
        return False
    except e._DebitFaible:
        return True
    finally:
        e.time = vrai


assert abandon(32, 10), "bridage typique"
assert not abandon(1500, 40), "débit normal"
assert not abandon(400, 60), "connexion moyenne : recommencer ne servirait à rien"
assert not abandon(100, 2), "presque fini"
print("ok      seuils")

# 2. Le vrai yt-dlp : première adresse lente, abandonnée, la suivante rapide
CORPS = b"ID3" + os.urandom(6_000_000)
LENT = {"oui": True, "toujours": False, "coupures": 0}


class Serveur(http.server.BaseHTTPRequestHandler):
    def log_message(self, *a): pass

    def do_HEAD(self, corps=False):
        self.send_response(200)
        self.send_header("Content-Type", "audio/mpeg")
        self.send_header("Content-Length", str(len(CORPS)))
        self.end_headers()

    def do_GET(self):
        self.do_HEAD()
        envoye = 0
        try:
            while envoye < len(CORPS):
                self.wfile.write(CORPS[envoye:envoye + 10_000])
                envoye += 10_000
                if LENT["oui"]:
                    time.sleep(.1)                # environ 100 Ko/s
        except OSError:
            if envoye > 600_000:                  # pas la simple lecture de l'en-tête par yt-dlp
                LENT["coupures"] += 1
                LENT["oui"] = False


srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Serveur)
threading.Thread(target=srv.serve_forever, daemon=True).start()
with tempfile.TemporaryDirectory() as d:
    info, debut = {}, time.time()
    e._telecharger(f"http://127.0.0.1:{srv.server_port}/son.mp3",
                   {"outtmpl": os.path.join(d, "a.%(ext)s"), "quiet": True, "no_warnings": True, "noprogress": True}, d, info=info)
    duree = time.time() - debut
    fichiers = os.listdir(d)
    assert len(fichiers) == 1, fichiers
    with open(os.path.join(d, fichiers[0]), "rb") as f:
        assert f.read() == CORPS, "fichier abîmé"
assert info.get("relance") and info["relance"] < 300, info
assert duree < 30, f"{duree:.0f} s (60 s sans reprise)"
print(f"ok      reprise : {info['relance']} Ko/s constatés, fichier complet en {duree:.0f} s au lieu de 60")

# 3. Toujours lent : une seule reprise, puis on laisse finir
vus = []


class Faux:
    def __init__(self, opts): self.opts = opts
    def __enter__(self): return self
    def __exit__(self, *a): return False

    def download(self, urls):
        vus.append(bool(self.opts.get("progress_hooks")))
        if vus[-1]:
            raise e._DebitFaible(30)


e.yt_dlp.YoutubeDL = Faux
with tempfile.TemporaryDirectory() as d:
    e._telecharger("https://example.com", {}, d)
assert vus == [True, False], vus
print("ok      une seule reprise")
