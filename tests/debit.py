"""Téléchargement par morceaux : connexions lentes rouvertes, fichier intact, repli. Serveur local, sans Internet. python tests/debit.py"""
import http.server
import os
import re
import sys
import tempfile
import threading
import time

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "app"))
import transcription_engine as e  # noqa: E402

CORPS = os.urandom(6_300_123)
REGLE = {"mode": "", "n": 0}
verrou = threading.Lock()


class Serveur(http.server.BaseHTTPRequestHandler):
    def log_message(self, *a): pass

    def do_GET(self):
        with verrou:
            REGLE["n"] += 1
            n, mode = REGLE["n"], REGLE["mode"]
        a, b = map(int, re.match(r"bytes=(\d+)-(\d+)", self.headers["Range"]).groups())
        if mode == "refus" and n == 3:
            self.send_error(403)
            return
        if mode == "sans-plage":
            a, b = 0, len(CORPS) - 1
        self.send_response(200 if mode == "sans-plage" else 206)
        self.send_header("Content-Length", str(b + 1 - a))
        self.end_headers()
        lent = mode == "toujours-lent" or (mode == "bride" and n % 3 == 0)
        try:
            for i in range(a, b + 1, 10_000):
                self.wfile.write(CORPS[i:min(i + 10_000, b + 1)])
                if lent:
                    time.sleep(.1 if mode == "bride" else .05)       # environ 100 ou 200 Ko/s
        except OSError:
            pass


srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Serveur)
threading.Thread(target=srv.serve_forever, daemon=True).start()
CHOIX = {"url": f"http://127.0.0.1:{srv.server_port}/son", "protocol": "https", "ext": "webm", "filesize": len(CORPS)}


class Faux:
    choix = CHOIX

    def __init__(self, opts): pass
    def __enter__(self): return self
    def __exit__(self, *a): return False
    def extract_info(self, url, download): return self.choix


e.yt_dlp.YoutubeDL = Faux


def essai(mode, signe=lambda: None, choix=CHOIX):
    REGLE.update(mode=mode, n=0)
    Faux.choix, info, debut = choix, {}, time.time()
    with tempfile.TemporaryDirectory() as d:
        fait = e._telecharger_morceaux("https://example.com", {}, d, signe, info)
        fichiers = os.listdir(d)
        if fait:
            with open(os.path.join(d, *fichiers), "rb") as f:
                assert f.read() == CORPS, f"{mode} : fichier abîmé"
        else:
            assert not fichiers, f"{mode} : reste {fichiers}"
    return fait, info.get("reprises"), time.time() - debut


fait, reprises, s = essai("")
assert fait and reprises == 0
print(f"ok      normal, {s:.1f} s")
fait, reprises, s = essai("bride")
assert fait and reprises >= 1, (fait, reprises)
print(f"ok      une connexion sur trois bridée : {reprises} reprises, fichier intact, {s:.1f} s")
fait, reprises, s = essai("toujours-lent")
assert fait and s < 25, (fait, s)
print(f"ok      connexion lente partout : on laisse finir, {s:.1f} s")
for mode in ("refus", "sans-plage"):
    assert essai(mode)[0] is False, mode
for sans in ({**CHOIX, "filesize": None}, {**CHOIX, "protocol": "m3u8_native"}):
    assert essai("", choix=sans)[0] is False
print("ok      refus, serveur sans morceaux, taille inconnue, HLS : repli, dossier vide")


def annuler():
    raise KeyError("annulé")


try:
    essai("toujours-lent", annuler)
    raise SystemExit("annulation ignorée")
except KeyError:
    print("ok      annulation")
