"""Messages d'erreur : chaque échec connu donne le bon code, traduit dans les trois langues. Sans réseau. python tests/erreurs.py"""
import os
import re
import sys

APP = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "app")
sys.path.insert(0, APP)
import server  # noqa: E402
from yt_dlp.utils import DownloadError  # noqa: E402

CAS = [
    (DownloadError("[youtube] x: Sign in to confirm your age. This video may be inappropriate for some users."), "age_restricted"),
    (DownloadError("[youtube] x: Sign in to confirm you're not a bot"), "blocked"),
    (DownloadError("[Instagram] x: No video formats found!"), "no_video"),
    (DownloadError("[Instagram] x: There is no video in this post"), "no_video"),
    (DownloadError("[Instagram] x: You have exceeded the rate-limit for accessing posts anonymously."), "blocked"),
    (DownloadError("[facebook] x: Connection to www.facebook.com timed out."), "platform_timeout"),
    (DownloadError("[youtube] x: This video is unavailable"), "unavailable"),
    (DownloadError("Unsupported URL: https://www.tiktok.com/?_r=1"), "unavailable"),
    (DownloadError("unable to download video data: HTTP Error 403: Forbidden"), "blocked"),
    (RuntimeError("Groq: HTTP Error 403: Forbidden"), "failed"),  # la clé, pas la plateforme
    (TimeoutError("The read operation timed out"), "failed"),  # Groq ou modèle, pas la plateforme
]
with open(os.path.join(APP, "web", "js", "i18n-dict.js"), encoding="utf-8") as f:
    dico = f.read()
for exc, attendu in CAS:
    code = server.map_error(exc, "test")["code"]
    assert code == attendu, (str(exc), code, attendu)
    assert len(re.findall(rf'"err\.{code}"', dico)) == 3, f"err.{code} absent d'une langue"
print(f"ok      erreurs : {len(CAS)} cas")
