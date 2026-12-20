"""La vraie fenêtre de l'application (pywebview) : enregistrer en Word et en Anki, demander l'impression.

    python tests/fenetre.py              # Windows ou macOS, sans réseau ni clé ; la fenêtre s'ouvre quelques secondes
Seules l'IA et la boîte « Enregistrer sous » sont simulées.
"""
import json
import os
import sys
import tempfile
import threading
import time
import traceback
import zipfile

DOSSIER = tempfile.mkdtemp(prefix="tp-fenetre-")
os.environ.update(APPDATA=DOSSIER, HOME=DOSSIER, TP_PORT="47933", TP_NO_UPDATE_CHECK="1")
os.environ.pop("GROQ_API_KEY", None)
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "app"))

import webview  # noqa: E402

import main  # noqa: E402
import server  # noqa: E402

CARTES = [{"front": "Qu'est-ce qu'un « quota » ?", "back": 'Une limite, dite "maximum".'}, {"front": "ما هي الذاكرة؟", "back": "القدرة على الحفظ."}]
server.ai_action = lambda segments, action, lang, *reste: {"action": action, "lang": lang, "format": "cards", "content": CARTES}
code = [1]


def attendre(w, js: str, quoi: str, limite: float = 40):
    fin = time.time() + limite
    while time.time() < fin:
        try:
            if w.evaluate_js(js):
                return
        except Exception:
            pass                                  # page pas encore prête
        time.sleep(.2)
    raise AssertionError("délai dépassé : " + quoi)


def enregistrer(w, bouton: str, nom: str) -> str:
    chemin = os.path.join(DOSSIER, nom)
    demandes = []

    def boite(*a, **k):
        demandes.append(k.get("save_filename"))
        return (chemin,)
    w.create_file_dialog = boite
    w.evaluate_js(f"document.querySelector({json.dumps(bouton)}).click()")
    fin = time.time() + 15
    while time.time() < fin and not (os.path.isfile(chemin) and os.path.getsize(chemin)):
        time.sleep(.1)
    assert demandes and os.path.isfile(chemin), f"{nom} : rien n'a été enregistré"
    assert demandes[0].endswith(os.path.splitext(nom)[1]), demandes
    time.sleep(.3)
    return chemin


def essai():
    try:
        while not webview.windows:
            time.sleep(.1)
        w = webview.windows[0]
        attendre(w, "!!(window.pywebview && window.pywebview.api && window.pywebview.api.save_file && window.TPExport && document.querySelector('[data-sample=youtube]'))", "page")
        time.sleep(1)
        w.evaluate_js("document.querySelector('[data-sample=youtube]').click()")
        attendre(w, "!!document.querySelector('#sheet .reading .line')", "exemple")
        with zipfile.ZipFile(enregistrer(w, '#export-menu [data-format="docx"]', "texte.docx")) as z:
            assert z.testzip() is None and len(z.read("word/document.xml")) > 1000
        print("ok      Word enregistré")
        w.evaluate_js("document.querySelector('[data-ai=cards]').click()")
        attendre(w, "document.querySelectorAll('.fcard').length === 2", "cartes")
        with open(enregistrer(w, '[data-ai-export="anki"]', "cartes.txt"), encoding="utf-8") as f:
            texte = f.read()
        assert texte.startswith("#separator:tab") and "ما هي الذاكرة؟" in texte and '""maximum""' in texte, texte
        print("ok      cartes Anki enregistrées")
        # La boîte d'impression bloque la page : on relève l'événement qui la précède
        print("impression :", w.evaluate_js("String(window.print).slice(0, 120)"))
        w.evaluate_js("window.addEventListener('beforeprint', () => { fetch('/api/desktop/ping?imprime=1', { method: 'POST', keepalive: true }); }); 0")
        w.evaluate_js("setTimeout(() => document.querySelector('[data-ai-export=pdf]').click(), 50); 0")
        fin = time.time() + 20
        while time.time() < fin and not imprime.is_set():
            time.sleep(.1)
        assert imprime.is_set(), "l'impression n'est jamais partie"
        print("ok      impression (PDF) demandée")
        code[0] = 0
    except BaseException:
        traceback.print_exc()
    finally:
        sys.stdout.flush()
        os._exit(code[0])


imprime = threading.Event()


@server.app.middleware("http")
async def temoin(request, call_next):
    if request.query_params.get("imprime"):
        imprime.set()
    return await call_next(request)


main.start_server(47933)
threading.Thread(target=essai, daemon=True).start()
if not main.run_window("http://127.0.0.1:47933/"):
    sys.exit("La fenêtre ne s'ouvre pas.")
