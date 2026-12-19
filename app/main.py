"""
transcription.page — application de bureau.
Lance le serveur local (127.0.0.1) puis ouvre l'outil dans sa propre fenetre
(ou dans le navigateur si la fenetre integree n'est pas disponible, ou avec --browser).
"""

import base64
import json
import multiprocessing
import os
import socket
import sys
import threading
import time
import urllib.request
import webbrowser

import paths
import settings

LOG_FILE = os.path.join(settings.config_dir(), "app.log")


def setup_output() -> None:
    """Sans console (application fenetree), la sortie va dans un journal."""
    if sys.stdout is None or sys.stderr is None or getattr(sys, "frozen", False):
        try:
            if os.path.isfile(LOG_FILE) and os.path.getsize(LOG_FILE) > 2_000_000:
                os.replace(LOG_FILE, LOG_FILE + ".old")
            log = open(LOG_FILE, "a", encoding="utf-8", buffering=1)
        except OSError:
            log = open(os.devnull, "w")
        sys.stdout = sys.stderr = log
    print(f"\n=== transcription.page {paths.VERSION} — {time.strftime('%Y-%m-%d %H:%M:%S')} ===")


def port_in_use(port: int) -> bool:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.settimeout(0.5)
        return s.connect_ex(("127.0.0.1", port)) == 0


def already_running(url: str) -> bool:
    """L'application est deja ouverte : on remet sa fenetre au premier plan (ou on rouvre la page)."""
    try:
        with urllib.request.urlopen(url + "api/health", timeout=3) as r:
            if json.load(r).get("service") != "transcription.page-desktop":
                return False
    except Exception:
        return False
    if sys.platform == "win32":
        import ctypes
        user32 = ctypes.windll.user32
        hwnd = user32.FindWindowW(None, "transcription.page")
        if hwnd:
            user32.ShowWindow(hwnd, 9)          # SW_RESTORE
            user32.SetForegroundWindow(hwnd)
            return True
    webbrowser.open(url)
    return True


def start_server(port: int):
    import uvicorn
    import server
    config = uvicorn.Config(server.app, host="127.0.0.1", port=port, log_config=None,
                            log_level="warning", access_log=False)
    srv = uvicorn.Server(config)
    threading.Thread(target=srv.run, daemon=True, name="serveur").start()
    for _ in range(300):
        if srv.started:
            return srv
        time.sleep(0.05)
    raise RuntimeError("Le serveur local n'a pas demarre.")


class Api:
    """Fonctions appelees par la page (window.pywebview.api) dans la fenetre integree."""

    def __init__(self):
        self._window = None

    def save_file(self, name: str, data_b64: str) -> bool:
        import webview
        name = os.path.basename(str(name or "transcription.txt")) or "transcription.txt"
        res = self._window.create_file_dialog(webview.FileDialog.SAVE, directory=os.path.expanduser("~"),
                                             save_filename=name)
        if not res:
            return False
        path = res if isinstance(res, str) else res[0]
        with open(path, "wb") as f:
            f.write(base64.b64decode(data_b64))
        return True

    def open_url(self, url: str) -> bool:
        url = str(url or "")
        if url.startswith(("https://", "http://")):
            webbrowser.open(url)
            return True
        return False


def run_window(url: str) -> bool:
    try:
        import webview
    except Exception as e:
        print(f"[!] Fenetre integree indisponible : {e}")
        return False
    api = Api()
    try:
        webview.settings["OPEN_EXTERNAL_LINKS_IN_BROWSER"] = True
        webview.settings["ALLOW_DOWNLOADS"] = True
        window = webview.create_window("transcription.page", url, width=1280, height=880, min_size=(420, 560),
                                       js_api=api, background_color="#080C26", text_select=True)
        api._window = window
        storage = os.path.join(settings.config_dir(), "webview")
        webview.start(private_mode=False, storage_path=storage)
        return True
    except Exception as e:
        print(f"[!] Fenetre integree impossible : {e}")
        return False


def run_browser(url: str) -> None:
    """La page envoie un signe de vie toutes les 15 s ; sans nouvelles, l'application s'arrete."""
    import server
    webbrowser.open(url)
    print(f"Ouvert dans le navigateur : {url}")
    start = time.time()
    while True:
        time.sleep(5)
        last = server.last_ping["t"]
        busy = any(j["status"] in ("queued", "running") for j in list(server._jobs.values()))
        if busy:
            continue
        if last and time.time() - last > 90:
            return
        if not last and time.time() - start > 600:
            return


def main():
    multiprocessing.freeze_support()
    setup_output()
    paths.expose_binaries()
    paths.rendre_bibliotheques()
    paths.certificats()
    port = int(os.environ.get("TP_PORT") or 47821)
    os.environ["TP_PORT"] = str(port)
    url = f"http://127.0.0.1:{port}/"
    lang = (os.environ.get("TP_LANG") or "").lower()
    if port_in_use(port):
        if already_running(url):
            return
        print(f"[!] Le port {port} est deja utilise par un autre programme (variable TP_PORT pour en changer).")
        sys.exit(1)
    start_server(port)
    page = url + (f"{lang}/" if lang in ("en", "ar") else "")
    browser = "--browser" in sys.argv or os.environ.get("TP_BROWSER") == "1" or sys.platform.startswith("linux")
    if browser or not run_window(page):
        run_browser(page)
    os._exit(0)


if __name__ == "__main__":
    main()
