"""Contrôle de l'interface dans un vrai navigateur, sans réseau ni clé.

    pip install playwright && playwright install chromium
    python tests/interface.py            # ou --canal msedge / chrome pour un navigateur déjà installé
"""
import os
import socket
import subprocess
import sys
import tempfile
import time
import urllib.request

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
    pg.locator("#btn-export").click()
    pg.locator('#export-menu [role="menuitem"]').first.wait_for(state="visible", timeout=5000)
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
