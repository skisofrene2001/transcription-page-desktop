"""
server.py
Serveur local de l'application de bureau : la meme API que transcription.page, pour un seul
utilisateur, sans limites, statistiques ni journal. Ecoute uniquement sur 127.0.0.1.
"""

import os
import re
import secrets
import tempfile
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from typing import List, Optional
from urllib.parse import urlparse

import requests
from fastapi import FastAPI, HTTPException, Request
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import JSONResponse, Response
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

import paths
import settings
import transcription_engine as engine
from transcription_engine import (
    LiveError, detect_platform, extraire_lien, transcribe_video_universal, translate_transcript, youtube_languages,
    TranslationUnavailable, ai_action, AI_ACTIONS, AIUnavailable, AITooLong, TRANSLATE_TARGETS,
    VideoTooLongError, WhisperTooLongError, SAMPLE_DEMOS, localized_sample, _HAS_WHISPER,
)

VERSION = paths.VERSION
PORT = int(os.environ.get("TP_PORT") or 47821)
# Aucune limite de service : seulement des garde-fous (le Whisper local est lent sur une longue video)
MAX_DURATION = 6 * 3600
MAX_WHISPER = 6 * 3600

# La cle vient des reglages de l'utilisateur (jamais d'un fichier du projet)
engine.groq_api_key = settings.groq_key

# Mode navigateur : l'application s'arrete quand plus aucune page ne donne signe de vie
last_ping = {"t": 0.0}

app = FastAPI(title="transcription.page desktop", docs_url=None, redoc_url=None, openapi_url=None)

ALLOWED_HOSTS_HDR = {f"127.0.0.1:{PORT}", f"localhost:{PORT}"}


@app.middleware("http")
async def local_only(request: Request, call_next):
    # Contre le "DNS rebinding" et les sites web qui viseraient ce serveur local
    if (request.headers.get("host") or "").lower() not in ALLOWED_HOSTS_HDR:
        return JSONResponse({"detail": {"code": "forbidden", "message": "Forbidden"}}, status_code=403)
    origin = request.headers.get("origin")
    if origin and urlparse(origin).netloc.lower() not in ALLOWED_HOSTS_HDR:
        return JSONResponse({"detail": {"code": "forbidden", "message": "Forbidden"}}, status_code=403)
    response = await call_next(request)
    response.headers.setdefault("X-Content-Type-Options", "nosniff")
    response.headers["Cache-Control"] = "no-store"
    return response


def api_error(status: int, code: str, message: str):
    raise HTTPException(status_code=status, detail={"code": code, "message": message})


@app.exception_handler(HTTPException)
async def http_error_handler(request: Request, exc: HTTPException):
    detail = exc.detail if isinstance(exc.detail, dict) else {"code": "error", "message": str(exc.detail)}
    return JSONResponse(status_code=exc.status_code, content={"detail": detail})


# =====================================================================
# Validation des liens
# =====================================================================
ALLOWED_HOSTS = {
    "youtube.com", "www.youtube.com", "m.youtube.com", "music.youtube.com", "youtu.be",
    "instagram.com", "www.instagram.com", "m.instagram.com",
    "tiktok.com", "www.tiktok.com", "m.tiktok.com", "vm.tiktok.com", "vt.tiktok.com",
    "facebook.com", "www.facebook.com", "m.facebook.com", "web.facebook.com", "fb.watch",
}
ALLOWED_TYPES = {"video", "short", "reel", "short_link"}


def validate_video_url(raw: str) -> tuple:
    if len(raw or "") > 5000:
        api_error(400, "invalid_url", "Lien vide ou trop long.")
    url = extraire_lien(raw)
    if not url or len(url) > 500:
        api_error(400, "invalid_url", "Lien vide ou trop long.")
    if "://" not in url:
        url = "https://" + url
    try:
        parsed = urlparse(url)
    except Exception:
        api_error(400, "invalid_url", "Lien illisible.")
    host = (parsed.hostname or "").lower()
    if parsed.scheme not in ("http", "https") or host not in ALLOWED_HOSTS or parsed.username or parsed.port:
        api_error(400, "unsupported", "Seuls les liens YouTube, Instagram, TikTok et Facebook sont acceptés.")
    detected = detect_platform(url)
    if detected.get("platform") not in ("youtube", "instagram", "tiktok", "facebook") or detected.get("type") not in ALLOWED_TYPES:
        api_error(400, "unsupported", "Collez le lien d'une vidéo précise (pas d'une chaîne, d'un profil ou d'un direct en cours).")
    clean_url = detected["normalized_url"]          # sans ?igsh=, ?_t=... : suivi
    return clean_url, detected


# =====================================================================
# Taches (en memoire)
# =====================================================================
JOB_KEEP_SECONDS = 30 * 60
_jobs: dict = {}
_jobs_lock = threading.Lock()
_executor = ThreadPoolExecutor(max_workers=2, thread_name_prefix="transcription")
_light_executor = ThreadPoolExecutor(max_workers=3, thread_name_prefix="ia")


def _err(status: int, code: str, message: str) -> dict:
    return {"status": status, "code": code, "message": message}


def _hm(seconds: int) -> str:
    m = int(seconds) // 60
    return f"{m // 60} h {m % 60:02d}" if m >= 60 else f"{m} min"


def map_error(e: Exception, platform: str) -> dict:
    if isinstance(e, WhisperTooLongError):
        return _err(413, "too_long_whisper", f"Vidéo trop longue pour la reconnaissance vocale ({_hm(e.duration)}).")
    if isinstance(e, LiveError):
        return _err(400, "unsupported", "Ce direct n'est pas terminé. Réessayez après la fin.")
    if isinstance(e, VideoTooLongError):
        return _err(413, "too_long", f"Vidéo trop longue ({_hm(e.duration)}). Maximum : {_hm(e.limit)}.")
    if isinstance(e, HTTPException) and isinstance(e.detail, dict):
        return _err(e.status_code, e.detail.get("code", "error"), e.detail.get("message", ""))
    msg = str(e)
    print(f"[!] Erreur de transcription ({platform}): {msg[:500]}")
    low = msg.lower()
    if "live event will begin" in low or "premieres in" in low:
        return _err(400, "unsupported", "Ce direct n'est pas terminé. Réessayez après la fin.")
    # Facebook et YouTube réservent ces vidéos aux comptes connectés : réessayer ne sert à rien
    if "age-restricted" in low or "confirm your age" in low:
        return _err(403, "age_restricted", "Vidéo réservée aux adultes : la plateforme exige une connexion.")
    if "no video formats found" in low or "there is no video in this post" in low:
        return _err(422, "no_video", "Cette publication ne contient pas de vidéo lisible.")
    if "no video found" in low:
        return _err(404, "unavailable", "Vidéo privée, supprimée ou introuvable.")
    # Seulement yt-dlp : un délai dépassé chez Groq ou au téléchargement du modèle ne vient pas de la plateforme
    if type(e).__name__ == "DownloadError" and ("timed out" in low or "connection reset" in low):
        return _err(502, "platform_timeout", "La plateforme n'a pas répondu à temps.")
    # Après les reprises de _telecharger : lien TikTok court renvoyé vers l'accueil, ou fichier refusé par la plateforme
    if type(e).__name__ == "DownloadError" and "unsupported url: https://www.tiktok.com/?" in low:
        return _err(404, "unavailable", "Vidéo privée, supprimée ou introuvable.")
    if type(e).__name__ == "DownloadError" and "http error 403" in low:
        return _err(502, "blocked", "La plateforme bloque temporairement l'accès à cette vidéo.")
    if "empty media response" in low or "inappropriate" in low:
        return _err(404, "unavailable", "Vidéo privée, supprimée ou introuvable.")
    if any(k in low for k in ("sign in", "not a bot", "429", "too many requests", "login required", "rate-limit")):
        return _err(502, "blocked", "La plateforme bloque temporairement l'accès à cette vidéo.")
    if any(k in low for k in ("private", "unavailable", "removed", "not available", "404")):
        return _err(404, "unavailable", "Vidéo privée, supprimée ou introuvable.")
    return _err(500, "failed", "La transcription a échoué.")


def _purge_jobs():
    now = time.time()
    with _jobs_lock:
        for jid in [j for j, job in _jobs.items()
                    if job["status"] in ("done", "error") and now - (job["finished"] or now) > JOB_KEEP_SECONDS]:
            _jobs.pop(jid, None)


def _active(kind: str) -> list:
    return [j for j in _jobs.values() if j["status"] in ("queued", "running") and j["kind"] == kind]


def _new_job(kind: str, platform: str) -> dict:
    now = time.time()
    job = {"id": secrets.token_urlsafe(16), "kind": kind, "platform": platform, "status": "queued",
           "stage": "queued", "progress": None, "duration": None, "created": now, "started": None,
           "finished": None, "result": None, "error": None}
    with _jobs_lock:
        _jobs[job["id"]] = job
    return job


def _run_job(job: dict, work):
    def on_progress(stage, fraction=None, **info):
        job["stage"] = stage
        if fraction is not None:
            job["progress"] = round(float(fraction), 3)
        if info.get("duration"):
            job["duration"] = int(info["duration"])

    job.update(status="running", started=time.time(), stage="analyse")
    try:
        result = work(on_progress)
        result.pop("_measure", None)
        result.pop("_steps", None)
        groq_error = result.pop("_groq_error", None)
        if groq_error:
            print(f"[!] Groq refusé, autre source utilisée : {str(groq_error)[:300]}")
        if job["kind"] == "transcribe" and not (result.get("transcript") or "").strip():
            job.update(status="error", error=_err(422, "no_speech", "Aucune parole détectée dans cette vidéo."))
        else:
            job.update(status="done", result=result, progress=1.0, stage="format")
    except TranslationUnavailable as e:
        print(f"[!] Traduction impossible : {e}")
        job.update(status="error", error=_err(503, "translate_unavailable",
                                              "Traduction indisponible : ajoutez une clé Groq dans les réglages."))
    except AITooLong:
        job.update(status="error", error=_err(413, "text_too_long", "Texte trop long pour cet outil."))
    except AIUnavailable as e:
        print(f"[!] Outil IA impossible : {e}")
        job.update(status="error", error=_err(503, "ai_unavailable",
                                              "Assistant IA indisponible : ajoutez une clé Groq dans les réglages."))
    except Exception as e:
        job.update(status="error", error=map_error(e, job["platform"]))
    finally:
        job["finished"] = time.time()


# =====================================================================
# API
# =====================================================================
@app.get("/api/health")
async def health_check():
    return {"status": "online", "service": "transcription.page-desktop", "version": VERSION,
            "whisper_ready": _HAS_WHISPER, "groq": bool(settings.groq_key()),
            "max_video_minutes": MAX_DURATION // 60, "max_whisper_minutes": MAX_WHISPER // 60,
            "supported_platforms": ["youtube", "instagram", "tiktok", "facebook"]}


@app.get("/api/sample/{platform}")
async def get_sample(platform: str, lang: str = "fr"):
    platform = platform.lower()
    if platform not in SAMPLE_DEMOS:
        api_error(404, "not_found", "Exemple introuvable.")
    return localized_sample(platform, (lang or "fr")[:2].lower())


class TranscribeRequest(BaseModel):
    url: str
    language: Optional[str] = "auto"
    translate: Optional[bool] = False
    engine: Optional[str] = "auto"
    model: Optional[str] = "base"
    background: Optional[bool] = True


LANG_RE = re.compile(r"^(auto|[a-z]{2,3}(-[A-Za-z0-9]{2,8})?)$")
ENGINES = {"auto", "whisper", "api"}
MODELS = {"tiny", "base", "small"}


@app.post("/api/transcribe")
async def transcribe(req: TranscribeRequest):
    url, detected = validate_video_url(req.url)
    language = req.language if LANG_RE.match(req.language or "") else "auto"
    eng = req.engine if req.engine in ENGINES else "auto"
    model = req.model if req.model in MODELS else "base"
    _purge_jobs()
    with _jobs_lock:
        if _active("transcribe"):
            api_error(429, "already_running", "Une transcription est déjà en cours. Attendez qu'elle se termine.")
    job = _new_job("transcribe", detected.get("platform"))
    params = dict(url=url, language=language, translate=bool(req.translate), engine=eng, model_name=model,
                  max_duration=MAX_DURATION, max_whisper_duration=MAX_WHISPER)
    _executor.submit(_run_job, job, lambda progress: transcribe_video_universal(on_progress=progress, **params))
    return JSONResponse(status_code=202, content={"job_id": job["id"], "status": "queued"})


MAX_FILE = 8 * 1024 ** 3


def _transcribe_file(path: str, name: str, language: str, model: str, progress) -> dict:
    """Fichier de l'utilisateur : meme reconnaissance vocale et meme resultat que pour un lien."""
    t0 = time.time()
    info = {"max_whisper": MAX_WHISPER}
    try:
        text, segments = engine.transcribe_with_whisper("", language=language, model_name=model, on_progress=progress,
                                                        info=info, local_file=path)
    except RuntimeError as e:
        if "ffmpeg" in str(e):
            api_error(415, "bad_file", "Ce fichier ne contient pas d'audio lisible.")
        raise
    progress("format")
    fields = engine.build_text_fields(text, segments)
    seconds = info.get("audio_s") or 0
    fields["stats"].update(wpm=round(fields["stats"]["word_count"] / seconds * 60) if seconds else 0,
                           processing_time_seconds=round(time.time() - t0, 2), method="whisper")
    return {"status": "success", "platform": "file", "language": info.get("lang"), "language_requested": language,
            "variety": info.get("variety"), "partial": info.get("partial"), "engine": "whisper", "model": model,
            "metadata": {"title": os.path.splitext(name)[0], "author": "", "platform": "file", "duration": seconds,
                         "duration_formatted": engine.format_seconds(seconds)}, **fields}


@app.post("/api/desktop/file")
async def transcribe_file(request: Request, name: str = "", language: str = "auto", model: str = "base"):
    """Le fichier est copie dans un dossier temporaire de cet ordinateur, puis efface."""
    name = re.sub(r"[\x00-\x1f]", "", re.split(r"[\\/]", name)[-1])[:200] or "audio"
    language = language if LANG_RE.match(language) else "auto"
    model = model if model in MODELS else "base"
    _purge_jobs()
    with _jobs_lock:
        if _active("transcribe"):
            api_error(429, "already_running", "Une transcription est déjà en cours. Attendez qu'elle se termine.")
    fd, path = tempfile.mkstemp(prefix="tp-fichier-")
    try:
        size = 0
        with os.fdopen(fd, "wb") as f:
            async for chunk in request.stream():
                size += len(chunk)
                if size > MAX_FILE:
                    api_error(413, "bad_file", "Fichier trop volumineux.")
                await run_in_threadpool(f.write, chunk)
        if not size:
            api_error(400, "bad_file", "Fichier vide.")
    except BaseException:
        os.unlink(path)
        raise

    def work():
        try:
            _run_job(job, lambda progress: _transcribe_file(path, name, language, model, progress))
        finally:
            try:
                os.unlink(path)
            except OSError:
                pass

    job = _new_job("transcribe", "file")
    _executor.submit(work)
    return JSONResponse(status_code=202, content={"job_id": job["id"], "status": "queued"})


_lang_cache: dict = {}


@app.get("/api/languages")
async def video_languages(url: str):
    clean_url, detected = validate_video_url(url)
    if detected["platform"] != "youtube":
        return {"platform": detected["platform"], "original": None, "tracks": []}
    vid = detected["id"]
    hit = _lang_cache.get(vid)
    if hit and time.time() - hit[0] < 1800:
        return hit[1]
    try:
        data = await run_in_threadpool(youtube_languages, vid)
    except Exception:
        data = {"original": None, "tracks": []}
    data = {"platform": "youtube", **data}
    _lang_cache[vid] = (time.time(), data)
    return data


class Segment(BaseModel):
    start: float = 0
    end: Optional[float] = None
    duration: Optional[float] = None
    text: str = ""


class TranslateRequest(BaseModel):
    segments: List[Segment]
    target: str
    background: Optional[bool] = True


MAX_TEXT_CHARS = 400_000


def _segments(raw: list, limit: int) -> list:
    segs = [s.model_dump() for s in raw]
    segs = [s for s in segs if (s.get("text") or "").strip()]
    if not segs or len(segs) > limit:
        api_error(400, "bad_request", "Rien à traiter.")
    if sum(len(s["text"]) for s in segs) > MAX_TEXT_CHARS:
        api_error(413, "text_too_long", "Texte trop long.")
    return segs


@app.post("/api/translate")
async def translate(req: TranslateRequest):
    if req.target not in TRANSLATE_TARGETS:
        api_error(400, "bad_language", "Langue de traduction non prise en charge.")
    segments = _segments(req.segments, 12000)
    _purge_jobs()
    job = _new_job("translate", "translate")
    _light_executor.submit(_run_job, job, lambda progress: translate_transcript(segments, req.target, progress))
    return JSONResponse(status_code=202, content={"job_id": job["id"], "status": "queued"})


class Exchange(BaseModel):
    q: str = ""
    a: str = ""


class AIRequest(BaseModel):
    segments: List[Segment]
    action: str
    lang: str = "fr"
    title: Optional[str] = ""
    question: Optional[str] = ""
    history: Optional[List[Exchange]] = None    # échanges précédents, gardés par la page
    notes: Optional[str] = ""                   # lecture déjà faite d'une longue vidéo


@app.post("/api/ai")
async def ai_tool(req: AIRequest):
    if req.action not in AI_ACTIONS:
        api_error(400, "bad_request", "Outil inconnu.")
    if req.lang not in TRANSLATE_TARGETS:
        api_error(400, "bad_language", "Langue non prise en charge.")
    question = (req.question or "").strip()[:500]
    if req.action == "ask" and len(question) < 3:
        api_error(400, "bad_request", "Posez une question.")
    segments = _segments(req.segments, 16000)
    title = (req.title or "")[:200]
    history = [{"q": h.q, "a": h.a} for h in (req.history or [])[-3:]]
    notes = (req.notes or "")[:20_000]
    _purge_jobs()
    job = _new_job("ai", "ai")
    _light_executor.submit(_run_job, job, lambda progress: ai_action(
        segments, req.action, req.lang, title, question, progress, history, notes))
    return JSONResponse(status_code=202, content={"job_id": job["id"], "status": "queued"})


@app.get("/api/job/{job_id}")
async def job_status(job_id: str):
    with _jobs_lock:
        job = _jobs.get(job_id)
        if not job:
            api_error(404, "job_not_found", "Cette tâche a expiré. Relancez-la.")
        if job["status"] == "queued":
            return {"status": "queued", "position": 1}
        if job["status"] == "running":
            return {"status": "running", "stage": job["stage"], "progress": job["progress"],
                    "duration": job["duration"], "elapsed": int(time.time() - (job["started"] or time.time()))}
        if job["status"] == "done":
            return {"status": "done", "result": job["result"]}
        e = job["error"] or _err(500, "failed", "La transcription a échoué.")
    api_error(e["status"], e["code"], e["message"])


# =====================================================================
# Propre a l'application de bureau
# =====================================================================
class KeyRequest(BaseModel):
    key: str = ""


def _check_groq_key(key: str) -> Optional[bool]:
    """True : acceptee, False : refusee, None : verification impossible (hors ligne)."""
    try:
        r = requests.get("https://api.groq.com/openai/v1/models",
                         headers={"Authorization": f"Bearer {key}"}, timeout=15)
    except requests.RequestException:
        return None
    if r.status_code == 200:
        return True
    if r.status_code in (401, 403):
        return False
    return None


@app.get("/api/desktop/settings")
async def get_settings():
    key = settings.groq_key()
    return {"groq": bool(key), "groq_hint": (key[:4] + "…" + key[-4:]) if len(key) > 12 else "",
            "version": VERSION}


@app.post("/api/desktop/settings")
async def set_settings(req: KeyRequest):
    key = re.sub(r"\s+", "", req.key or "")
    if key:
        if len(key) > 200 or not re.fullmatch(r"[A-Za-z0-9_\-]+", key):
            api_error(400, "bad_key", "Clé invalide.")
        if await run_in_threadpool(_check_groq_key, key) is False:
            api_error(400, "bad_key", "Clé refusée par Groq.")
    settings.set_groq_key(key)
    return await get_settings()


RELEASES = "https://github.com/skisofrene2001/transcription-page-desktop/releases"
_update = {"checked": 0.0, "latest": ""}


def _ver(v: str) -> tuple:
    m = re.fullmatch(r"v?(\d+)\.(\d+)\.(\d+)", (v or "").strip())
    return tuple(int(x) for x in m.groups()) if m else ()


def _latest_version() -> str:
    """Derniere version publiee. Seule la page publique de GitHub est lue : rien n'est envoye sur l'utilisateur."""
    now = time.time()
    if now - _update["checked"] > 6 * 3600:
        _update["checked"] = now
        try:
            r = requests.head(RELEASES + "/latest", allow_redirects=False, timeout=8)
            _update["latest"] = (r.headers.get("location") or "").rsplit("/", 1)[-1]
        except requests.RequestException:
            pass
    return _update["latest"]


@app.get("/api/desktop/update")
async def update_available():
    if os.environ.get("TP_NO_UPDATE_CHECK") == "1" or not _ver(VERSION):
        return {"update": False}
    latest = _ver(await run_in_threadpool(_latest_version))
    if latest and latest > _ver(VERSION):
        v = ".".join(map(str, latest))
        return {"update": True, "version": v, "url": f"{RELEASES}/tag/v{v}"}
    return {"update": False}


@app.post("/api/desktop/ping")
async def ping():
    last_ping["t"] = time.time()
    return {"ok": True}


@app.get("/config.js")
async def config_js():
    js = ('window.TP_CONFIG = {"gaId": "", "apiBase": "", "env": "desktop", '
          f'"maxMinutes": {MAX_DURATION // 60}, "maxWhisperMinutes": {MAX_WHISPER // 60}, "version": "{VERSION}"}};\n')
    return Response(js, media_type="application/javascript")


app.mount("/", StaticFiles(directory=paths.WEB_DIR, html=True), name="web")
