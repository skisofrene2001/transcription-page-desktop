"""Essai de bout en bout : l'application démarre, puis transcrit un fichier sans clé, avec le modèle local.

    python tests/application.py <programme> [arguments]      # application construite, ou : python app/main.py
"""
import json
import os
import socket
import subprocess
import sys
import tempfile
import time
import urllib.request

ICI = os.path.dirname(os.path.abspath(__file__))
with socket.socket() as s:
    s.bind(("127.0.0.1", 0))
    port = s.getsockname()[1]
base = f"http://127.0.0.1:{port}"


def lire(chemin: str, data=None) -> bytes:
    with urllib.request.urlopen(urllib.request.Request(base + chemin, data=data), timeout=30) as r:
        return r.read()


with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as reglages:
    env = {**os.environ, "TP_PORT": str(port), "TP_BROWSER": "1", "APPDATA": reglages, "XDG_CONFIG_HOME": reglages}
    vu = os.path.join(reglages, "navigateur.txt")       # ce que reçoit le navigateur lancé par l'application
    if sys.platform.startswith("linux") and "BROWSER" not in env:
        faux = os.path.join(reglages, "navigateur.sh")
        with open(faux, "w") as f:
            f.write(f'#!/bin/sh\necho "$1 [$LD_LIBRARY_PATH]" > "{vu}.tmp"; mv "{vu}.tmp" "{vu}"\n')
        os.chmod(faux, 0o755)
        env["BROWSER"] = faux + " %s"
    env.setdefault("BROWSER", "true")
    env.pop("GROQ_API_KEY", None)           # sans clé : c'est le modèle local qui doit travailler
    app = subprocess.Popen(sys.argv[1:], env=env)
    try:
        fin = time.time() + 120
        while True:
            try:
                lire("/api/health")
                break
            except OSError:
                if app.poll() is not None or time.time() > fin:
                    raise SystemExit("L'application ne démarre pas.")
                time.sleep(.3)
        assert b"transcription" in lire("/")
        print("ok      démarrage et accueil", flush=True)
        if env["BROWSER"] != "true" and sys.platform.startswith("linux"):
            fin = time.time() + 20
            while not os.path.isfile(vu):
                assert time.time() < fin, "Le navigateur n'a pas été ouvert."
                time.sleep(.2)
            with open(vu) as f:
                recu = f.read().strip()
            # les bibliothèques de l'application ne doivent pas être imposées au navigateur du système
            assert recu == f"{base}/ [{os.environ.get('LD_LIBRARY_PATH', '')}]", recu
            print("ok      navigateur :", recu, flush=True)

        with open(os.path.join(ICI, "voix-en.ogg"), "rb") as f:
            job = json.loads(lire("/api/desktop/file?name=voix-en.ogg&language=en&model=tiny", f.read()))["job_id"]
        fin = time.time() + 300
        while (etat := json.loads(lire(f"/api/job/{job}")))["status"] != "done":
            assert time.time() < fin, f"Transcription trop longue : {etat}"
            time.sleep(.5)
        texte = etat["result"]["transcript"].lower()
        assert "lecture" in texte and "group" in texte, texte
        print("ok      transcription locale :", texte)
    except BaseException:
        for d, _, noms in os.walk(reglages):
            if "app.log" in noms:
                with open(os.path.join(d, "app.log"), encoding="utf-8", errors="replace") as f:
                    print("--- journal de l'application\n" + f.read()[-4000:], flush=True)
        raise
    finally:
        app.kill()
        app.wait()
