"""Contrôle de l'interface dans un vrai navigateur, sans réseau ni clé.

    pip install playwright && playwright install chromium
    python tests/interface.py            # ou --canal msedge / chrome pour un navigateur déjà installé
"""
import io
import json
import os
import socket
import subprocess
import sys
import tempfile
import time
import urllib.request
import wave
import zipfile
from urllib.parse import parse_qs, urlparse

from playwright.sync_api import sync_playwright

RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CANAL = sys.argv[sys.argv.index("--canal") + 1] if "--canal" in sys.argv else None


def port_libre() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def attendre(url: str, proc, limite: float = 60) -> None:
    fin = time.time() + limite
    while time.time() < fin:
        if proc.poll() is not None:
            raise SystemExit("L'application s'est arrêtée au démarrage.")
        try:
            urllib.request.urlopen(url, timeout=2)
            return
        except OSError:
            time.sleep(.2)
    raise SystemExit("L'application ne répond pas.")


def controler_lecteur(pg, base: str) -> None:
    """Le fichier transcrit se réécoute dans la page : la phrase lue est suivie, toucher une phrase y amène le son."""
    modele = json.load(urllib.request.urlopen(base + "/api/sample/youtube"))
    segments = [{"id": i, "start": i * 4, "end": i * 4 + 4, "text": f"Phrase numéro {i}."} for i in range(5)]
    son = io.BytesIO()
    with wave.open(son, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(8000)
        w.writeframes(bytes(8000 * 2 * 20))
    pg.route("**/api/desktop/file?*", lambda r: r.fulfill(json={
        **modele, "platform": "file", "segments": segments, "transcript": " ".join(x["text"] for x in segments),
        "metadata": {**modele["metadata"], "title": "note vocale", "duration": 20}}))
    pg.locator("#file-input").set_input_files({"name": "note.wav", "mimeType": "audio/wav", "buffer": son.getvalue()})
    pg.wait_for_function("document.querySelector('#media-title').textContent.includes('note vocale')", timeout=20000)
    pg.wait_for_function("!document.querySelector('#btn-transcribe').disabled")
    pg.locator("#media-play").click()
    pg.wait_for_function("(document.querySelector('#player video') || {}).currentTime > .3", timeout=8000)
    lue = "[...document.querySelectorAll('#reading .line')].findIndex(e => e.classList.contains('now'))"
    pg.wait_for_function(lue + " === 0", timeout=4000)
    pg.locator("#reading .line").nth(3).click()
    pg.wait_for_function(lue + " === 3", timeout=4000)
    pg.locator("#player-close").click()
    assert not pg.locator("#player video").count(), "le lecteur reste ouvert"
    pg.unroute("**/api/desktop/file?*")


def controler_file(pg, base: str) -> None:
    """Plusieurs fichiers : dans l'ordre, un échec n'arrête pas la suite, tout est dans l'historique."""
    modele = json.load(urllib.request.urlopen(base + "/api/sample/youtube"))
    recus, attente = [], {"s": 0}

    def repondre(route):
        nom = parse_qs(urlparse(route.request.url).query)["name"][0]
        recus.append(nom)
        time.sleep(attente["s"])
        if nom.startswith("rate"):
            route.fulfill(status=415, json={"detail": {"code": "bad_file", "message": "illisible"}})
            return
        titre = nom.rsplit(".", 1)[0]
        route.fulfill(json={**modele, "platform": "file", "metadata": {**modele["metadata"], "title": titre}})

    pg.route("**/api/desktop/file?*", repondre)
    fichiers = [{"name": n, "mimeType": "audio/mpeg", "buffer": b"x"} for n in ("cours.mp3", "rate.mp3", "cours.mp4", "fin.mp3")]
    ligne, fini = pg.locator("#file-queue p"), "!document.querySelector('#btn-transcribe').disabled"
    avant = pg.locator("#history-count").text_content()
    pg.locator("#file-input").set_input_files(fichiers)
    pg.wait_for_function("document.querySelector('#file-queue p').textContent.includes('rate.mp3') && "
                         "document.querySelector('#file-queue-stop').hidden", timeout=30000)
    assert recus == ["cours.mp3", "rate.mp3", "cours.mp4", "fin.mp3"], recus
    assert "3" in ligne.inner_text() and "4" in ligne.inner_text(), ligne.inner_text()
    assert int(pg.locator("#history-count").text_content()) == int(avant or 0) + 3, "fichier absent de l'historique"
    # Glisser-déposer, puis un ajout en cours de route, puis arrêt : le fichier commencé se termine, pas les suivants
    recus.clear()
    attente["s"] = 1
    pg.wait_for_function(fini)
    pg.evaluate("""() => { const d = new DataTransfer(); for (const n of ['a.mp3', 'b.mp3']) d.items.add(new File(['x'], n));
        window.dispatchEvent(new DragEvent('drop', { dataTransfer: d, bubbles: true, cancelable: true })); }""")
    pg.locator("#file-input").set_input_files(fichiers[:1])
    assert "3" in ligne.inner_text(), "le compteur ignore le fichier ajouté : " + ligne.inner_text()
    pg.locator("#file-queue-stop").click()
    arrete = pg.locator("#file-queue").get_attribute("data-stopped")
    pg.wait_for_function("(m) => document.querySelector('#file-queue p').textContent.includes(m)", arg=arrete, timeout=20000)
    assert recus == ["a.mp3"], recus
    # Un seul fichier : pas de ligne de file d'attente
    attente["s"] = 0
    pg.wait_for_function(fini)
    pg.locator("#file-input").set_input_files(fichiers[3:])
    pg.wait_for_function("document.querySelector('#btn-transcribe').disabled")
    assert pg.locator("#file-queue").is_hidden(), "ligne de file d'attente affichée pour un seul fichier"
    pg.wait_for_function(fini)


def controler(pg, base: str, chemin: str, largeur: int) -> None:
    erreurs = []
    pg.on("pageerror", lambda e: erreurs.append(str(e)))
    pg.goto(base + chemin, wait_until="load")
    # Premier lancement sans clé : les réglages s'ouvrent et le champ de clé est utilisable
    pg.wait_for_selector("#settings.open", timeout=10000)
    cle = pg.locator("#groq-key")
    cle.wait_for(state="visible", timeout=5000)
    cle.fill("gsk_essai")
    assert cle.input_value() == "gsk_essai", "champ de clé non modifiable"
    assert pg.locator("#groq-key-save").is_visible(), "bouton Enregistrer invisible"
    assert pg.locator("#model-hint").is_visible(), "aide du modèle invisible"
    # Le réglage du modèle parle de la clé Groq (sans clé, c'est lui qui fait tout le travail)
    assert "Groq" in pg.locator('[data-i18n="set.model"]').inner_text(), "libellé du modèle trompeur"
    # Nouvelle version annoncée dans le pied de page
    pg.locator("#desktop-update").wait_for(state="visible", timeout=5000)
    assert "9.9.9" in pg.locator("#desktop-update").inner_text()
    # Fichier de l'ordinateur : le bouton est là et un fichier sans audio donne un message clair
    assert pg.locator("#btn-file").is_visible(), "bouton Ouvrir un fichier invisible"
    pg.locator("#file-input").set_input_files({"name": "note.txt", "mimeType": "text/plain", "buffer": b"pas un son"})
    pg.locator("#omni-error").wait_for(state="visible", timeout=20000)
    assert "MP3" in pg.locator("#omni-error").inner_text(), pg.locator("#omni-error").inner_text()
    pg.wait_for_function("!document.querySelector('#btn-transcribe').disabled")
    # Exemple : le texte et les exports s'affichent
    pg.locator('[data-sample="youtube"]').click()
    pg.wait_for_selector("#sheet .reading .line", timeout=15000)
    assert pg.locator(".oss-line a").is_visible(), "lien vers le code source invisible"
    # Partage de l'outil : des liens vers le site, rien de la transcription
    assert pg.locator("#share-row").is_visible(), "partage invisible"
    for reseau in ("wa", "tg"):
        lien = pg.locator(f'[data-share="{reseau}"]').get_attribute("href")
        assert f"via%3D{reseau}" in lien and "transcription.page" in lien, lien
    pg.locator("#btn-export").click()
    pg.locator('#export-menu [role="menuitem"]').first.wait_for(state="visible", timeout=5000)
    # Word : archive saine qui contient le texte affiché
    with pg.expect_download() as d:
        pg.locator('#export-menu [data-format="docx"]').click()
    with zipfile.ZipFile(d.value.path()) as z:
        assert z.testzip() is None
        corps = z.read("word/document.xml").decode("utf-8")
    mot = max(pg.locator("#sheet .reading").inner_text().split(), key=len)
    assert mot in corps, f"« {mot} » absent du document Word"
    # Barre sous le texte, sans clé : le message dit qu'il faut une clé Groq
    pg.locator('[data-quick="summary"]').click()
    pg.wait_for_function("document.querySelector('#ai-loading').hidden && document.querySelector('#ai-body').textContent", timeout=20000)
    assert "Groq" in pg.locator("#ai-body").inner_text(), pg.locator("#ai-body").inner_text()
    controler_lecteur(pg, base)
    controler_file(pg, base)
    debord = pg.evaluate("document.documentElement.scrollWidth - innerWidth")
    assert debord <= 0, f"débordement horizontal de {debord}px"
    assert not erreurs, f"erreurs JavaScript : {erreurs}"


def main() -> None:
    port = port_libre()
    base = f"http://127.0.0.1:{port}"
    profil = tempfile.mkdtemp(prefix="tp-test-")
    env = {**os.environ, "TP_PORT": str(port), "TP_BROWSER": "1", "BROWSER": "true", "APPDATA": profil,
           "XDG_CONFIG_HOME": profil, "TP_NO_UPDATE_CHECK": "1"}
    env.pop("GROQ_API_KEY", None)
    proc = subprocess.Popen([sys.executable, os.path.join(RACINE, "app", "main.py"), "--browser"], env=env)
    echecs = 0
    try:
        attendre(base + "/api/health", proc)
        with sync_playwright() as p:
            nav = p.chromium.launch(channel=CANAL)
            for chemin in ("/", "/en/", "/ar/"):
                for largeur in (390, 1280):
                    ctx = nav.new_context(viewport={"width": largeur, "height": 800}, reduced_motion="reduce")
                    ctx.route("**/api/desktop/update", lambda r: r.fulfill(
                        json={"update": True, "version": "9.9.9", "url": "https://example.com"}))
                    try:
                        controler(ctx.new_page(), base, chemin, largeur)
                        print(f"ok      {chemin} {largeur}px")
                    except Exception as e:
                        echecs += 1
                        print(f"ÉCHEC   {chemin} {largeur}px : {e}")
                    ctx.close()
            nav.close()
    finally:
        proc.kill()
    sys.exit(1 if echecs else 0)


if __name__ == "__main__":
    main()
