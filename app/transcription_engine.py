"""
transcription_engine.py
Moteur de transcription unifie pour YouTube, Instagram, TikTok et Facebook.
Inspire des modules specialises existants dans le workspace, avec integration
de yt-dlp, youtube-transcript-api et faster-whisper.
"""

import os
import copy
import re
import sys
import time
import html
import json
import tempfile
import subprocess
from typing import Dict, Any, List, Optional, Tuple

import yt_dlp
from youtube_transcript_api import (
    YouTubeTranscriptApi,
    TranscriptsDisabled,
    NoTranscriptFound,
)

def _expose_deno() -> None:
    """yt-dlp a besoin d'un moteur JavaScript (deno) pour YouTube : on l'ajoute au PATH s'il
    est installe (winget) mais absent du PATH de ce processus (serveur lance avant l'installation)."""
    import shutil
    if shutil.which('deno'):
        return
    for folder in (os.path.join(os.environ.get('LOCALAPPDATA', ''), 'Microsoft', 'WinGet', 'Links'),
                   os.path.join(os.path.expanduser('~'), '.deno', 'bin')):
        if os.path.isfile(os.path.join(folder, 'deno.exe')):
            os.environ['PATH'] = folder + os.pathsep + os.environ.get('PATH', '')
            return


_expose_deno()

try:
    from faster_whisper import WhisperModel
    _HAS_WHISPER = True
except ImportError:
    _HAS_WHISPER = False

# Cache pour les modeles Whisper
_WHISPER_MODELS = {}

def get_whisper_model(model_name: str = 'base'):
    """Recupere ou charge en memoire le modele Whisper demande."""
    if not _HAS_WHISPER:
        raise RuntimeError("faster-whisper n'est pas installe.")
    if model_name not in _WHISPER_MODELS:
        # compute_type 'float32' ou 'int8' selon CPU
        _WHISPER_MODELS[model_name] = WhisperModel(model_name, device='cpu', compute_type='int8')
    return _WHISPER_MODELS[model_name]


# Groq : Whisper large-v3 heberge, gratuit (8 h d'audio par jour) et bien plus fidele que les
# modeles locaux, surtout pour l'arabe et les dialectes. Cle : variable GROQ_API_KEY ou fichier
# groq-key.txt a la racine du projet. Sans cle, ou en cas d'erreur / quota epuise : Whisper local.
GROQ_API = 'https://api.groq.com/openai/v1/audio/'
GROQ_MODEL = 'whisper-large-v3'
# Quota journalier du plan gratuit compte par modele (100 requetes chacun, releve le 2026-12-19) : large-v3
# epuise, le turbo prend la suite, bien avant le Whisper local. Il ne sait pas traduire.
GROQ_BACKUP = 'whisper-large-v3-turbo'
_groq_paused: Dict[str, float] = {}  # modele -> heure de retour annoncee par Groq
GROQ_MAX_BYTES = 24 * 1024 * 1024   # limite du plan gratuit : 25 Mo par fichier
GROQ_WORKERS = 6                    # morceaux d'arabe envoyes en meme temps
GROQ_RPM = 10                       # releve le 2026-12-22 : 10 requetes Whisper par minute ET PAR MODELE
GROQ_RPD = 100                      # requetes par jour et par modele (une toutes les 14 min 24 s est rendue)
GROQ_APPELS_VIDEO = 24              # une seule video en darija n'en prend jamais plus
_groq_times: Dict[str, List[float]] = {}         # modele -> heures des dernieres requetes (60 s glissantes)
_groq_left: Dict[str, Tuple[int, float]] = {}    # modele -> (requetes restantes du jour, heure du releve)
import threading as _threading
_groq_rate_lock = _threading.Lock()


class GroqEpuise(RuntimeError):
    """Tous les modeles Whisper de Groq ont atteint leur quota pour plus d'une minute."""


def _groq_slot(models: List[str]) -> str:
    """Reserve une place dans la limite par minute et renvoie le modele a appeler : le premier de la liste
    s'il est libre, sinon le suivant. Jusqu'au 2026-12-22 le site comptait 20 requetes par minute tous modeles
    confondus au lieu de 10 par modele : les longues videos en darija etaient refusees (429) puis entierement
    refaites par le Whisper local (48 min de video, 23 min d'attente)."""
    while True:
        with _groq_rate_lock:
            now = time.time()
            waits = []
            for model in models:
                pause = _groq_paused.get(model, 0) - now
                if pause > 0:
                    waits.append(pause)
                    continue
                times = _groq_times.setdefault(model, [])
                while times and now - times[0] >= 60:
                    times.pop(0)
                if len(times) < GROQ_RPM:
                    times.append(now)
                    return model
                waits.append(60 - (now - times[0]) + 0.2)
        if min(waits) > 60.5:
            raise GroqEpuise('Groq : quota epuise')
        time.sleep(max(0.2, min(waits)))


def _groq_remaining(model: str) -> int:
    """Requetes encore permises aujourd'hui (estimation : dernier releve + celles rendues depuis)."""
    if _groq_paused.get(model, 0) - time.time() > 60:
        return 0
    left, at = _groq_left.get(model, (GROQ_RPD, 0.0))
    return min(GROQ_RPD, left + int((time.time() - at) * GROQ_RPD / 86400))


def _darija_chunk_s(duration: float) -> int:
    """Duree des morceaux en darija : 30 a 60 s (l'amorce y est mieux suivie). Une longue video passe a des morceaux
    plus longs pour ne pas vider le quota de tous. Mesure du 2026-12-22, 8 min de darija difficile (turbo) : 60 s ou
    160 s, meme part de mots de darija, mais environ 17 % de mots en moins a 160 s."""
    budget = max(6, min(GROQ_APPELS_VIDEO, (_groq_remaining(GROQ_MODEL) + _groq_remaining(GROQ_BACKUP)) // 3))
    short = min(GROQ_CHUNK_MAX_S, max(GROQ_CHUNK_S, int(duration / GROQ_RPM) + 5))
    return min(GROQ_LONG_CHUNK_S, max(short, int(duration / budget) + 5))


# Meilleur son, sinon la video. Mesure du 2026-11-21 : "le son le plus leger" (wa) prend sur
# YouTube un flux HLS 15 fois plus lent (172 s contre 11 s pour 22 min) : ne pas y revenir.
AUDIO_FORMAT = 'ba/b'
# TikTok : le format « audio » est la musique ajoutee au montage, pas le son de la video (mesure du
# 2026-12-19 : 10 mots de la chanson au lieu de 388 mots parles ; 3 videos fausses sur 8). On prend donc la
# video sonore la plus legere, sauf si le son est celui de l'auteur et dure autant que la video.
OPTS_TIKTOK = {'format': 'b[format_id!=download]/b/ba', 'format_sort': ['+size']}


def _son_de_l_auteur(raw_info: Optional[dict]) -> bool:
    i = raw_info or {}
    return bool(i.get('duration') and i.get('channel') and i.get('artists') == [i['channel']]
                and any(f.get('format_id') == 'audio' for f in i.get('formats') or []))


def _duree_media(fichier: str) -> float:
    """Duree du son (s), lue par ffmpeg ; 0 si inconnue."""
    r = subprocess.run(['ffmpeg', '-hide_banner', '-i', fichier], stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
    m = re.search(rb'Duration: (\d+):(\d+):([\d.]+)', r.stderr)
    return int(m[1]) * 3600 + int(m[2]) * 60 + float(m[3]) if m else 0.0

# Amorce en darija : sans elle, large-v3 "traduit" les dialectes en arabe standard
# (ex. "شوف معايا" -> "انظروا إلينا") et deforme les mots francais/anglais melanges.
GROQ_CHUNK_S = 30                   # duree des morceaux envoyes pour l'arabe
GROQ_CHUNK_MAX_S = 60               # au-dela, des mots commencent a manquer (voir _darija_chunk_s)
GROQ_LONG_CHUNK_S = 600             # arabe litteraire et autres dialectes
GROQ_AUTO_S = 300                   # langue inconnue : jusqu'a cette duree, un seul envoi pour tout
GROQ_DARIJA_PROMPT = 'شوف معايا خويا، راني نحكيلك بالدارجة كيفاش نخدمو بلا ما نترجمو.'
# Amorce en arabe litteraire (ponctuation, orthographe soignee) pour les videos en fusha
GROQ_MSA_PROMPT = 'مرحبًا بكم، سنتحدث اليوم عن هذا الموضوع بالتفصيل.'
# Varietes d'arabe : 'darija' (algerien), 'msa' (litteraire), 'other' (autre dialecte)
ARABIC_PROMPTS = {'darija': GROQ_DARIJA_PROMPT, 'msa': GROQ_MSA_PROMPT, 'other': None}


def classify_arabic(text: str) -> Optional[str]:
    """
    Variete d'arabe d'un extrait transcrit : 'darija' (algerien et dialectes voisins),
    'msa' (arabe litteraire : actualites, cours, Coran, discours) ou 'other' (egyptien, levantin,
    golfe...). None si le classement est impossible.
    """
    import requests
    key = groq_api_key()
    text = (text or '').strip()
    if not key or len(text) < 15:
        return None
    system = (
        "You identify the variety of Arabic in a speech transcript excerpt. Answer with JSON only: "
        '{"variety": "darija" | "msa" | "other"}. '
        "darija = Algerian Arabic and closely related North African dialects, often mixed with French words; "
        "markers: راني، واش، كيفاش، بزاف، نتا، ديال، هادي، خويا، دابا، برك، شحال، علاش، مزال، ياسر، "
        "مانيش، ماكانش، كاين، نتاع، درك، بلاصة، صح، يزي، باه، غادي، بصح، توا، برشا، فلوس. "
        "Song lyrics or noisy speech recognition can contain meaningless syllables: ignore them and judge "
        "the meaningful words; Darija markers or French loanwords written in Arabic letters mean darija. "
        "msa = Modern Standard Arabic / fusha (news, lectures, sermons, Quran recitation, formal speech). "
        "other = any other dialect (Egyptian, Levantine, Gulf, Iraqi, Sudanese...). "
        "Judge by vocabulary and grammar; if the speaker clearly uses dialect words, it is not msa."
    )
    for model in ('openai/gpt-oss-120b', 'qwen/qwen3.8-27b'):
        payload = {'model': model, 'temperature': 0, 'response_format': {'type': 'json_object'},
                   'messages': [{'role': 'system', 'content': system},
                                {'role': 'user', 'content': text[:1500]}]}
        if model.startswith('openai/gpt-oss'):
            payload['reasoning_effort'] = 'low'
        try:
            r = requests.post('https://api.groq.com/openai/v1/chat/completions',
                              headers={'Authorization': f'Bearer {key}'}, json=payload, timeout=60)
            if r.status_code != 200:
                continue
            v = str(json.loads(r.json()['choices'][0]['message']['content']).get('variety', '')).lower()
            if v in ARABIC_PROMPTS:
                return v
        except Exception:
            continue
    return None


def groq_api_key() -> str:
    key = (os.environ.get('GROQ_API_KEY') or '').strip()
    if key:
        return key
    here = os.path.dirname(os.path.abspath(__file__))
    # backend/ -> racine du projet ; version-en-ligne/backend/ -> racine du projet
    for folder in (os.path.dirname(here), os.path.dirname(os.path.dirname(here))):
        path = os.path.join(folder, 'groq-key.txt')
        if os.path.isfile(path):
            with open(path, encoding='utf-8-sig') as f:
                return f.read().strip()
    return ''


def _opus(samples, path: str) -> None:
    """Encode un extrait PCM 16 kHz mono en Opus 24 kb/s (~180 Ko par minute)."""
    cmd = ['ffmpeg', '-y', '-f', 'f32le', '-ar', '16000', '-ac', '1', '-i', 'pipe:0',
           '-c:a', 'libopus', '-b:a', '24k', path]
    if subprocess.run(cmd, input=samples.tobytes(), stdout=subprocess.DEVNULL,
                      stderr=subprocess.DEVNULL).returncode != 0:
        raise RuntimeError("compression audio pour Groq impossible")
    if os.path.getsize(path) > GROQ_MAX_BYTES:
        raise RuntimeError("audio trop lourd pour Groq")


def _split_on_silences(audio, target_s: int = GROQ_CHUNK_S, search_s: int = 8) -> List[int]:
    """Bornes (en echantillons) de morceaux d'environ target_s, coupes au moment le plus calme."""
    import numpy as np
    frame = 1600                                     # 0,1 s a 16 kHz
    n = len(audio) // frame
    energy = (audio[:n * frame].reshape(n, frame) ** 2).mean(axis=1)
    cuts, pos = [0], 0
    while n - pos > target_s * 10:
        lo, hi = pos + (target_s - search_s) * 10, pos + target_s * 10
        pos = lo + int(np.argmin(energy[lo:hi]))
        cuts.append(pos)
    return [c * frame for c in cuts] + [len(audio)]


# Noms de langue renvoyes par Whisper (Groq) -> codes ISO
WHISPER_LANG_NAMES = {
    'arabic': 'ar', 'french': 'fr', 'english': 'en', 'spanish': 'es', 'german': 'de',
    'italian': 'it', 'portuguese': 'pt', 'turkish': 'tr', 'russian': 'ru', 'chinese': 'zh',
    'japanese': 'ja', 'korean': 'ko', 'hindi': 'hi', 'indonesian': 'id', 'dutch': 'nl',
    'persian': 'fa', 'urdu': 'ur', 'polish': 'pl', 'ukrainian': 'uk',
}


def lang_code(value) -> Optional[str]:
    """'French' / 'fr' / 'fr-FR' -> 'fr' (None si inconnu)."""
    v = str(value or '').strip().lower()
    if not v:
        return None
    if v in WHISPER_LANG_NAMES:
        return WHISPER_LANG_NAMES[v]
    base = v.split('-')[0].split('_')[0]
    return base if 2 <= len(base) <= 3 and base.isalpha() else None


# Generiques de sous-titreurs que Whisper a appris par coeur et invente sur les silences : personne ne les prononce
_CREDITS = re.compile(r"amara\.org|sous-titrage\s+(?:st'?\s*501|soci[eé]t[eé] radio-canada)|sous-titres r[eé]alis[eé]s|"
                      r"subtitles by the|untertitel (?:der|im auftrag)|sottotitoli (?:creati|e revisione)|"
                      r"ترجمة نانسي قنقر|نانسي قنقر", re.I)


def transcribe_with_groq(audio, temp_dir: str, language: Optional[str], translate: bool,
                         key: str, report=None, detected: Optional[dict] = None,
                         variety: Optional[str] = None) -> List[Dict[str, Any]]:
    """
    Transcrit l'audio (PCM 16 kHz mono) avec Groq ; renvoie [{'start','end','text'}].
    Arabe : morceaux de ~30 s coupes sur les silences, chacun avec l'amorce de sa variete.
    La variete (darija, arabe litteraire, autre dialecte) est reconnue sur le premier morceau,
    transcrit avec l'amorce darija (qui garde les mots dialectaux tels quels) puis classe.
    Sur un seul long envoi, Whisper oublie l'amorce apres une minute environ.
    variety : impose la variete ('darija', 'msa', 'other') au lieu de la reconnaitre.
    detected (dict, facultatif) : recoit 'lang' (langue reconnue), 'variety' (arabe) et 'trous' : les passages
    [(debut, fin)] que Groq n'a pas pu transcrire (quota atteint en route). Le reste est rendu, jamais jete.
    """
    detected = detected if detected is not None else {}
    import threading
    import requests
    from concurrent.futures import ThreadPoolExecutor, as_completed
    report = report or (lambda stage, fraction=None: None)
    calls_lock = threading.Lock()
    detected['calls'] = 0

    def call(samples, lang: Optional[str], name: str, prompt: Optional[str] = None) -> dict:
        path = os.path.join(temp_dir, name + '.ogg')
        _opus(samples, path)
        with calls_lock:
            detected['calls'] += 1
        data = {'response_format': 'verbose_json', 'temperature': '0'}
        if lang and not translate:
            data['language'] = lang
        if prompt and not translate:
            data['prompt'] = prompt
        models = [GROQ_MODEL] if translate else [GROQ_MODEL, GROQ_BACKUP]
        # Presque plus de large-v3 aujourd'hui : on le garde pour l'arabe, ou il fait la difference
        if lang not in (None, 'ar') and not translate and _groq_remaining(GROQ_MODEL) < min(30, _groq_remaining(GROQ_BACKUP)):
            models.reverse()
        failures, limit = 0, time.time() + 300
        while True:
            model = _groq_slot(models)           # leve GroqEpuise si plus rien n'est disponible
            try:
                with open(path, 'rb') as f:
                    r = requests.post(GROQ_API + ('translations' if translate else 'transcriptions'),
                                      headers={'Authorization': f'Bearer {key}'},
                                      files={'file': ('audio.ogg', f, 'audio/ogg')}, data={**data, 'model': model},
                                      timeout=300)
                code, error = r.status_code, f"Groq HTTP {r.status_code} : {r.text[:200]}"
            except requests.RequestException as exc:
                r, code, error = None, 0, f"Groq injoignable : {type(exc).__name__}"
            if code == 200:
                try:
                    _groq_left[model] = (int(r.headers['x-ratelimit-remaining-requests']), time.time())
                except (KeyError, ValueError):
                    pass
                detected['model'] = model
                return r.json()
            if code == 429:                      # limite atteinte : l'autre modele, ou l'attente annoncee
                try:
                    wait = float(r.headers.get('retry-after') or 5)
                except ValueError:
                    wait = 5
                _groq_paused[model] = time.time() + wait + 0.5
            elif code == 0 or code >= 500:       # coupure passagere : un autre essai, sur l'autre modele si possible
                failures += 1
                if failures >= 4:
                    raise RuntimeError(error)
                _groq_paused[model] = max(_groq_paused.get(model, 0), time.time() + 2 * failures)
            else:                                # cle refusee, fichier illisible : insister n'y changerait rien
                raise RuntimeError(error)
            if time.time() > limit:
                raise RuntimeError(error)

    def segments_of(result: dict, offset: float) -> List[Dict[str, Any]]:
        out = []
        for seg in result.get('segments') or []:
            # Passages sans parole : Whisper y invente parfois du texte ("abonnez-vous...")
            if seg.get('no_speech_prob', 0) > 0.8 and seg.get('avg_logprob', 0) < -1:
                continue
            if _CREDITS.search(seg.get('text', '')) and len(seg.get('text', '')) < 90:
                continue
            out.append({'start': offset + float(seg['start']), 'end': offset + float(seg['end']),
                        'text': seg.get('text', '')})
        return out

    seconds = len(audio) / 16000
    chunk_s = _darija_chunk_s(seconds)
    cuts = _split_on_silences(audio, chunk_s)
    lang = language
    detected['lang'] = lang
    if not lang and not translate:
        # Langue "auto" : une video courte part entiere (un seul appel si elle n'est pas en arabe, la plupart
        # des Reels et TikTok) ; une longue, detection sur le premier morceau
        whole = len(cuts) == 2 or seconds <= GROQ_AUTO_S
        first = call(audio if whole else audio[cuts[0]:cuts[1]], None, 'detect')
        found = lang_code(first.get('language'))
        detected['lang'] = found
        if found == 'ar':
            lang = 'ar'
        elif whole:
            return segments_of(first, 0.0)
        else:
            # On impose la langue reconnue : sans cela Whisper peut basculer de langue en cours de route
            lang = found if found in WHISPER_LANG_NAMES.values() else None
    if lang != 'ar' or translate:
        return segments_of(call(audio, lang, 'full'), 0.0)

    # Les morceaux partent GROQ_WORKERS par GROQ_WORKERS (et non plus un par un) ; chaque appel
    # gere seul la limite de debit (429 -> attente du delai indique).
    n = len(cuts) - 1

    def part(i: int, prompt: Optional[str]) -> dict:
        return call(audio[cuts[i]:cuts[i + 1]], 'ar', f'part{i}', prompt)

    results: Dict[int, dict] = {}
    pool = ThreadPoolExecutor(max_workers=GROQ_WORKERS, thread_name_prefix='groq')
    try:
        if variety not in ARABIC_PROMPTS:
            # Les deux premiers morceaux (~1 min) avec l'amorce darija : un dialecte reste un dialecte,
            # la fusha reste fusha ; puis classement du texte obtenu.
            probes = {i: pool.submit(part, i, GROQ_DARIJA_PROMPT) for i in range(min(2, n))}
            results = {i: f.result() for i, f in probes.items()}
            sample = ' '.join(results[i].get('text') or '' for i in sorted(results))
            variety = classify_arabic(sample) or 'darija'
            if variety != 'darija':
                results = {}          # on refait ces morceaux avec la bonne amorce
        if variety != 'darija':
            # Seule la darija a besoin de morceaux courts (amorce oubliee apres une minute). Ailleurs, des
            # morceaux de 10 min : 30 min de video = 3 appels au lieu de 30, sur 100 par jour.
            cuts = _split_on_silences(audio, GROQ_LONG_CHUNK_S)
            n = len(cuts) - 1
        detected['variety'] = variety
        prompt = ARABIC_PROMPTS[variety]
        futures = {pool.submit(part, i, prompt): i for i in range(n) if i not in results}
        for f in as_completed(futures):
            try:
                results[futures[f]] = f.result()
            except RuntimeError as exc:          # un morceau refuse ne fait plus perdre tous les autres
                detected['error'] = str(exc)
            report('transcribe', len(results) / n)
    finally:
        pool.shutdown(wait=True, cancel_futures=True)
    if not results:
        raise RuntimeError(detected.get('error') or 'Groq : aucun morceau transcrit')
    detected['trous'] = [(cuts[i] / 16000.0, cuts[i + 1] / 16000.0) for i in range(n) if i not in results]
    out = []
    for i in sorted(results):
        out += segments_of(results[i], cuts[i] / 16000.0)
    return out



def extraire_lien(texte: str) -> str:
    """Premier lien d'un texte colle : les applications partagent souvent une phrase avec le lien."""
    texte = (texte or "").strip()
    m = re.search(r'https?://[^\s<>"]+', texte, re.I)
    if not m and re.search(r'\s', texte):
        m = re.search(r'(?:[\w-]+\.)+(?:com|be|watch)/[^\s<>"]+', texte, re.I)
    return m.group(0).rstrip('.,;:!)]}»”’\'') if m else texte


def detect_platform(url: str) -> Dict[str, Any]:
    """
    Detecte la plateforme (youtube, instagram, tiktok, facebook) et l'identifiant.
    """
    url = (url or "").strip()
    
    # YouTube patterns
    yt_patterns = [
        (r'youtube\.com/watch\?(?:.*&)?v=([0-9A-Za-z_-]{11})', 'video'),
        (r'youtu\.be/([0-9A-Za-z_-]{11})', 'video'),
        (r'youtube\.com/shorts/([0-9A-Za-z_-]{11})', 'short'),
        (r'youtube\.com/(?:embed|v)/([0-9A-Za-z_-]{11})', 'video'),
        (r'youtube\.com/live/([0-9A-Za-z_-]{11})', 'video'),    # direct termine ; en cours : LiveError
        (r'youtube\.com/@([A-Za-z0-9_.-]+)', 'channel'),
    ]
    for pat, kind in yt_patterns:
        m = re.search(pat, url)
        if m:
            return {
                'platform': 'youtube',
                'id': m.group(1),
                'type': kind,
                'normalized_url': f"https://www.youtube.com/watch?v={m.group(1)}" if kind != 'channel' else f"https://www.youtube.com/@{m.group(1)}"
            }
    if re.fullmatch(r'[0-9A-Za-z_-]{11}', url):
        return {
            'platform': 'youtube',
            'id': url,
            'type': 'video',
            'normalized_url': f"https://www.youtube.com/watch?v={url}"
        }

    # Instagram patterns
    insta_patterns = [
        (r'instagram\.com/share/reel/([A-Za-z0-9_-]+)', 'short_link'),
        (r'instagram\.com/(?:[A-Za-z0-9_.]+/)?(?:reels?|p|tv)/(?!audio(?:/|$))([A-Za-z0-9_-]+)', 'reel'),
        (r'instagram\.com/([A-Za-z0-9_.-]+)', 'profile'),
    ]
    for pat, kind in insta_patterns:
        m = re.search(pat, url)
        if m:
            return {
                'platform': 'instagram',
                'id': m.group(1),
                'type': kind,
                'normalized_url': {'reel': f"https://www.instagram.com/reel/{m.group(1)}/",
                                   'short_link': f"https://www.instagram.com/share/reel/{m.group(1)}/"}.get(
                                       kind, f"https://www.instagram.com/{m.group(1)}/")
            }

    # TikTok patterns
    tiktok_patterns = [
        (r'tiktok\.com/@([A-Za-z0-9_.-]+)/video/(\d+)', 'video'),
        (r'tiktok\.com/()(?:v|embed(?:/v\d)?|player/v1)/(\d+)', 'video'),
        (r'tiktok\.com/t/([A-Za-z0-9_-]+)', 'short_link'),
        (r'tiktok\.com/@([A-Za-z0-9_.-]+)', 'profile'),
        (r'v[mt]\.tiktok\.com/([A-Za-z0-9_-]+)', 'short_link')
    ]
    for pat, kind in tiktok_patterns:
        m = re.search(pat, url)
        if m:
            item_id = m.group(2) if kind == 'video' else m.group(1)
            return {
                'platform': 'tiktok',
                'id': item_id,
                'type': kind,
                'normalized_url': (f"https://www.tiktok.com/@{m.group(1) or '_'}/video/{item_id}" if kind == 'video'
                                   else re.split(r'[?#]', url)[0])
            }

    # Facebook patterns (reels, videos, liens de partage)
    fb_patterns = [
        (r'facebook\.com/reels?/(\d+)', 'reel'),
        (r'facebook\.com/(?:watch/?\?(?:.*&)?v=|video\.php\?(?:.*&)?v=|[^?#]*/videos/(?:[^/?#]+/)?)(\d+)', 'video'),
        (r'facebook\.com/share/(?:r|v)/([A-Za-z0-9_-]+)', 'short_link'),
        (r'fb\.watch/([A-Za-z0-9_-]+)', 'short_link'),
        (r'facebook\.com/([A-Za-z0-9_.-]+)', 'profile'),
    ]
    for pat, kind in fb_patterns:
        m = re.search(pat, url)
        if m:
            return {
                'platform': 'facebook',
                'id': m.group(1),
                'type': kind,
                'normalized_url': f"https://www.facebook.com/reel/{m.group(1)}" if kind == 'reel' else url
            }

    # Par defaut
    return {
        'platform': 'unknown',
        'id': None,
        'type': 'unknown',
        'normalized_url': url
    }


def clean_text(text: str) -> str:
    """Nettoie le texte en retirant les espaces superflus."""
    if not text:
        return ""
    return re.sub(r'\s+', ' ', text).strip()


def format_seconds(seconds: float) -> str:
    """Convertit un timestamp en secondes vers HH:MM:SS ou MM:SS."""
    hrs = int(seconds // 3600)
    mins = int((seconds % 3600) // 60)
    secs = int(seconds % 60)
    if hrs > 0:
        return f"{hrs:02d}:{mins:02d}:{secs:02d}"
    return f"{mins:02d}:{secs:02d}"


def format_srt_time(seconds: float) -> str:
    """Formatte le temps pour un fichier SRT (00:00:00,000)."""
    hrs = int(seconds // 3600)
    mins = int((seconds % 3600) // 60)
    secs = int(seconds % 60)
    millis = int((seconds - int(seconds)) * 1000)
    return f"{hrs:02d}:{mins:02d}:{secs:02d},{millis:03d}"


def format_vtt_time(seconds: float) -> str:
    """Formatte le temps pour un fichier VTT (00:00:00.000)."""
    hrs = int(seconds // 3600)
    mins = int((seconds % 3600) // 60)
    secs = int(seconds % 60)
    millis = int((seconds - int(seconds)) * 1000)
    return f"{hrs:02d}:{mins:02d}:{secs:02d}.{millis:03d}"


SOUS_TITRE_LIGNE = 42        # caracteres par ligne, deux lignes au plus (usage courant du sous-titrage)
SOUS_TITRE_LIGNE_CJK = 18    # chinois, japonais, coreen : caracteres deux fois plus larges
SOUS_TITRE_MAX_S = 7.0
_CJK = re.compile(r'[\u1100-\u11ff\u3040-\u30ff\u3400-\u9fff\uac00-\ud7af]')


def _couper(text: str, limit: int) -> List[str]:
    """Coupe un texte en morceaux d'au plus `limit` caracteres : apres une ponctuation si possible, sinon entre
    deux mots, sinon (ecritures sans espaces) au milieu du texte. Les morceaux sont de longueurs voisines."""
    if len(text) <= limit:
        return [text]
    count = -(-len(text) // limit)
    aim = len(text) / count
    best = None
    for m in re.finditer(r'\s+|(?<=[。！？、，])', text):
        head = m.start()
        if not 0 < head <= limit or m.end() >= len(text):
            continue
        before = text[head - 1]
        score = abs(head - aim) - (limit * .35 if before in '.!?…؟。！？' else limit * .2 if before in ',;:،؛、，' else 0)
        if len(text) - m.end() > (count - 1) * limit:
            score += limit * 10                  # la suite ne tiendrait plus dans le nombre de morceaux prevu
        if best is None or score < best[0]:
            best = (score, head, m.end())
    if best is None:
        best = (0, int(min(limit, round(aim))), int(min(limit, round(aim))))
    return [text[:best[1]].rstrip()] + _couper(text[best[2]:].lstrip(), limit)


def sous_titres(segments: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """Segments prets pour un montage : deux lignes de 42 caracteres et 7 s au plus, sans chevauchement (les
    sous-titres automatiques de YouTube se recouvrent : deux textes a la fois a l'ecran). Le texte ne change pas ;
    a l'interieur d'un segment, le temps est reparti selon la longueur des morceaux."""
    segs = [x for x in segments if clean_text(x.get('text'))]
    out = []
    for i, seg in enumerate(segs):
        text = clean_text(seg['text'])
        start = float(seg.get('start') or 0)
        end = seg.get('end')
        end = float(end) if end is not None else start + float(seg.get('duration') or 2)
        if i + 1 < len(segs):
            following = float(segs[i + 1].get('start') or 0)
            if start < following < end:
                end = following
        end = max(end, start + 0.2)
        line = SOUS_TITRE_LIGNE_CJK if len(_CJK.findall(text)) > len(text) / 3 else SOUS_TITRE_LIGNE
        limit = line * 2
        if end - start > SOUS_TITRE_MAX_S:       # lu trop lentement : plus de morceaux, jamais plus courts qu'une ligne
            limit = max(line, min(limit, int(len(text) * SOUS_TITRE_MAX_S / (end - start)) + 1))
        parts = _couper(text, limit)
        total, at = sum(len(p) for p in parts) or 1, start
        for part in parts:
            stop = at + (end - start) * len(part) / total
            out.append({'start': at, 'end': stop, 'text': '\n'.join(_couper(part, line)) if len(part) > line else part})
            at = stop
    return out


def generate_srt(segments: List[Dict[str, Any]]) -> str:
    """Genere le contenu au format SRT."""
    lines = []
    for i, seg in enumerate(sous_titres(segments), 1):
        lines += [str(i), f"{format_srt_time(seg['start'])} --> {format_srt_time(seg['end'])}", seg['text'], ""]
    return "\n".join(lines)


def generate_vtt(segments: List[Dict[str, Any]]) -> str:
    """Genere le contenu au format WebVTT."""
    lines = ["WEBVTT", ""]
    for seg in sous_titres(segments):
        lines += [f"{format_vtt_time(seg['start'])} --> {format_vtt_time(seg['end'])}", seg['text'], ""]
    return "\n".join(lines)


def extract_key_points_and_summary(full_text: str, segments: List[Dict[str, Any]]) -> Dict[str, Any]:
    """
    Extrait un resume intelligent et des points cles a partir du texte.
    Fonctionne sans cle d'API externe grace a une analyse semantique extractive.
    """
    if not full_text:
        return {
            "summary": "Aucun texte a resumer.",
            "key_takeaways": [],
            "topics": []
        }

    sentences = re.split(r'(?<=[.!?])\s+', full_text)
    sentences = [s.strip() for s in sentences if len(s.strip()) > 15]

    # Extraction des points cles (3 a 5 phrases significatives)
    if len(sentences) <= 3:
        key_takeaways = sentences
    else:
        # Prendre introduction, milieu et conclusion
        step = max(1, len(sentences) // 4)
        indices = [0, step, step * 2, min(len(sentences) - 1, step * 3)]
        key_takeaways = [sentences[i] for i in sorted(list(set(indices))) if i < len(sentences)]

    # Resume concis (les 2 premieres phrases fortes)
    summary = " ".join(sentences[:2]) if sentences else full_text[:200]

    # Mots-cles / sujets extraits
    words = re.findall(r'\b[a-zA-ZÀ-ÿ]{5,}\b', full_text.lower())
    stopwords = {
        'cette', 'celui', 'comme', 'faire', 'aussi', 'avoir', 'etre', 'pour', 'dans',
        'avec', 'votre', 'notre', 'vous', 'nous', 'leur', 'leurs', 'tout', 'tous',
        'bien', 'plus', 'meme', 'sans', 'apres', 'avant', 'alors', 'donc', 'peut',
        'quand', 'parce', 'video', 'chaine', 'reels', 'tiktok', 'youtube'
    }
    filtered_words = [w for w in words if w not in stopwords]
    word_freq = {}
    for w in filtered_words:
        word_freq[w] = word_freq.get(w, 0) + 1
    
    sorted_topics = sorted(word_freq.items(), key=lambda x: x[1], reverse=True)
    topics = [f"#{topic[0].capitalize()}" for topic in sorted_topics[:6]]

    return {
        "summary": summary,
        "key_takeaways": key_takeaways,
        "topics": topics
    }


def _clean_facebook_title(title: str, uploader: str) -> str:
    """Facebook renvoie « 10M views · 239K reactions | legende | auteur » : on garde la legende."""
    parts = [p.strip() for p in title.split(' | ') if p.strip()]
    if len(parts) > 1 and '·' in parts[0]:
        parts = parts[1:]
    if len(parts) > 1 and parts[-1] == uploader:
        parts = parts[:-1]
    return ' | '.join(parts) or title


def fetch_video_metadata(url: str, cookie_opts: Optional[dict] = None,
                         raw: Optional[dict] = None) -> Dict[str, Any]:
    """
    Recupere les metadonnees de la video (titre, auteur, miniature, duree, plateforme).
    raw (dict, facultatif) : recoit 'info', la reponse complete de yt-dlp, pour ne pas
    interroger la plateforme une deuxieme fois (sous-titres, telechargement).
    """
    detected = detect_platform(url)
    ydl_opts = {
        'skip_download': True,
        'quiet': True,
        'no_warnings': True,
        'extract_flat': False,
        'playlist_items': '1',          # carrousel Instagram : la premiere video
    }
    if cookie_opts:
        ydl_opts.update(cookie_opts)

    title = "Vidéo"
    uploader = "Auteur inconnu"
    thumbnail = ""
    duration = 0
    description = ""
    language = None
    video_id, vertical = None, None      # pour le lecteur de la page : les liens courts TikTok n'ont pas l'identifiant

    try:
        with yt_dlp.YoutubeDL(ydl_opts) as ydl:
            info = ydl.extract_info(url, download=False)
            if raw is not None and info:
                raw['info'] = info
            if info and info.get('_type') == 'playlist' and info.get('entries'):
                first = next((e for e in info['entries'] if e), None) or {}
                info = {**first, 'title': first.get('title') or info.get('title'),
                        'uploader': first.get('uploader') or info.get('uploader')}
            if info:
                title = info.get('title') or title
                uploader = info.get('uploader') or info.get('channel') or info.get('creator') or uploader
                thumbnail = info.get('thumbnail') or ""
                duration = info.get('duration') or 0
                description = (info.get('description') or "")[:300]
                language = info.get('language')
                video_id = info.get('id')
                if info.get('width') and info.get('height'):
                    vertical = info['height'] > info['width']
                if detected['platform'] == 'facebook':
                    title = _clean_facebook_title(title, uploader)
    except Exception as e:
        # Fallback gracieux si extraction metadata stricte echoue
        if raw is not None and 'not a bot' in str(e):
            raw['bloque'] = e
        title = f"Vidéo {detected['platform'].capitalize()}"
        uploader = detected.get('id', 'Utilisateur')

    return {
        'platform': detected['platform'],
        'type': detected['type'],
        'id': detected['id'],
        'title': title,
        'author': uploader,
        'thumbnail': thumbnail,
        'duration': duration,
        'duration_formatted': format_seconds(duration) if duration else "--:--",
        'description': description,
        'language': language,
        'video_id': video_id,
        'vertical': vertical
    }


def _yt_api_tracks(video_id: str) -> list:
    """Pistes de sous-titres via youtube-transcript-api (objets Transcript)."""
    if hasattr(YouTubeTranscriptApi, 'list_transcripts'):
        return list(YouTubeTranscriptApi.list_transcripts(video_id))
    return list(YouTubeTranscriptApi().list(video_id))


def _base(code: Optional[str]) -> str:
    return str(code or '').lower().split('-')[0].split('_')[0]


def langue_doublee(info: Optional[dict]) -> Optional[str]:
    """Video doublee (plusieurs langues audio) : langue de l'audio d'origine, marquee par YouTube. Sinon None."""
    audios = [f for f in (info or {}).get('formats') or [] if f.get('language') and f.get('acodec') not in (None, 'none')]
    best = max(audios, key=lambda f: f.get('language_preference') or -1, default=None)
    if best and (best.get('language_preference') or -1) > 0 and len({_base(f['language']) for f in audios}) > 1:
        return best['language']
    return None


def original_language_of(tracks: List[Dict[str, Any]], hint: Optional[str] = None,
                         doublee: Optional[str] = None) -> Optional[str]:
    """
    Langue d'origine d'une video a partir de ses pistes [{'code','generated'}].
    La piste generee automatiquement (reconnaissance vocale de YouTube) est toujours dans la
    langue parlee ; les pistes manuelles peuvent etre des traductions (l'arabe arrive souvent en tete).
    """
    gens = [t for t in tracks if t.get('generated')]
    if doublee:
        # La piste generee peut venir du seul doublage (cours arabe rendu en anglais, 2026-12-19)
        same = [t for t in gens + tracks if _base(t['code']) == _base(doublee)]
        return same[0]['code'] if same else doublee
    if hint and len(gens) > 1:
        # Video doublee automatiquement par YouTube : une piste generee par langue de doublage ;
        # seule la langue de l'audio d'origine (donnee par YouTube) fait foi.
        same = next((t for t in gens if t['code'] == hint), None)             or next((t for t in gens if _base(t['code']) == _base(hint)), None)
        if same:
            return same['code']
    if len(gens) == 1 or (gens and not hint):
        return gens[0]['code']
    if hint:
        same = next((t for t in tracks if _base(t['code']) == _base(hint)), None)
        return same['code'] if same else hint
    return tracks[0]['code'] if tracks else None


def _pick_track(tracks: list, code: str):
    """Piste manuelle de la langue demandee (code exact puis langue de base), sinon generee."""
    def find(pred):
        manual = [t for t in tracks if not t.is_generated and pred(t)]
        gen = [t for t in tracks if t.is_generated and pred(t)]
        return (manual or gen or [None])[0]
    return find(lambda t: t.language_code == code) or find(lambda t: _base(t.language_code) == _base(code))


def _titre_non_latin(video_id: str) -> bool:
    """Titre surtout en ecriture non latine (requete legere, ~0,2 s) : une piste anglaise y est suspecte."""
    import requests
    try:
        titre = requests.get('https://www.youtube.com/oembed', timeout=4, params={
            'url': f'https://www.youtube.com/watch?v={video_id}', 'format': 'json'}).json().get('title') or ''
    except Exception:
        return False
    lettres = [c for c in titre if c.isalpha()]
    return sum(ord(c) > 0x24F for c in lettres) > len(lettres) / 2


def _original_audio_language(video_id: str) -> Tuple[Optional[str], Optional[str]]:
    """(langue de la video, langue de l'audio d'origine si la video est doublee) selon YouTube."""
    try:
        with yt_dlp.YoutubeDL({'quiet': True, 'no_warnings': True, 'skip_download': True}) as ydl:
            info = ydl.extract_info(f"https://www.youtube.com/watch?v={video_id}", download=False) or {}
    except Exception:
        return None, None
    doublee = langue_doublee(info)
    return doublee or info.get('language'), doublee


def youtube_languages(video_id: str) -> Dict[str, Any]:
    """
    Langues de sous-titres disponibles : {'original': code, 'tracks': [{'code','name','generated'}]}
    (langue d'origine en tete). Liste vide si la video n'a aucun sous-titre.
    """
    tracks = []
    try:
        tracks = [{'code': t.language_code, 'name': t.language, 'generated': bool(t.is_generated)}
                  for t in _yt_api_tracks(video_id)]
    except Exception:
        pass
    hint = doublee = None
    gens = [t for t in tracks if t['generated']]
    if len(gens) > 1 or (gens and _base(gens[0]['code']) == 'en' and _titre_non_latin(video_id)):
        hint, doublee = _original_audio_language(video_id)
    if not tracks:
        try:
            with yt_dlp.YoutubeDL({'quiet': True, 'no_warnings': True, 'skip_download': True}) as ydl:
                info = ydl.extract_info(f"https://www.youtube.com/watch?v={video_id}", download=False) or {}
            hint, doublee = info.get('language'), langue_doublee(info)
            for code, fmts in (info.get('subtitles') or {}).items():
                if code != 'live_chat':
                    tracks.append({'code': code, 'name': (fmts or [{}])[0].get('name') or code, 'generated': False})
            for code, fmts in (info.get('automatic_captions') or {}).items():
                if code.endswith('-orig'):   # seule la piste d'origine, pas les traductions automatiques
                    tracks.append({'code': code[:-5], 'name': (fmts or [{}])[0].get('name') or code, 'generated': True})
        except Exception:
            pass

    original = original_language_of(tracks, hint, doublee)
    seen, out = set(), []
    # Une entree par langue (manuelle de preference), la langue d'origine en premier
    ordered = sorted(tracks, key=lambda t: (_base(t['code']) != _base(original), t['generated']))
    for t in ordered:
        if t['code'] in seen:
            continue
        seen.add(t['code'])
        name = re.sub(r'\s*\([^)]*(auto|g[eé]n[eé]r)[^)]*\)\s*$', '', t['name'] or '', flags=re.I)
        out.append({'code': t['code'], 'name': name or t['code'], 'generated': t['generated']})
    return {'original': original, 'tracks': out}


def _mostly_arabic(text: str) -> bool:
    letters = [c for c in text if c.isalpha()]
    return not letters or sum('؀' <= c <= 'ۿ' for c in letters) / len(letters) > 0.5


def _segments_from_fetched(fetched) -> Tuple[str, List[Dict[str, Any]]]:
    segments, full_parts = [], []
    for item in fetched:
        text = item.get('text', '') if isinstance(item, dict) else getattr(item, 'text', '')
        start = float(item.get('start', 0.0) if isinstance(item, dict) else getattr(item, 'start', 0.0))
        duration = float(item.get('duration', 0.0) if isinstance(item, dict) else getattr(item, 'duration', 0.0))
        clean_seg_text = clean_text(text)
        if clean_seg_text:
            segments.append({
                'start': start,
                'duration': duration,
                'end': start + duration,
                'start_formatted': format_seconds(start),
                'text': clean_seg_text
            })
            full_parts.append(clean_seg_text)
    return " ".join(full_parts), segments


def _segments_from_json3(content: str) -> Tuple[str, List[Dict[str, Any]]]:
    data = json.loads(content)
    segments, full_parts = [], []
    for event in data.get('events', []) or []:
        start_ms = event.get('tStartMs', 0)
        dur_ms = event.get('dDurationMs', 2000)
        segs = event.get('segs') or []
        line = clean_text(''.join(s.get('utf8', '') for s in segs).replace('\n', ' '))
        if line:
            start_s = start_ms / 1000.0
            dur_s = dur_ms / 1000.0
            segments.append({
                'start': start_s,
                'duration': dur_s,
                'end': start_s + dur_s,
                'start_formatted': format_seconds(start_s),
                'text': line
            })
            full_parts.append(line)
    return " ".join(full_parts), segments


def transcribe_youtube(video_id: str, language: str = 'auto', allow_translation: bool = False,
                       engine: str = 'auto', on_progress=None,
                       duration: float = 0, info: Optional[dict] = None,
                       lang_hint: Optional[str] = None,
                       raw_info: Optional[dict] = None) -> Tuple[str, List[Dict[str, Any]]]:
    """
    Transcrit une video YouTube avec gestion des segments et horodatages.
    language 'auto' : langue d'origine de la video ; sinon le code d'une piste (ex. 'en', 'pt-BR').
    info['lang'] recoit la langue du texte obtenu.
    Arabe : si la piste arabe est generee par YouTube, reconnaissance vocale Groq (variete reconnue :
    fusha, darija ou autre dialecte). 'ar-darija' impose la darija.
    """
    info = info if info is not None else {}
    auto_lang = not language or language == 'auto'
    whisper_lang = None if auto_lang else _base(language)
    url = f"https://www.youtube.com/watch?v={video_id}"

    doublee = langue_doublee(raw_info)
    limit = int(info.get('max_whisper') or 0)
    # Piste arabe generee par YouTube : tres approximative (surtout pour les dialectes) ;
    # la reconnaissance Groq reconnait la variete (fusha, darija...) et l'ecrit fidelement.
    # Les sous-titres arabes ecrits par l'auteur sont gardes.
    def prefer_darija(code, generated: bool) -> bool:
        return bool(_base(code) == 'ar' and engine == 'auto' and generated
                    and groq_api_key() and not (limit and duration and duration > limit))

    def darija_whisper(track=None):
        def rescue():
            found = track or _pick_track(_yt_api_tracks(video_id), 'ar')
            full, segs = _segments_from_fetched(found.fetch()) if found else ('', [])
            return segs if _mostly_arabic(full) else []
        info['secours'] = rescue
        return transcribe_with_whisper(url, language=language if language == 'ar-darija' else 'ar',
                                       model_name='base', on_progress=on_progress, duration=duration, info=info,
                                       raw_info=raw_info)

    if language == 'ar-darija' and engine != 'api':
        return darija_whisper()

    # 1. youtube-transcript-api (le plus rapide et propre)
    if engine in ('auto', 'api'):
        go_darija, chosen = False, None
        try:
            tracks = _yt_api_tracks(video_id)
            if tracks:
                if auto_lang:
                    want = original_language_of(
                        [{'code': t.language_code, 'generated': t.is_generated} for t in tracks], lang_hint, doublee)
                    whisper_lang = _base(want)
                else:
                    want = language
                chosen = _pick_track(tracks, want)
                go_darija = chosen is not None and prefer_darija(want, chosen.is_generated)
                if chosen is None and not auto_lang and allow_translation:
                    src = next((t for t in tracks if t.is_translatable), None)
                    chosen = src.translate(language) if src else None
                if chosen is not None and not go_darija:
                    full, segments = _segments_from_fetched(chosen.fetch())
                    if full and _base(chosen.language_code) == 'ar' and not _mostly_arabic(full)                             and prefer_darija('ar', True):
                        go_darija = True          # piste "arabe" qui contient en fait une traduction
                    elif full:
                        info['lang'] = chosen.language_code
                        return full, segments
        except Exception as exc:
            # Fiche et sous-titres refuses parce que YouTube bloque notre adresse : la suite echouerait aussi,
            # et chaque requete de plus risque de prolonger le blocage (2 appels au lieu de 4, 2026-12-19)
            if info.get('bloque') and type(exc).__name__ in ('IpBlocked', 'RequestBlocked'):
                raise info['bloque']
            go_darija = False
        if go_darija:
            return darija_whisper(chosen)

    # 2. yt-dlp : sous-titres officiels / automatiques
    if engine in ('auto', 'api'):
        go_darija = False
        try:
            with yt_dlp.YoutubeDL({'quiet': True, 'no_warnings': True, 'skip_download': True}) as ydl:
                # Reponse deja obtenue pour les metadonnees : pas de deuxieme requete a YouTube
                meta = raw_info or ydl.extract_info(url, download=False) or {}
                manual = meta.get('subtitles') or {}
                autos = meta.get('automatic_captions') or {}
                doublee = doublee or langue_doublee(meta)
                if auto_lang:
                    orig = (doublee or next((k[:-5] for k in autos if k.endswith('-orig')), None)
                            or meta.get('language') or lang_hint)
                    whisper_lang = _base(orig) or None
                    languages = [orig] if orig else []
                else:
                    languages = [language]
                if doublee:
                    languages += [_base(l) for l in languages if _base(l) not in languages]
                chosen_formats, chosen_lang, is_auto = None, None, False
                for pool, pool_auto in ((manual, False), (autos, True)):
                    for l in languages:
                        # Video doublee : sans « -orig », la piste automatique est traduite depuis le doublage
                        noms = ((f'{l}-orig',) if pool_auto and doublee and _base(l) == _base(doublee)
                                else (l, f'{l}-orig'))
                        key = next((k for k in noms if k in pool), None)
                        if key:
                            chosen_formats, chosen_lang, is_auto = pool[key], l, pool_auto
                            break
                    if chosen_formats:
                        break
                go_darija = bool(chosen_formats) and prefer_darija(chosen_lang, is_auto)

                if chosen_formats and not go_darija:
                    fmt = next((f for f in chosen_formats if f.get('ext') == 'json3'), chosen_formats[0])
                    sub_url = fmt.get('url')
                    if sub_url:
                        content = ydl.urlopen(sub_url).read().decode('utf-8', errors='replace')
                        if fmt.get('ext') == 'json3' or content.strip().startswith('{'):
                            full, segments = _segments_from_json3(content)
                            if full:
                                info['lang'] = chosen_lang
                                return full, segments
        except Exception:
            go_darija = False
        if go_darija:
            return darija_whisper()

    # 3. Reconnaissance vocale si les sous-titres ne sont pas accessibles
    return transcribe_with_whisper(url, language=whisper_lang or 'auto', model_name='base',
                                   on_progress=on_progress, duration=duration, info=info, raw_info=raw_info)


def sans_silence_final(audio, rate: int = 16000, seuil: float = 0.002, mini: float = 2.0):
    """Retire un silence (sous -54 dB) d'au moins `mini` secondes a la fin du son : Whisper
    local y invente des phrases, differentes a chaque essai (mesure du 2026-12-19 : 7 s de silence,
    modele base, 4 a 22 % d'erreurs). Garde 0,3 s."""
    fin = len(audio)
    while fin > 0:
        debut = max(0, fin - rate)
        fort = abs(audio[debut:fin]) > seuil
        if fort.any():
            dernier = debut + len(fort) - int(fort[::-1].argmax())
            return audio if len(audio) - dernier < mini * rate else audio[:dernier + int(0.3 * rate)]
        fin = debut
    return audio[:0]


MORCEAU = 1 << 20            # 1 Mo
DEBIT_FAIBLE = 300 * 1024    # octets/s, par connexion


def _telecharger_morceaux(url: str, ydl_opts: dict, dossier: str, signe=lambda: None, info: Optional[dict] = None) -> bool:
    """YouTube : le son par morceaux, 4 a la fois. Mesure du 2026-12-20 (lancement/mesures/debit-youtube.py) : YouTube bride au
    hasard certaines CONNEXIONS, pas l'adresse (au meme moment, 860 Ko/s sur l'une, 110 sur l'autre ; 329 s pour 11 min de video).
    Une connexion lente est donc rouverte la ou elle s'est arretee, trois fois au plus par morceau.
    Renvoie False, dossier vide, si ce n'est pas possible : le telechargement classique prend la suite."""
    import requests
    from concurrent.futures import FIRST_EXCEPTION, ThreadPoolExecutor, wait
    try:
        with yt_dlp.YoutubeDL(ydl_opts) as ydl:
            choix = ydl.extract_info(url, download=False) or {}
    except yt_dlp.utils.DownloadError as exc:
        if 'HTTP Error 403' in str(exc) or 'timed out' in str(exc):
            return False
        raise                                    # video privee, robot... : insister n'y changerait rien
    taille, adresse = int(choix.get('filesize') or 0), choix.get('url')
    if not adresse or choix.get('protocol') != 'https' or not 0 < taille <= ydl_opts.get('max_filesize', taille):
        return False
    chemin = os.path.join(dossier, f"video_audio.{choix.get('ext') or 'webm'}")
    arret, reprises = _threading.Event(), []

    def morceau(debut: int) -> None:
        fin, essai = min(debut + MORCEAU, taille), 0
        with open(chemin, 'r+b') as f:
            f.seek(debut)
            while debut < fin:
                t, lu = time.time(), 0
                with requests.get(adresse, headers={**(choix.get('http_headers') or {}), 'Range': f'bytes={debut}-{fin - 1}'},
                                  stream=True, timeout=20) as rep:
                    if rep.status_code != 206:
                        raise OSError(f"HTTP {rep.status_code}")
                    for bloc in rep.iter_content(16384):
                        if arret.is_set():
                            return
                        bloc = bloc[:fin - debut]
                        f.write(bloc)
                        debut += len(bloc)
                        lu += len(bloc)
                        passe = time.time() - t
                        if essai < 3 and passe > 2.5 and lu / passe < DEBIT_FAIBLE and fin - debut > 65536:
                            break
                if debut < fin:
                    essai += 1
                    reprises.append(1)
                    if essai > 6:
                        raise OSError("connexion coupee trop souvent")

    with open(chemin, 'wb') as f:
        f.truncate(taille)
    piscine = ThreadPoolExecutor(max_workers=4, thread_name_prefix='morceaux')
    try:
        taches = [piscine.submit(morceau, d) for d in range(0, taille, MORCEAU)]
        while True:
            finies, reste = wait(taches, timeout=1, return_when=FIRST_EXCEPTION)
            for x in finies:
                x.result()
            if not reste:
                break
            signe()                              # peut lever une exception pour annuler
    except (OSError, requests.RequestException) as exc:
        print(f"[i] Telechargement par morceaux abandonne ({type(exc).__name__} {str(exc)[:60]}) : methode classique")
        arret.set()
        piscine.shutdown(wait=True, cancel_futures=True)
        os.remove(chemin)
        return False
    finally:
        arret.set()
        piscine.shutdown(wait=True, cancel_futures=True)
    if info is not None:
        info['reprises'] = len(reprises)
    return True


def _telecharger(url: str, ydl_opts: dict, dossier: str, signe=lambda: None, essais: int = 4) -> None:
    """Telecharge le son. YouTube refuse parfois le fichier (403) puis l'accepte aussitot : mesure du 2026-12-19,
    3 videos sur 9 refusees au premier essai, toutes passees en 3 essais au plus. Les autres erreurs ne sont pas reessayees.
    signe : appele avant chaque nouvel essai (peut lever une exception pour annuler)."""
    for essai in range(1, essais + 1):
        try:
            with yt_dlp.YoutubeDL(ydl_opts) as ydl:
                ydl.download([url])
            return
        except yt_dlp.utils.DownloadError as exc:
            # TikTok renvoie parfois un lien court vers sa page d'accueil, puis vers la video a l'essai suivant
            # (Facebook : connexion sans reponse, vu 5 fois dans le journal)
            passager = any(m in str(exc) for m in ('HTTP Error 403', 'Unsupported URL: https://www.tiktok.com/?',
                                                   'timed out', 'Connection reset', 'HTTP Error 503'))
            if essai == essais or not passager:
                raise
        time.sleep(1.5 * essai)
        signe()
        for f in os.listdir(dossier):            # reste d'un essai interrompu
            os.remove(os.path.join(dossier, f))


def transcribe_with_whisper(url: str, language: str = 'fr', model_name: str = 'base',
                           translate: bool = False, on_progress=None,
                           duration: float = 0, info: Optional[dict] = None,
                           raw_info: Optional[dict] = None,
                           local_file: Optional[str] = None) -> Tuple[str, List[Dict[str, Any]]]:
    """
    Telecharge l'audio avec yt-dlp, convertit avec ffmpeg et applique Whisper IA.
    local_file : fichier deja sur le disque (application de bureau uniquement ; le site ne le passe jamais).
    raw_info : reponse yt-dlp deja obtenue (metadonnees), reutilisee pour ne pas la redemander.
    on_progress(stage, fraction) est appele pendant le travail (peut lever une exception pour annuler).
    info (dict, facultatif) : 'max_whisper' (s) en entree, et 'secours', une fonction qui rend les sous-titres
    automatiques de la video ; en sortie 'method', 'download_s', 'whisper_s', 'audio_s', et 'repli' si Groq a manque
    ('captions' ou 'local' : tout le texte ; 'captions-part' ou 'local-part' : quelques passages).
    """
    info = info if info is not None else {}
    limit = int(info.get('max_whisper') or 0)
    # Video trop longue pour la reconnaissance vocale : on transcrit le debut (limit secondes)
    # au lieu de refuser ; info['partial'] previent le visiteur.
    if limit and duration and duration > limit:
        info['partial'] = {'limit': limit, 'duration': int(duration)}
        duration = limit
    info['method'] = 'whisper'
    report = on_progress or (lambda stage, fraction=None: None)
    report('download')
    t_download = time.time()

    with tempfile.TemporaryDirectory() as temp_dir:
        temp_audio = os.path.join(temp_dir, 'video_audio.%(ext)s')
        ydl_opts = {
            'format': AUDIO_FORMAT,
            'outtmpl': temp_audio,
            'max_filesize': 600 * 1024 * 1024,  # videos jusqu'a 1 h 30
            'noplaylist': True,
            'playlist_items': '1',              # carrousel Instagram : la premiere video
            'quiet': True,
            'no_warnings': True,
        }
        # Mesure du 2026-11-21 : ni la reutilisation des metadonnees pour telecharger (YouTube : 403,
        # TikTok : fichier introuvable), ni le telechargement du seul debut (ffmpeg, 4 fois plus lent)
        # ne font gagner du temps. Telechargement classique.
        if not local_file:
            refaire = False
            if detect_platform(url)['platform'] == 'tiktok':
                if _son_de_l_auteur(raw_info):
                    try:
                        _telecharger(url, {**ydl_opts, 'format': 'audio'}, temp_dir, lambda: report('download'))
                    except yt_dlp.utils.DownloadError:
                        pass
                    sons = [os.path.join(temp_dir, f) for f in os.listdir(temp_dir)]
                    refaire = len(sons) != 1 or abs(_duree_media(sons[0]) - raw_info['duration']) > 1.5
                    for f in sons if refaire else []:
                        os.remove(f)
                else:
                    refaire = True
                ydl_opts.update(OPTS_TIKTOK)
            else:
                refaire = True
            if detect_platform(url)['platform'] == 'youtube' and _telecharger_morceaux(
                    url, ydl_opts, temp_dir, lambda: report('download'), info):
                refaire = False
            if refaire:
                _telecharger(url, ydl_opts, temp_dir, lambda: report('download'))

        downloaded = [local_file] if local_file else [
            os.path.join(temp_dir, f)
            for f in os.listdir(temp_dir)
            if os.path.isfile(os.path.join(temp_dir, f))
        ]
        if not downloaded:
            raise RuntimeError("Impossible de télécharger le flux audio de la vidéo.")

        # Le plus gros fichier : jamais une miniature ou un fichier annexe
        audio_file = max(downloaded, key=os.path.getsize)

        # Décodage en PCM mono 16 kHz float32 via ffmpeg
        cmd = [
            'ffmpeg', '-y', *(['-protocol_whitelist', 'file,pipe'] if local_file else []), '-i', audio_file,
            *(['-t', str(limit)] if limit else []),
            '-f', 'f32le', '-ar', '16000', '-ac', '1', 'pipe:1'
        ]
        proc = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
        if proc.returncode != 0 or not proc.stdout:
            raise RuntimeError("Échec de la conversion audio ffmpeg.")

        import numpy as np
        audio_array = np.frombuffer(proc.stdout, dtype=np.float32)
        if len(audio_array) == 0:
            return "", []
        audio_seconds = len(audio_array) / 16000.0
        if limit and not duration and audio_seconds >= limit:   # duree inconnue avant le telechargement
            info['partial'] = {'limit': limit, 'duration': 0}
        total = duration or audio_seconds
        info['download_s'] = round(time.time() - t_download, 1)
        info['audio_s'] = round(audio_seconds, 1)
        t_whisper = time.time()
        report('transcribe', 0.0)

        task = 'translate' if translate else 'transcribe'
        whisper_lang = lang_code(language) if language and language != 'auto' else None
        variety = 'darija' if language == 'ar-darija' else None

        raw_segments = None
        heard = {}
        key = groq_api_key()

        def local(samples, offset: float = 0.0, lang: Optional[str] = None):
            """Whisper sur cet ordinateur (lent) : segments decales de `offset` secondes."""
            found, details = get_whisper_model(model_name).transcribe(
                samples,
                language=lang,
                task=task,
                beam_size=1,
                initial_prompt=GROQ_DARIJA_PROMPT if variety == 'darija' and not translate else None
            )
            heard['lang'] = heard.get('lang') or lang or getattr(details, 'language', None)
            return ({'start': offset + x.start, 'end': offset + x.end, 'text': x.text} for x in found)

        def captions() -> List[Dict[str, Any]]:
            """Sous-titres automatiques de YouTube, seulement quand Groq n'a pas pu tout transcrire."""
            if translate or not info.get('secours'):
                return []
            try:
                return info['secours']() or []
            except Exception:
                return []

        if key:
            holes = []
            try:
                raw_segments = transcribe_with_groq(audio_array, temp_dir, whisper_lang, translate, key, report,
                                                    heard, variety)
                holes = heard.get('trous') or []
            except Exception as exc:
                heard['error'] = str(exc)
                if type(exc).__name__ in ('JobAbandoned', 'AuthorLimit'):
                    raise
                known = captions()
                if known:                        # immediat, et mieux que le petit modele local en arabe
                    raw_segments, info['repli'] = known, 'captions'
                    model_name = 'youtube'
            if heard.get('error'):
                info['groq_error'] = heard['error']
                print(f"[groq] {heard['error']}", file=sys.stderr, flush=True)
            if raw_segments is not None and info.get('repli') != 'captions':
                if holes:                        # seuls les passages manquants sont repris ailleurs
                    known = captions()
                    raw_segments = list(raw_segments)
                    for a, b in holes:
                        fill = [x for x in known if a <= x['start'] < b]
                        info['repli'] = 'captions-part' if fill else 'local-part'
                        raw_segments += fill or local(audio_array[int(a * 16000):int(b * 16000)], a, heard.get('lang'))
                    raw_segments.sort(key=lambda x: x['start'])
                model_name = 'groq-' + heard.get('model', GROQ_MODEL)
        if raw_segments is None:
            if key:
                info['repli'] = 'local'
            audio_array = sans_silence_final(audio_array)
            if len(audio_array) == 0:
                return "", []
            raw_segments = local(audio_array, 0.0, whisper_lang)
        info['lang'] = 'en' if translate else (heard.get('lang') or whisper_lang)
        info['groq_calls'] = heard.get('calls')
        if heard.get('variety') or variety:
            info['variety'] = heard.get('variety') or variety

        segments = []
        full_parts = []
        for s in raw_segments:
            start, end = s['start'], s['end']
            if total:
                report('transcribe', min(1.0, end / total))
            text = clean_text(s['text'])
            if text:
                segments.append({
                    'start': round(start, 2),
                    'end': round(end, 2),
                    'duration': round(end - start, 2),
                    'start_formatted': format_seconds(start),
                    'text': text
                })
                full_parts.append(text)

        info['whisper_s'] = round(time.time() - t_whisper, 1)
        info['model'] = model_name
        return " ".join(full_parts), segments


class WhisperTooLongError(Exception):
    """Pas de sous-titres et la video depasse la duree maximale pour la reconnaissance vocale."""
    def __init__(self, duration: int, limit: int):
        super().__init__(f"whisper duration {duration}s > {limit}s")
        self.duration = duration
        self.limit = limit


class LiveError(Exception):
    """Direct en cours ou a venir : a transcrire une fois termine."""


class VideoTooLongError(Exception):
    """La video depasse la duree maximale autorisee."""
    def __init__(self, duration: int, limit: int):
        super().__init__(f"duration {duration}s > {limit}s")
        self.duration = duration
        self.limit = limit


def transcribe_video_universal(url: str, language: str = 'fr', translate: bool = False,
                               engine: str = 'auto', model_name: str = 'base',
                               max_duration: int = 0, on_progress=None,
                               max_whisper_duration: int = 0) -> Dict[str, Any]:
    """
    Fonction principale orchestrant la transcription multi-plateforme.
    on_progress(stage, fraction=None, **info) : etapes 'analyse', 'download', 'transcribe', 'format'.
    """
    report = on_progress or (lambda stage, fraction=None, **info: None)
    start_time = time.time()
    report('analyse')
    detected = detect_platform(url)
    t0 = time.time()
    raw: Dict[str, Any] = {}
    metadata = fetch_video_metadata(url, raw=raw)
    analyse_s = round(time.time() - t0, 1)
    duration = float(metadata.get('duration') or 0)
    report('analyse', None, duration=duration, author=metadata.get('author'))
    if (raw.get('info') or {}).get('live_status') in ('is_live', 'is_upcoming'):
        raise LiveError()               # le son d'un direct n'a pas de fin
    if max_duration and duration > max_duration:
        raise VideoTooLongError(int(duration), max_duration)

    full_text = ""
    segments = []
    info = {'max_whisper': max_whisper_duration, 'method': 'subtitles', 'bloque': raw.get('bloque')}

    if detected['platform'] == 'youtube':
        vid_id = detected['id'] or url
        full_text, segments = transcribe_youtube(vid_id, language=language, allow_translation=translate, engine=engine,
                                                 on_progress=report, duration=duration, info=info,
                                                 lang_hint=metadata.get('language'), raw_info=raw.get('info'))
    elif detected['platform'] in ('instagram', 'tiktok', 'facebook'):
        # Pour Instagram, TikTok & Facebook, Whisper assure une précision maximale
        full_text, segments = transcribe_with_whisper(url, language=language, model_name=model_name, translate=translate,
                                                      on_progress=report, duration=duration, info=info,
                                                      raw_info=raw.get('info'))
    else:
        # Tenter yt-dlp universel + whisper
        full_text, segments = transcribe_with_whisper(url, language=language, model_name=model_name, translate=translate,
                                                      on_progress=report, duration=duration, info=info,
                                                      raw_info=raw.get('info'))
    report('format')
    t_format = time.time()

    text_fields = build_text_fields(full_text, segments)
    word_count = text_fields['stats']['word_count']
    heard_s = info['partial']['limit'] if info.get('partial') else metadata.get('duration')
    wpm = round((word_count / heard_s) * 60) if heard_s else 0
    processing_time = round(time.time() - start_time, 2)

    return {
        'status': 'success',
        'metadata': metadata,
        'platform': detected['platform'],
        'language': info.get('lang') or (language if language != 'auto' else None),
        'language_requested': language,
        'variety': info.get('variety'),
        'partial': info.get('partial'),
        'fallback': info.get('repli'),
        'engine': engine,
        'model': model_name,
        **text_fields,
        'stats': {
            **text_fields['stats'],
            'wpm': wpm,
            'processing_time_seconds': processing_time,
            'method': info.get('method'),
        },
        '_measure': {k: info.get(k) for k in ('method', 'download_s', 'whisper_s', 'audio_s', 'model', 'reprises')},
        # Chrono de chaque etape (secondes) et appels Groq, notes dans les statistiques
        '_steps': {'analyse': analyse_s, 'download': info.get('download_s'), 'transcribe': info.get('whisper_s'),
                   'subtitles': round(t_format - t0 - analyse_s, 1) if info.get('method') == 'subtitles' else None,
                   'format': round(time.time() - t_format, 1), 'groq_calls': info.get('groq_calls'),
                   'fallback': info.get('repli')},
        '_groq_error': info.get('groq_error'),
    }


def build_text_fields(full_text: str, segments: List[Dict[str, Any]]) -> Dict[str, Any]:
    """Texte, segments, resume, points cles, sous-titres et statistiques de lecture."""
    word_count = len(full_text.split())
    insights = extract_key_points_and_summary(full_text, segments)
    return {
        'transcript': full_text,
        'segments': segments,
        'summary': insights['summary'],
        'key_takeaways': insights['key_takeaways'],
        'topics': insights['topics'],
        'stats': {
            'word_count': word_count,
            'reading_time_minutes': round(word_count / 180, 1) if word_count else 0,
        },
        'exports': {
            'srt': generate_srt(segments),
            'vtt': generate_vtt(segments),
        },
    }


# =====================================================================
# Traduction d'une transcription (Groq, modeles de langage gratuits)
# =====================================================================
# Chaque modele a son propre quota par minute : en cas de limite on passe au suivant.
# Les pauses annoncees par Groq sont partagees par toutes les demandes en cours : sans cela, chacune redecouvrait
# les memes limites a coups de refus.
_ia_pause: Dict[str, float] = {}     # modele -> heure de retour
GROQ_CHAT = 'https://api.groq.com/openai/v1/chat/completions'
TRANSLATE_MODELS = ['openai/gpt-oss-120b', 'qwen/qwen3.8-27b', 'openai/gpt-oss-20b']
TRANSLATE_BATCH_TOKENS = 1100     # texte source par appel (100 appels par jour et par modele : pas de petits lots)
TRANSLATE_BATCH_LINES = 60
TRANSLATE_TARGETS = {
    'en': 'English', 'fr': 'French', 'ar': 'Modern Standard Arabic', 'es': 'Spanish',
    'de': 'German', 'it': 'Italian', 'pt': 'Portuguese', 'tr': 'Turkish', 'ru': 'Russian',
    'zh': 'Simplified Chinese', 'ja': 'Japanese', 'ko': 'Korean', 'hi': 'Hindi',
    'id': 'Indonesian', 'nl': 'Dutch',
}


class TranslationUnavailable(Exception):
    """Pas de cle Groq ou service de traduction indisponible."""


def _attente(r) -> float:
    try:
        return float(r.headers.get('retry-after') or 10)
    except ValueError:
        return 10.0


def _modele_libre(models: List[str], cooldown: Dict[str, float], prefer: int = 0) -> Optional[str]:
    """Premier modele disponible a partir de l'indice `prefer`. Attend si le retour est proche ; None si tous les
    quotas sont epuises pour longtemps."""
    k = prefer % len(models)
    order = models[k:] + models[:k]
    while True:
        now = time.time()
        back = {m: max(cooldown.get(m, 0), _ia_pause.get(m, 0)) for m in order}
        for m in order:
            if back[m] <= now:
                return m
        wait = min(back.values()) - now
        if wait > 150:
            return None
        time.sleep(max(0.5, min(30.0, wait)))


def _translate_lines(lines: List[str], target: str, key: str, cooldown: Dict[str, float], prefer: int = 0) -> List[str]:
    """Traduit une liste de lignes ; renvoie autant de lignes, dans le meme ordre. Chaque ligne porte un numero :
    si le modele en oublie, seules les lignes manquantes sont redemandees."""
    import requests
    system = (
        f"You are a professional subtitle translator. Translate every line into {TRANSLATE_TARGETS[target]}. "
        "The input is a JSON object: each key is a line number, each value a consecutive fragment of the same video "
        "transcript. Use the surrounding lines for context, but translate only what each line says: never move words "
        "from one line to another. "
        "The source can be any language, including Arabic dialects (such as Algerian Darija) "
        "mixed with French or English: translate the meaning naturally, not word by word. "
        "Speech recognition can mishear a word: when the context makes the intended word obvious, translate that word. "
        "Keep names, brands and numbers. A line already in the target language is copied as is. "
        'No notes, no explanations. Reply with one JSON object that has exactly the same keys: {"1": "...", "2": "..."}'
    )
    done: Dict[int, str] = {}
    last_error, attempts, size = None, 0, len(lines)
    while attempts < 8:
        missing = [i for i in range(len(lines)) if i not in done]
        if not missing:
            return [done[i] for i in range(len(lines))]
        todo = {str(i + 1): lines[i] for i in missing[:size]}
        model = _modele_libre(TRANSLATE_MODELS, cooldown, prefer)
        if model is None:
            break
        attempts += 1
        payload = {'model': model, 'temperature': 0.2, 'response_format': {'type': 'json_object'},
                   'messages': [{'role': 'system', 'content': system},
                                {'role': 'user', 'content': json.dumps(todo, ensure_ascii=False)}]}
        if model.startswith('openai/gpt-oss'):
            payload['reasoning_effort'] = 'low'
        try:
            r = requests.post(GROQ_CHAT, headers={'Authorization': f'Bearer {key}'}, json=payload, timeout=120)
        except requests.RequestException as exc:
            last_error = exc
            cooldown[model] = time.time() + 5
            continue
        if r.status_code == 429:
            wait = _attente(r)
            _ia_pause[model] = time.time() + wait + 0.5
            attempts -= 1          # simple attente de quota, pas un echec
            continue
        if r.status_code != 200:
            last_error = RuntimeError(f"Groq HTTP {r.status_code} : {r.text[:200]}")
            cooldown[model] = time.time() + 30
            size = max(4, size // 2)
            continue
        try:
            out = json.loads(r.json()['choices'][0]['message']['content'])
        except Exception as exc:
            last_error = exc
            prefer += 1
            size = max(4, size // 2)             # reponse coupee en route : un lot plus petit
            continue
        before = len(done)
        if isinstance(out, dict):
            for k, v in out.items():
                if k in todo and isinstance(v, (str, int, float)) and clean_text(str(v)):
                    done[int(k) - 1] = clean_text(str(v))
        last_error = RuntimeError("reponse de traduction incomplete")
        prefer += 1
        if len(done) - before >= len(todo) / 2:
            attempts -= 1                        # on avance : ce n'est pas un echec
        elif len(done) == before:
            size = max(4, size // 2)
    if len(done) >= max(1, len(lines) * 0.9):    # une ligne recalcitrante reste dans la langue d'origine
        return [done.get(i, lines[i]) for i in range(len(lines))]
    raise TranslationUnavailable(str(last_error or 'quota de traduction epuise'))


def translate_transcript(segments: List[Dict[str, Any]], target: str, on_progress=None) -> Dict[str, Any]:
    """
    Traduit les segments (horodatages conserves) ; renvoie les memes champs qu'une
    transcription (texte, segments, resume, sous-titres, statistiques).
    """
    key = groq_api_key()
    if not key:
        raise TranslationUnavailable("pas de cle Groq")
    report = on_progress or (lambda stage, fraction=None, **info: None)
    segs = [s for s in segments if clean_text(s.get('text'))]

    batches, cur, size = [], [], 0
    for s in segs:
        n = _est_tokens(s['text']) + 6           # numero, guillemets et virgule
        if cur and (size + n > TRANSLATE_BATCH_TOKENS or len(cur) >= TRANSLATE_BATCH_LINES):
            batches.append(cur)
            cur, size = [], 0
        cur.append(s)
        size += n
    if cur:
        batches.append(cur)

    # Un lot par modele en meme temps : chacun a son propre quota par minute
    from concurrent.futures import ThreadPoolExecutor, as_completed
    cooldown: Dict[str, float] = {}
    report('translate', 0.0)
    translated: Dict[int, List[str]] = {}
    pool = ThreadPoolExecutor(max_workers=len(TRANSLATE_MODELS), thread_name_prefix='lot')
    try:
        futures = {pool.submit(_translate_lines, [clean_text(s['text']) for s in batch], target, key, cooldown, i): i
                   for i, batch in enumerate(batches)}
        for f in as_completed(futures):
            translated[futures[f]] = f.result()
            report('translate', len(translated) / len(batches))
    finally:
        pool.shutdown(wait=True, cancel_futures=True)

    out_segments = []
    for i, batch in enumerate(batches):
        for s, text in zip(batch, translated[i]):
            start = float(s.get('start') or 0)
            end = float(s.get('end') if s.get('end') is not None else start + float(s.get('duration') or 2))
            out_segments.append({'start': round(start, 3), 'end': round(end, 3), 'duration': round(end - start, 2),
                                 'start_formatted': format_seconds(start), 'text': text or clean_text(s['text'])})

    full_text = " ".join(s['text'] for s in out_segments)
    return {'language': target, **build_text_fields(full_text, out_segments)}


# =====================================================================
# Outils IA sur la transcription (resume, fiche, quiz, chapitres...)
# =====================================================================
# Plan gratuit Groq : ~8 000 tokens par minute ET par requete pour chaque modele.
# Une longue video est donc lue par morceaux (notes), puis l'outil travaille sur les notes.
AI_MODELS = ['openai/gpt-oss-120b', 'qwen/qwen3.8-27b', 'openai/gpt-oss-20b']
AI_SINGLE_TOKENS = 3400      # au-dela : lecture par morceaux
AI_CHUNK_TOKENS = 3000
AI_LANG_NAMES = dict(TRANSLATE_TARGETS)

# Consigne de chaque outil. Sortie en Markdown simple (titres ##, listes -, gras **), sauf le quiz (JSON).
AI_ACTIONS = {
    'summary': (
        "Write a clear summary of the video for someone who has not watched it.\n"
        "Format:\n## In brief\n2 to 4 sentences: what the video is about and its main message.\n"
        "## Key points\n5 to 8 bullet points, each a full, concrete idea (facts, numbers, arguments), with the "
        "[mm:ss] timestamp where it is said.\n## Takeaway\nOne or two sentences: the conclusion or takeaway."),
    'study': (
        "Turn the video into a revision sheet for a student preparing an exam.\n"
        "Format:\n## Topic\nOne sentence.\n## Key concepts\nBullet list: each key concept in **bold** "
        "followed by a precise explanation.\n## Definitions\nBullet list of terms and their definitions (only those "
        "present or clearly implied in the video).\n## Examples and figures\nExamples, formulas, dates, numbers "
        "mentioned, with [mm:ss].\n## Takeaway\n3 to 5 bullets to memorise.\n## Possible exam questions\n"
        "3 to 5 likely exam questions (no answers)."),
    'explain': (
        "Explain the content of the video simply, as to a curious 15-year-old or to a friend who has not seen it. "
        "Short paragraphs, everyday words, one concrete analogy if useful. Start with a one-sentence answer to "
        "'what is this video about?', then explain the main ideas in logical order, then end with "
        "'## In one sentence' and a single-sentence takeaway."),
    'outline': (
        "Write a detailed, hierarchical outline of the video (like a course plan).\n"
        "Use ## for main parts (with the [mm:ss] where each part starts) and - bullets (with nested '  - ' "
        "sub-bullets) for sub-points. Cover the whole video in order."),
    'chapters': (
        "Create YouTube chapters for the video description.\n"
        "Output ONLY lines in the form 'mm:ss Title' (or 'h:mm:ss Title' after one hour), one per line, in "
        "chronological order. The first line MUST be '00:00 ...'. 4 to 15 chapters, at least 10 seconds apart, "
        "titles short (2 to 7 words) and descriptive. Use only timestamps that exist in the transcript."),
    'article': (
        "Rewrite the video as a well-structured blog article (not a transcript): an engaging # title, a short "
        "introduction, 3 to 6 ## sections with clear paragraphs, and a conclusion. Keep the speaker's facts and "
        "ideas, remove filler words and repetitions. Do not invent anything."),
    'social': (
        "Write social media posts that promote the ideas of the video.\n"
        "## LinkedIn\nA post of 120 to 200 words with a strong first line, short paragraphs and 3 hashtags.\n"
        "## X (Twitter)\nA thread of 4 to 6 numbered tweets, each under 270 characters.\n"
        "## Instagram / TikTok\nA caption of 2 to 4 lines with emojis and 5 hashtags.\nDo not invent facts."),
    'steps': (
        "The video is a tutorial, a recipe or a procedure. Extract it as a practical guide.\n"
        "## What you need\nBullet list of ingredients, tools, materials or prerequisites with quantities if said.\n"
        "## Steps\nNumbered steps (1. 2. 3.), each an action with details and the [mm:ss] timestamp.\n"
        "## Tips\nTips and warnings mentioned. If the video is not a procedure, describe the actions or advice "
        "it gives as steps anyway."),
    'quotes': (
        "Pick the 6 to 10 most important or striking sentences said in the video, quoted word for word in the "
        "original language of the transcript (do not translate the quotes themselves, do not correct or shorten them), each as:\n"
        "- \"quote\" [mm:ss] — one short line of context in the output language."),
    'ask': (
        "Answer the user's last question using only the video transcript. Start directly with the answer. Be precise and "
        "complete but short: a few sentences, or a short list when the question asks for several items. Cite the [mm:ss] "
        "timestamps that support your answer. If the video does not contain the answer, say so clearly and say "
        "what the video does cover. Write in the language of the question."),
    'clean': (
        "You are a careful copy editor. Turn this raw speech transcript into a text that is pleasant to read, in the SAME "
        "language and the SAME dialect: never translate, and never turn a dialect into the standard language (Algerian Darija "
        "stays Darija, French words said in Arabic speech stay). This is not a summary: keep every idea, example and figure, "
        "in the same order, with the speaker's own words; the result is almost as long as the original.\n"
        "Do: add punctuation and capital letters, group sentences into paragraphs, remove hesitations, false starts and "
        "words repeated by accident, fix a misheard word only when the context leaves no doubt, and put a short ## heading "
        "each time the subject really changes (not more than one every three paragraphs).\n"
        "Do not: add ideas, comments, timestamps, or a conclusion. Reply with the edited text only."),
    'clips': (
        "You choose the passages of a video that would work best on their own as short vertical videos (Reels, TikTok, "
        "Shorts). Pick 3 to 6 passages, fewer if the video is short. Each one lasts 15 to 75 seconds, begins where a "
        "sentence begins, makes sense for someone who has seen nothing else, and carries one strong idea, story, figure or "
        "piece of advice. Avoid greetings, calls to subscribe and passages that depend on what came before. Best one first.\n"
        'Reply with JSON only: {"clips": [{"start": "mm:ss", "end": "mm:ss", "title": "8 words at most", '
        '"hook": "text to display during the first 3 seconds, 10 words at most", '
        '"why": "one sentence: what makes people stay"}]}. '
        '"start" and "end" are timestamps that exist in the transcript.'),
    'quiz': (
        "Create a multiple-choice quiz of 8 questions that tests understanding of the video (not trivia about "
        "the speaker). Each question has 4 plausible choices and exactly one correct answer.\n"
        'Reply with JSON only: {"questions": [{"q": "...", "choices": ["...", "...", "...", "..."], '
        '"answer": 0, "explain": "one sentence explanation with [mm:ss]"}]} ("answer" is the index of the '
        'correct choice, vary its position).'),
    'cards': (
        "Create 12 flashcards to memorise the content of the video (fewer if it is very short). Front: one precise "
        "question or term. Back: a short, complete answer (one or two sentences) that can be understood on its own. "
        "Cover the key concepts, definitions, dates and figures of the whole video, one idea per card, no duplicates, "
        "no question about the speaker.\n"
        'Reply with JSON only: {"cards": [{"front": "...", "back": "..."}]}'),
}


class AIUnavailable(Exception):
    """Pas de cle Groq, ou quotas de l'IA epuises."""


def _est_tokens(text: str) -> int:
    arabic = sum(1 for c in text if '؀' <= c <= 'ۿ')
    return int(arabic / 2.2 + (len(text) - arabic) / 3.6) + 1


def _groq_chat(messages: list, cooldown: Dict[str, float], json_mode: bool = False,
               max_tokens: int = 2000, prefer: int = 0) -> str:
    """Appel aux modeles de langage Groq avec rotation entre modeles quand un quota est atteint.
    prefer : modele essaye en premier (indice dans AI_MODELS), pour repartir des appels simultanes."""
    import requests
    key = groq_api_key()
    if not key:
        raise AIUnavailable("pas de cle Groq")
    attempts, last_error = 0, None
    while attempts < 10:
        model = _modele_libre(AI_MODELS, cooldown, prefer)
        if model is None:
            break
        attempts += 1
        payload = {'model': model, 'messages': messages, 'temperature': 0.3,
                   'max_completion_tokens': max_tokens}
        if json_mode:
            payload['response_format'] = {'type': 'json_object'}
        if model.startswith('openai/gpt-oss'):
            payload['reasoning_effort'] = 'low'
        try:
            r = requests.post(GROQ_CHAT, headers={'Authorization': f'Bearer {key}'}, json=payload, timeout=180)
        except requests.RequestException as exc:
            last_error, cooldown[model] = exc, time.time() + 5
            continue
        if r.status_code == 429:
            _ia_pause[model] = time.time() + _attente(r) + 0.5
            attempts -= 1
            continue
        if r.status_code == 413:          # requete trop grosse pour ce modele
            last_error, cooldown[model] = RuntimeError("requete trop grosse"), time.time() + 86400
            continue
        if r.status_code != 200:
            last_error, cooldown[model] = RuntimeError(f"Groq HTTP {r.status_code} : {r.text[:200]}"), time.time() + 20
            continue
        try:
            content = (r.json()['choices'][0]['message'].get('content') or '').strip()
        except Exception as exc:
            last_error = exc
            continue
        if content:
            return re.sub(r'^<think>.*?</think>\s*', '', content, flags=re.S)
        prefer += 1                       # reponse vide : un autre modele
    raise AIUnavailable(str(last_error or 'quotas IA epuises'))


def _timed_lines(segments: List[Dict[str, Any]]) -> List[str]:
    """Une ligne '[mm:ss] texte' par bloc d'environ 20 s (moins de tokens que segment par segment)."""
    lines, cur, start = [], [], None
    for s in segments:
        text = clean_text(s.get('text'))
        if not text:
            continue
        if start is None:
            start = float(s.get('start') or 0)
        cur.append(text)
        if float(s.get('end') or s.get('start') or 0) - start >= 20 or sum(len(x) for x in cur) > 400:
            lines.append(f"[{format_seconds(start)}] {' '.join(cur)}")
            cur, start = [], None
    if cur:
        lines.append(f"[{format_seconds(start or 0)}] {' '.join(cur)}")
    return lines


def _chunks(lines: List[str], limit: int) -> List[str]:
    out, cur, size = [], [], 0
    for line in lines:
        n = _est_tokens(line)
        if cur and size + n > limit:
            out.append('\n'.join(cur))
            cur, size = [], 0
        cur.append(line)
        size += n
    if cur:
        out.append('\n'.join(cur))
    return out


class AITooLong(Exception):
    """Texte trop long pour etre remis au propre en une fois."""


# ---- Verifications faites sans IA sur ce que l'IA renvoie
_ALEF = str.maketrans({'أ': 'ا', 'إ': 'ا', 'آ': 'ا', 'ى': 'ي', 'ة': 'ه', 'ؤ': 'و', 'ئ': 'ي', 'ـ': None})


def _mots(text: str) -> List[str]:
    """Mots compares sans accents, voyelles arabes ni variantes d'alef."""
    import unicodedata
    text = unicodedata.normalize('NFD', str(text or '').lower().translate(_ALEF))
    return re.findall(r'\w+', ''.join(c for c in text if not unicodedata.combining(c)))


def _secondes(stamp) -> Optional[float]:
    m = re.fullmatch(r'\[?(?:(\d{1,2}):)?(\d{1,3}):(\d{2})\]?', str(stamp or '').strip())
    return int(m[1] or 0) * 3600 + int(m[2]) * 60 + int(m[3]) if m else None


def _fin(segments: List[Dict[str, Any]]) -> float:
    return max((float(x.get('end') or x.get('start') or 0) for x in segments), default=0.0)


def _sans_faux_temps(md: str, segments: List[Dict[str, Any]]) -> str:
    """Horodatages en [mm:ss] (certains modeles ecrivent des crochets chinois), sans ceux qui tombent apres la fin."""
    end = _fin(segments) + 2
    md = re.sub(r'【\s*([\d:\s,;‑–—-]+?)\s*】', r' [\1]', md)
    md = re.sub(r'\[((?:\d{1,2}:)?\d{1,3}:\d{2})(?:\s*[,;]\s*((?:\d{1,2}:)?\d{1,3}:\d{2}))+\]',
                lambda m: ' '.join(f'[{x}]' for x in re.findall(r'[\d:]+', m[0])), md)
    md = re.sub(r'\s?\[((?:\d{1,2}:)?\d{1,3}:\d{2})(?:\s*[‑–—-]\s*[\d:]+)?\]',
                lambda m: m[0] if (_secondes(m[1]) or 0) <= end else '', md)
    return re.sub(r'(\S) {2,}\[', r'\1 [', md)


def _citations_verifiees(md: str, segments: List[Dict[str, Any]]) -> str:
    """Garde les citations vraiment dites dans la video et corrige leur horodatage ; les autres sont retirees."""
    from difflib import SequenceMatcher
    words, times = [], []
    for x in segments:
        w = _mots(x.get('text'))
        begin, length = float(x.get('start') or 0), max(0.0, float(x.get('end') or x.get('start') or 0) - float(x.get('start') or 0))
        words += w
        times += [begin + length * i / len(w) for i in range(len(w))]
    places: Dict[str, List[int]] = {}
    for i, w in enumerate(words):
        places.setdefault(w, []).append(i)
    out, kept = [], 0
    for line in md.split('\n'):
        m = re.search(r'["“«„](.{8,}?)["”»“](?=\s*(?:\[|[—–-]|$))', line)
        if not m:
            out.append(line)
            continue
        quote = _mots(m[1])
        said = re.search(r'\[((?:\d{1,2}:)?\d{1,3}:\d{2})\]', line)
        near = (_secondes(said[1]) if said else None) or 0
        best, where = 0.0, None
        starts = {p - k for k, w in enumerate(quote[:6]) for p in places.get(w, [])[:400] if p - k >= 0}
        for p in starts:
            window = words[p:p + len(quote)]
            if len(set(window) & set(quote)) < len(set(quote)) * .5:
                continue
            ratio = SequenceMatcher(None, quote, window, autojunk=False).ratio()
            # Phrase dite plusieurs fois : celle qui est la plus proche du moment indique
            if ratio > best + .02 or (where is not None and ratio > best - .02 and abs(times[p] - near) < abs(times[where] - near)):
                best, where = max(best, ratio), p
        if best < .8 or where is None:
            continue
        kept += 1
        line = line.replace(m[0], '“' + re.sub(r'^["“”«»„\s]+|["“”«»„\s]+$', '', m[1]) + '”')
        stamp = f"[{format_seconds(times[where])}]"
        line = re.sub(r'\[(?:\d{1,2}:)?\d{1,3}:\d{2}\]', stamp, line, count=1) if re.search(r'\[\d', line) else f"{line} {stamp}"
        out.append(line)
    return '\n'.join(out).strip() if kept else ''


def _chapitres_valides(md: str, segments: List[Dict[str, Any]]) -> str:
    """Regles de YouTube : le premier chapitre a 00:00, dans l'ordre, au moins 10 s chacun, dans la video."""
    end, found = _fin(segments), []
    for line in md.split('\n'):
        m = re.match(r'\s*(?:[-*]\s*)?\[?((?:\d{1,2}:)?\d{1,3}:\d{2})\]?\s*[-–—:]?\s*(.+)', line)
        at = _secondes(m[1]) if m else None
        if at is not None and at < max(end - 5, 1):
            found.append((at, m[2].strip().strip('*')))
    found.sort(key=lambda x: x[0])
    out = []
    for at, name in found:
        if not out:
            at = 0
        elif at - out[-1][0] < 10:
            continue
        out.append((at, name))
    return '\n'.join(f"{format_seconds(at)} {name}" for at, name in out) if len(out) > 1 else md


def _extraits_valides(found, segments: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """Extraits recales sur les vrais debuts et fins de phrases, sans doublon."""
    segs = [x for x in segments if clean_text(x.get('text'))]
    ended = [bool(re.search(r'[.!?…؟。！？][\s"”»)\]]*$', x['text'])) for x in segs]      # le segment finit une phrase

    def begin(i: int) -> float:
        return float(segs[i].get('start') or 0)

    def finish(i: int) -> float:
        return float(segs[i].get('end') or segs[i].get('start') or 0)

    out = []
    for c in found if isinstance(found, list) else []:
        if not isinstance(c, dict):
            continue
        a, b = _secondes(c.get('start')), _secondes(c.get('end'))
        if a is None or b is None or b <= a or not clean_text(str(c.get('title') or '')):
            continue
        # Un debut ou une fin de phrase a moins de 10 s vaut mieux que l'instant exact donne par l'IA
        first = min(range(len(segs)), key=lambda i: abs(begin(i) - a) + (0 if not i or ended[i - 1] else 10))
        last = min(range(first, len(segs)), key=lambda i: abs(finish(i) - b) + (0 if ended[i] else 10)
                   + (1000 if finish(i) - begin(first) > 95 else 0))
        start, stop = begin(first), finish(last)
        if stop - start < 6 or any(start < x['end'] - 3 and stop > x['start'] + 3 for x in out):
            continue
        out.append({'start': round(start, 2), 'end': round(stop, 2), 'title': clean_text(str(c['title'])),
                    'hook': clean_text(str(c.get('hook') or '')), 'why': clean_text(str(c.get('why') or '')),
                    'text': clean_text(' '.join(x['text'] for x in segs[first:last + 1]))})
    return out


def _en_parallele(work, count: int, done=None) -> list:
    """work(0..count-1), un modele different a la fois ; resultats dans l'ordre."""
    from concurrent.futures import ThreadPoolExecutor
    finished = []

    def one(i: int):
        out = work(i)
        finished.append(i)
        return out

    with ThreadPoolExecutor(max_workers=len(AI_MODELS), thread_name_prefix='ia') as pool:
        futures = [pool.submit(one, i) for i in range(count)]
        out = []
        for f in futures:
            out.append(f.result())
            if done:
                done(len(finished) / (count + 1))
    return out


# ---- Lecture d'une longue video
def _lire(lines: List[str], lang_name: str, cooldown: Dict[str, float], report) -> str:
    """Notes denses et horodatees sur toute la video. Elles servent a tous les outils : le navigateur les garde avec la
    transcription et les renvoie, un deuxieme outil n'a donc plus rien a relire (une heure de video = 6 appels sur 300 par jour)."""
    # Les morceaux sont lus en parallele, un modele different pour chacun (chaque modele a son
    # propre quota par minute) : 3 fois plus rapide qu'un morceau apres l'autre.
    parts = _chunks(lines, AI_CHUNK_TOKENS)

    def read_part(i: int) -> str:
        return _groq_chat([
            {'role': 'system', 'content': (
                "You read one part of a long video transcript and write dense notes that another assistant will use later "
                "to write a summary, a study sheet, a quiz, chapters, a tutorial, an article, or to answer questions.\n"
                "Notes rules: bullet points in " + lang_name + ", in the order of the video, each starting with its [mm:ss] "
                "timestamp. Keep every important idea, argument, definition, example, number, date, name, step and quantity; "
                "write «NEW TOPIC» before a bullet where the subject changes; copy the two strongest sentences word for word, "
                "in the original language, between quotation marks. Maximum about 350 words. No introduction.")},
            {'role': 'user', 'content': f"Part {i + 1}/{len(parts)}:\n{parts[i]}"}], cooldown,
            max_tokens=1200, prefer=i)

    text = '\n\n'.join(_en_parallele(read_part, len(parts), lambda x: report('read', x)))
    # Notes encore trop longues (video tres longue) : on les condense, trois fois au plus
    for _ in range(3):
        if _est_tokens(text) <= AI_SINGLE_TOKENS:
            break
        groups = _chunks(text.split('\n'), AI_CHUNK_TOKENS)
        text = '\n\n'.join(_en_parallele(lambda i: _groq_chat([
            {'role': 'system', 'content': "Condense these notes by half, keeping every key point and its "
                                          f"[mm:ss] timestamp, in {lang_name}, as bullet points."},
            {'role': 'user', 'content': groups[i]}], cooldown, max_tokens=1100, prefer=i), len(groups)))
    return _raccourcir(text, AI_SINGLE_TOKENS)


def _raccourcir(text: str, limit: int) -> str:
    """Dernier garde-fou : jamais plus de `limit` tokens, en retirant des lignes reparties dans tout le texte."""
    rows = text.split('\n')
    while len(rows) > 1 and _est_tokens('\n'.join(rows)) > limit:
        rows = [r for i, r in enumerate(rows) if i % 8 != 7]  if len(rows) >= 8 else rows[:-1]
    return '\n'.join(rows)


# ---- Question sur une longue video : les passages utiles, plutot que toute la video relue a chaque question
AI_EXCERPT_TOKENS = 2600


def _chercher(lines: List[str], question: str, history: List[dict], cooldown: Dict[str, float]) -> Optional[str]:
    """Passages de la transcription qui parlent de la question, dans l'ordre de la video. None : question sur
    l'ensemble de la video, ou rien de probant. Un petit modele traduit d'abord la question en mots de la
    transcription (une question en francais sur un cours en darija ne partage aucun mot avec lui)."""
    import math
    middle = len(lines) // 2
    sample = ' '.join(lines[:3] + lines[middle:middle + 2])[:1400]
    before = ''.join(f"\nEarlier question: {h['q']}" for h in history[-2:])
    try:
        plan = json.loads(_groq_chat([
            {'role': 'system', 'content': (
                "You prepare a keyword search in a video transcript. Reply with JSON only: "
                '{"scope": "precise" | "whole", "terms": ["..."]}. '
                'scope is "whole" only when the question is about the video in general (its subject, a summary, the main ideas, '
                'the opinion of the speaker overall); otherwise "precise". '
                "terms: 12 to 20 single words likely to be SAID in the passages that answer the question, written in the language, "
                "dialect and script of the transcript sample: the key words, their synonyms, singular and plural, dialect forms, "
                "and foreign words as they are spelled in the sample. No stop words.")},
            {'role': 'user', 'content': f"Transcript sample:\n{sample}\n{before}\nQuestion: {question}"}],
            cooldown, json_mode=True, max_tokens=700, prefer=2))
    except (ValueError, TypeError):
        return None
    if not isinstance(plan, dict) or plan.get('scope') == 'whole':
        return None
    terms = {w for t in (plan.get('terms') or []) if isinstance(t, str) for w in _mots(t) if len(w) > 2}
    terms |= {w for w in _mots(question) if len(w) > 3}
    rows = [_mots(re.sub(r'^\[[\d:]+\]', '', x)) for x in lines]

    def has(row: List[str], term: str) -> bool:      # « équations » trouve « équation », « الدرس » trouve « درس »
        root = term[:max(4, len(term) - 2)] if len(term) > 4 else term
        return any(w.startswith(root) or (w.startswith('ال') and w[2:].startswith(root)) for w in row)

    hits = {t: [i for i, row in enumerate(rows) if has(row, t)] for t in terms}
    score = [0.0] * len(rows)
    for t, where in hits.items():
        if where and len(where) <= max(3, len(rows) * .4):       # un mot present partout ne distingue rien
            for i in where:
                score[i] += math.log(1 + len(rows) / len(where))
    if not any(score):
        return None
    near = [score[i] + .35 * ((score[i - 1] if i else 0) + (score[i + 1] if i + 1 < len(rows) else 0)) for i in range(len(rows))]
    chosen, size = set(), 0
    for i in sorted(range(len(rows)), key=lambda k: -near[k]):
        if near[i] <= 0:
            break
        for j in (i, i - 1, i + 1):
            if 0 <= j < len(rows) and j not in chosen:
                n = _est_tokens(lines[j])
                if size + n > AI_EXCERPT_TOKENS:
                    break
                chosen.add(j)
                size += n
    out, last = [], None
    for i in sorted(chosen):
        if last is not None and i != last + 1:
            out.append('(...)')
        out.append(lines[i])
        last = i
    return '\n'.join(out)


def _repondre(question: str, history: List[dict], common: str, task: str, source: str,
              cooldown: Dict[str, float], excerpts: bool) -> Tuple[str, List[str]]:
    """Reponse a une question et trois suites possibles."""
    rules = ("\n\nAfter the answer, on a last separate line, write @@ followed by 3 short follow-up questions (under 10 words each) "
             "that this video can answer, separated by | and in the same language.")
    if excerpts:
        rules += ("\nYou only see the excerpts related to the question, not the whole video. If they do not contain the answer, "
                  "reply with the single word NOT_FOUND.")
    messages = [{'role': 'system', 'content': common + "\n\nTask:\n" + task + rules}, {'role': 'user', 'content': source}]
    if history:
        messages.append({'role': 'assistant', 'content': "I have read it. What would you like to know?"})
        for h in history:
            messages += [{'role': 'user', 'content': h['q']}, {'role': 'assistant', 'content': h['a']}]
        messages.append({'role': 'user', 'content': question})
    else:
        messages[1]['content'] += f"\n\nQuestion: {question}"
    raw = _groq_chat(messages, cooldown, max_tokens=1500)
    if 'NOT_FOUND' in raw[:40]:
        return '', []
    answer, _, rest = raw.partition('@@')
    ideas = [clean_text(re.sub(r'^\s*(?:\d+[.)]|[-*•])\s*', '', x)) for x in re.split(r'[|\n]', rest.replace('@@', '|'))]
    return answer.strip(), [x for x in ideas if 5 < len(x) < 110][:3]


# ---- Texte mis au propre
CLEAN_CHUNK_TOKENS = 2100
CLEAN_MAX_PARTS = 18


def _mettre_au_propre(segments: List[Dict[str, Any]], title: str, cooldown: Dict[str, float], report) -> str:
    """Toute la transcription, ponctuee et decoupee en paragraphes titres, dans sa langue."""
    rows = [re.sub(r'^\[[\d:]+\]\s*', '', x) for x in _timed_lines(segments)]
    parts = _chunks(rows, CLEAN_CHUNK_TOKENS)
    if len(parts) > CLEAN_MAX_PARTS:
        raise AITooLong()

    def one(i: int) -> str:
        system = AI_ACTIONS['clean'] + (f"\nThe video is titled “{title[:150]}”." if title else '')
        if len(parts) > 1:
            system += (f"\nThis is part {i + 1} of {len(parts)}: begin and end exactly where this part begins and ends."
                       + (f" The previous part ended with: “{parts[i - 1][-160:]}”. Do not repeat it." if i else ''))
        best = ''
        for attempt in range(2):
            text = _groq_chat([{'role': 'system', 'content': system}, {'role': 'user', 'content': parts[i]}],
                              cooldown, max_tokens=3900, prefer=i + attempt)
            best = max(best, text, key=len)
            if len(best) > len(parts[i]) * .6:   # plus court : le modele a resume au lieu de corriger, on redemande
                break
        return best.strip()

    out = _en_parallele(one, len(parts), lambda x: report('read', x))
    return re.sub(r'^#(?=\s)', '##', '\n\n'.join(out), flags=re.M)


def ai_action(segments: List[Dict[str, Any]], action: str, out_lang: str, title: str = '',
              question: str = '', on_progress=None, history: Optional[List[dict]] = None,
              notes: str = '') -> Dict[str, Any]:
    """
    Applique un outil IA a la transcription. Renvoie {'action','lang','format','content'}
    ('format' : 'markdown', 'quiz', 'cards' ou 'clips', avec content = liste).
    history : echanges precedents [{'q','a'}] pour une question. notes : lecture deja faite de cette longue video dans
    la meme langue ; quand elle est faite ici, elle est rendue dans 'notes' pour l'outil suivant.
    Une reponse a une question porte aussi 'suggestions'.
    """
    if action not in AI_ACTIONS:
        raise ValueError("outil inconnu")
    report = on_progress or (lambda stage, fraction=None, **info: None)
    lang_name = AI_LANG_NAMES.get(out_lang, 'English')
    cooldown: Dict[str, float] = {}
    lines = _timed_lines(segments)
    if not lines:
        raise ValueError("transcription vide")
    text = '\n'.join(lines)
    task = AI_ACTIONS[action]
    result = {'action': action, 'lang': out_lang, 'format': 'markdown'}
    report('read', 0.0)
    if action == 'clean':
        return {**result, 'content': _mettre_au_propre(segments, title, cooldown, report)}

    voice = (f"Write your whole answer in {lang_name}, including every section title: the section titles given in "
             f"the format below are only placeholders in English and MUST be translated into {lang_name}. ") if action != 'ask' else ''
    common = (
        f"You are an expert assistant working on the transcript of a video{f' titled “{title[:150]}”' if title else ''}. "
        + voice + "The transcript may be in another language or in an Arabic dialect "
        "(Darija...): understand it fully. It comes from speech recognition: a word that makes no sense was probably misheard. "
        "Lines start with [mm:ss] timestamps; when asked, cite them exactly "
        "as [mm:ss]. Never invent information that is not in the video. No preamble, no closing remarks, "
        "no tables, no HTML.")
    past = [{'q': clean_text(str(h.get('q') or ''))[:500], 'a': str(h.get('a') or '')[:900]}
            for h in (history or [])[-3:] if h.get('q') and h.get('a')]
    question = question.strip()[:500]
    is_long = _est_tokens(text) > AI_SINGLE_TOKENS - (900 if past else 0)

    if action == 'ask' and is_long:
        excerpts = _chercher(lines, question, past, cooldown)
        if excerpts:
            report('write', None)
            answer, ideas = _repondre(question, past, common, task, "Excerpts of the transcript:\n" + excerpts, cooldown, True)
            if answer:
                return {**result, 'content': _sans_faux_temps(answer, segments), 'suggestions': ideas}

    if action == 'quotes' and is_long:
        # Des citations se choisissent dans le texte exact, pas dans des notes (sauf tres longue video)
        parts = _chunks(lines, AI_CHUNK_TOKENS)
        if len(parts) <= 5 or not notes.strip():
            count = max(2, round(8 / len(parts)))
            system = common + "\n\nTask:\n" + task.replace('6 to 10', str(count)) + "\nYou see one part of the video."
            found = _en_parallele(lambda i: _groq_chat([
                {'role': 'system', 'content': system}, {'role': 'user', 'content': "Transcript:\n" + parts[i]}],
                cooldown, max_tokens=900, prefer=i), len(parts), lambda x: report('read', x))
            checked = _citations_verifiees('\n'.join(found), segments)
            if checked:
                return {**result, 'content': checked}

    if is_long:
        text = _raccourcir(notes.strip(), AI_SINGLE_TOKENS) if notes.strip() else _lire(lines, lang_name, cooldown, report)
        result['notes'] = text
        source = "Notes taken while reading the whole video (in order):\n" + text
    else:
        source = "Transcript:\n" + text

    report('write', None)
    if action == 'ask':
        answer, ideas = _repondre(question, past, common, task, source, cooldown, False)
        if not answer:
            raise AIUnavailable("reponse vide")
        return {**result, 'content': _sans_faux_temps(answer, segments), 'suggestions': ideas}

    messages = [{'role': 'system', 'content': common + "\n\nTask:\n" + task}, {'role': 'user', 'content': source}]
    if action in ('quiz', 'cards', 'clips'):
        name = {'quiz': 'questions'}.get(action, action)
        for attempt in range(2):                 # reponse illisible : une seconde chance avec un autre modele
            try:
                found = json.loads(_groq_chat(messages, cooldown, json_mode=True, max_tokens=2600, prefer=attempt)).get(name) or []
            except (ValueError, AttributeError):
                found = []
            clean = {'quiz': _quiz_valide, 'cards': _cartes_valides}[action](found) if action != 'clips' \
                else _extraits_valides(found, segments)
            if clean:
                return {**result, 'format': action, 'content': clean}
        raise AIUnavailable(f"{action} illisible")

    content = _sans_faux_temps(_groq_chat(messages, cooldown, max_tokens=2600), segments)
    if action == 'quotes':
        checked = _citations_verifiees(content, segments)
        if not checked:                          # rien de retrouve mot pour mot : un autre modele
            checked = _citations_verifiees(_groq_chat(messages, cooldown, max_tokens=2600, prefer=1), segments)
        if not checked:
            raise AIUnavailable("aucune citation retrouvee dans la video")
        content = checked
    elif action == 'chapters':
        content = _chapitres_valides(content, segments)
    return {**result, 'content': _localize_headings(content, out_lang)}


def _quiz_valide(questions) -> List[Dict[str, Any]]:
    clean = []
    for q in questions if isinstance(questions, list) else []:
        if not isinstance(q, dict):
            continue
        choices = [clean_text(str(c)) for c in (q.get('choices') or [])][:4]
        try:
            answer = int(q.get('answer'))
        except (TypeError, ValueError):
            continue
        if clean_text(q.get('q')) and len(choices) >= 2 and 0 <= answer < len(choices):
            clean.append({'q': clean_text(q['q']), 'choices': choices, 'answer': answer,
                          'explain': clean_text(q.get('explain'))})
    return clean


def _cartes_valides(found) -> List[Dict[str, str]]:
    clean, seen = [], set()
    for c in found if isinstance(found, list) else []:
        if not isinstance(c, dict):
            continue
        front, back = clean_text(str(c.get('front') or '')), clean_text(str(c.get('back') or ''))
        if front and back and front.lower() not in seen:
            seen.add(front.lower())
            clean.append({'front': front, 'back': back})
    return clean[:20]


# Titres de section des consignes : le modèle les laisse parfois en anglais malgré la consigne.
_HEADINGS = {
    'ar': {'In brief': 'باختصار', 'Key points': 'النقاط الأساسية', 'Takeaway': 'الخلاصة', 'Topic': 'الموضوع',
           'Key concepts': 'المفاهيم الأساسية', 'Definitions': 'التعريفات', 'Examples and figures': 'أمثلة وأرقام',
           'Possible exam questions': 'أسئلة امتحان محتملة', 'In one sentence': 'في جملة واحدة',
           'What you need': 'ما تحتاجه', 'Steps': 'الخطوات', 'Tips': 'نصائح'},
    'fr': {'In brief': 'En bref', 'Key points': 'Points clés', 'Takeaway': 'À retenir', 'Topic': 'Sujet',
           'Key concepts': 'Concepts clés', 'Definitions': 'Définitions', 'Examples and figures': 'Exemples et chiffres',
           'Possible exam questions': "Questions d'examen possibles", 'In one sentence': 'En une phrase',
           'What you need': 'Ce qu’il faut', 'Steps': 'Étapes', 'Tips': 'Conseils'},
}


def _localize_headings(md: str, lang: str) -> str:
    names = _HEADINGS.get(lang)
    if not names:
        return md
    return re.sub(r'^(#{1,4}\s*)([A-Za-z][A-Za-z /]*?)\s*:?\s*$',
                  lambda m: m.group(1) + names.get(m.group(2).strip(), m.group(2)), md, flags=re.M)


# Échantillons de démonstration pré-configurés pour test instantané
SAMPLE_DEMOS = {
    'youtube': {
        'status': 'success',
        'metadata': {
            'platform': 'youtube',
            'type': 'short',
            'id': 'bio_demo',
            'title': "La photosynthèse expliquée en 1 minute",
            'author': '@prof.sciences',
            'thumbnail': 'https://images.unsplash.com/photo-1502082553048-f009c37129b9?w=800&auto=format&fit=crop&q=80',
            'duration': 58,
            'duration_formatted': '00:58',
            'description': "Un rappel express pour réviser la photosynthèse avant l'examen."
        },
        'platform': 'youtube',
        'language': 'fr',
        'engine': 'auto (API + Whisper)',
        'model': 'base',
        'transcript': "Aujourd'hui on révise la photosynthèse en une minute, parfait avant un contrôle. La plante capte la lumière du soleil grâce à la chlorophylle, le pigment vert de ses feuilles. Avec cette énergie, elle transforme l'eau puisée par les racines et le dioxyde de carbone de l'air. Elle fabrique ainsi du glucose, son carburant, et rejette de l'oxygène, celui que nous respirons. Retenez l'équation : eau plus dioxyde de carbone, avec la lumière, donnent glucose plus oxygène.",
        'segments': [
            {'start': 0.0, 'end': 6.2, 'duration': 6.2, 'start_formatted': '00:00', 'text': "Aujourd'hui on révise la photosynthèse en une minute, parfait avant un contrôle."},
            {'start': 6.3, 'end': 14.5, 'duration': 8.2, 'start_formatted': '00:06', 'text': 'La plante capte la lumière du soleil grâce à la chlorophylle, le pigment vert de ses feuilles.'},
            {'start': 14.6, 'end': 24.1, 'duration': 9.5, 'start_formatted': '00:14', 'text': "Avec cette énergie, elle transforme l'eau puisée par les racines et le dioxyde de carbone de l'air."},
            {'start': 24.2, 'end': 38.0, 'duration': 13.8, 'start_formatted': '00:24', 'text': "Elle fabrique ainsi du glucose, son carburant, et rejette de l'oxygène, celui que nous respirons."},
            {'start': 38.1, 'end': 52.4, 'duration': 14.3, 'start_formatted': '00:38', 'text': "Retenez l'équation : eau plus dioxyde de carbone, avec la lumière, donnent glucose plus oxygène."}
        ],
        'summary': "Rappel express de la photosynthèse : la chlorophylle capte la lumière pour transformer l'eau et le CO2 en glucose, en libérant de l'oxygène.",
        'key_takeaways': [
            "La chlorophylle capte l'énergie lumineuse.",
            "Matières premières : l'eau (racines) et le CO2 (air).",
            "Produits : du glucose pour la plante, de l'oxygène rejeté.",
            "Équation : 6 CO2 + 6 H2O → C6H12O6 + 6 O2."
        ],
        'topics': ["#Biologie", "#Photosynthèse", "#Révision", "#SVT", "#Sciences", "#Bac"],
        'stats': {
            'word_count': 76,
            'reading_time_minutes': 0.4,
            'wpm': 85,
            'processing_time_seconds': 1.2
        },
        'exports': {}
    },
    'instagram': {
        'status': 'success',
        'metadata': {
            'platform': 'instagram',
            'type': 'reel',
            'id': 'reel_mindset_2026',
            'title': 'Comment Construire une Routine Matinale Inarrêtable',
            'author': '@mindset.creators',
            'thumbnail': 'https://images.unsplash.com/photo-1506126613408-eca07ce68773?w=800&auto=format&fit=crop&q=80',
            'duration': 45,
            'duration_formatted': '00:45',
            'description': 'Votre première heure du matin détermine le reste de votre journée. Voici comment l\'optimiser.'
        },
        'platform': 'instagram',
        'language': 'fr',
        'engine': 'whisper (faster-whisper AI)',
        'model': 'base',
        'transcript': "Voici la méthode des 3 blocs que les personnes les plus productives utilisent dès le réveil. Bloc 1 : 20 minutes de mouvement et hydratation. Aucun écran. Bloc 2 : 20 minutes d'apprentissage ou de lecture ciblée. Bloc 3 : 20 minutes sur votre projet le plus important avant que les notifications ne commencent. Essayez cela pendant 7 jours et observez votre clarté mentale.",
        'segments': [
            {'start': 0.0, 'end': 8.5, 'duration': 8.5, 'start_formatted': '00:00', 'text': "Voici la méthode des 3 blocs que les personnes les plus productives utilisent dès le réveil."},
            {'start': 8.6, 'end': 17.2, 'duration': 8.6, 'start_formatted': '00:08', 'text': "Bloc 1 : 20 minutes de mouvement et hydratation. Aucun écran."},
            {'start': 17.3, 'end': 26.0, 'duration': 8.7, 'start_formatted': '00:17', 'text': "Bloc 2 : 20 minutes d'apprentissage ou de lecture ciblée."},
            {'start': 26.1, 'end': 37.8, 'duration': 11.7, 'start_formatted': '00:26', 'text': "Bloc 3 : 20 minutes sur votre projet le plus important avant que les notifications ne commencent."},
            {'start': 37.9, 'end': 44.5, 'duration': 6.6, 'start_formatted': '00:37', 'text': "Essayez cela pendant 7 jours et observez votre clarté mentale."}
        ],
        'summary': "Présentation de la méthode de productivité 20/20/20 pour optimiser la première heure du matin sans distraction numérique.",
        'key_takeaways': [
            "Bloc 1 : Mouvement physique et réhydratation sans écran.",
            "Bloc 2 : Éveil intellectuel par la lecture ou l'apprentissage.",
            "Bloc 3 : Deep work sur la tâche prioritaire avant le flux de notifications.",
            "Test recommandé sur 7 jours consécutifs."
        ],
        'topics': ["#Productivité", "#Routine", "#Mindset", "#Habitudes", "#Focus", "#Santé"],
        'stats': {
            'word_count': 65,
            'reading_time_minutes': 0.4,
            'wpm': 87,
            'processing_time_seconds': 1.1
        },
        'exports': {
            'srt': "1\n00:00:00,000 --> 00:00:08,500\nVoici la méthode des 3 blocs que les personnes les plus productives utilisent dès le réveil.\n\n2\n00:00:08,600 --> 00:00:17,200\nBloc 1 : 20 minutes de mouvement et hydratation. Aucun écran.\n\n3\n00:00:17,300 --> 00:00:26,000\nBloc 2 : 20 minutes d'apprentissage ou de lecture ciblée.\n\n4\n00:00:26,100 --> 00:00:37,800\nBloc 3 : 20 minutes sur votre projet le plus important avant que les notifications ne commencent.\n\n5\n00:00:37,900 --> 00:00:44,500\nEssayez cela pendant 7 jours et observez votre clarté mentale.",
            'vtt': "WEBVTT\n\n00:00:00.000 --> 00:00:08.500\nVoici la méthode des 3 blocs que les personnes les plus productives utilisent dès le réveil.\n\n00:00:08.600 --> 00:00:17.200\nBloc 1 : 20 minutes de mouvement et hydratation. Aucun écran.\n\n00:00:17.300 --> 00:00:26.000\nBloc 2 : 20 minutes d'apprentissage ou de lecture ciblée.\n\n00:00:26.100 --> 00:00:37.800\nBloc 3 : 20 minutes sur votre projet le plus important avant que les notifications ne commencent.\n\n00:00:37.900 --> 00:00:44.500\nEssayez cela pendant 7 jours et observez votre clarté mentale."
        }
    },
    'tiktok': {
        'status': 'success',
        'metadata': {
            'platform': 'tiktok',
            'type': 'video',
            'id': '7123984920182',
            'title': 'Les 3 Nouveautés IA Qui Vont Remplacer 90% des Outils en 2026',
            'author': '@tech_futur_ai',
            'thumbnail': 'https://images.unsplash.com/photo-1618005182384-a83a8bd57fbe?w=800&auto=format&fit=crop&q=80',
            'duration': 52,
            'duration_formatted': '00:52',
            'description': 'Tour d\'horizon des dernières avancées en IA générative et agents autonomes.'
        },
        'platform': 'tiktok',
        'language': 'fr',
        'engine': 'whisper (faster-whisper AI)',
        'model': 'base',
        'transcript': "Tu penses que l'IA a atteint son pic ? Attends de voir ça. Premièrement, les nouveaux modèles de transcription multimodale comprennent désormais les nuances vocales, l'ironie et les accents régionaux avec 99% d'exactitude. Deuxièmement, les agents locaux peuvent désormais coder des applications entières directement depuis votre navigateur sans envoyer vos données sur un serveur externe. Et troisièmement, la génération vidéo temps réel est enfin accessible à tous. Le futur va très vite, reste connecté !",
        'segments': [
            {'start': 0.0, 'end': 6.8, 'duration': 6.8, 'start_formatted': '00:00', 'text': "Tu penses que l'IA a atteint son pic ? Attends de voir ça."},
            {'start': 6.9, 'end': 20.4, 'duration': 13.5, 'start_formatted': '00:06', 'text': "Premièrement, les nouveaux modèles de transcription multimodale comprennent désormais les nuances vocales, l'ironie et les accents régionaux avec 99% d'exactitude."},
            {'start': 20.5, 'end': 34.2, 'duration': 13.7, 'start_formatted': '00:20', 'text': "Deuxièmement, les agents locaux peuvent désormais coder des applications entières directement depuis votre navigateur sans envoyer vos données sur un serveur externe."},
            {'start': 34.3, 'end': 44.0, 'duration': 9.7, 'start_formatted': '00:34', 'text': "Et troisièmement, la génération vidéo temps réel est enfin accessible à tous."},
            {'start': 44.1, 'end': 50.8, 'duration': 6.7, 'start_formatted': '00:44', 'text': "Le futur va très vite, reste connecté !"}
        ],
        'summary': "Synthèse des trois révolutions majeures en intelligence artificielle : transcription vocale ultra-nuancée, agents locaux autonomes et génération vidéo en temps réel.",
        'key_takeaways': [
            "Transcription multimodale avec 99% de précision et détection des intonations.",
            "Exécution d'agents d'ingénierie logicielle directement en local.",
            "Démocratisation de la synthèse vidéo photoréaliste en direct."
        ],
        'topics': ["#IntelligenceArtificielle", "#Tech2026", "#AgentsIA", "#Innovation", "#Futur", "#Whisper"],
        'stats': {
            'word_count': 75,
            'reading_time_minutes': 0.4,
            'wpm': 86,
            'processing_time_seconds': 1.0
        },
        'exports': {
            'srt': "1\n00:00:00,000 --> 00:00:06,800\nTu penses que l'IA a atteint son pic ? Attends de voir ça.\n\n2\n00:00:06,900 --> 00:00:20,400\nPremièrement, les nouveaux modèles de transcription multimodale comprennent désormais les nuances vocales, l'ironie et les accents régionaux avec 99% d'exactitude.\n\n3\n00:00:20,500 --> 00:00:34,200\nDeuxièmement, les agents locaux peuvent désormais coder des applications entières directement depuis votre navigateur sans envoyer vos données sur un serveur externe.\n\n4\n00:00:34,300 --> 00:00:44,000\nEt troisièmement, la génération vidéo temps réel est enfin accessible à tous.\n\n5\n00:00:44,100 --> 00:00:50,800\nLe futur va très vite, reste connecté !",
            'vtt': "WEBVTT\n\n00:00:00.000 --> 00:00:06.800\nTu penses que l'IA a atteint son pic ? Attends de voir ça.\n\n00:00:06.900 --> 00:00:20.400\nPremièrement, les nouveaux modèles de transcription multimodale comprennent désormais les nuances vocales, l'ironie et les accents régionaux avec 99% d'exactitude.\n\n00:00:20.500 --> 00:00:34.200\nDeuxièmement, les agents locaux peuvent désormais coder des applications entières directement depuis votre navigateur sans envoyer vos données sur un serveur externe.\n\n00:00:34.300 --> 00:00:44.000\nEt troisièmement, la génération vidéo temps réel est enfin accessible à tous.\n\n00:00:44.100 --> 00:00:50.800\nLe futur va très vite, reste connecté !"
        }
    },
    'facebook': {
        'status': 'success',
        'metadata': {
            'platform': 'facebook',
            'type': 'reel',
            'id': '1029384756102938',
            'title': 'Le Pain Maison Sans Pétrin en 3 Étapes',
            'author': 'Cuisine Facile',
            'thumbnail': 'https://images.unsplash.com/photo-1509440159596-0249088772ff?w=800&auto=format&fit=crop&q=80',
            'duration': 48,
            'duration_formatted': '00:48',
            'description': 'Un pain croustillant fait maison avec seulement quatre ingrédients.'
        },
        'platform': 'facebook',
        'language': 'fr',
        'engine': 'whisper (faster-whisper AI)',
        'model': 'base',
        'transcript': "Vous n'avez pas de pétrin ? Aucun problème, voici mon pain maison en trois étapes. Étape 1 : mélangez 500 grammes de farine, 350 millilitres d'eau tiède, 7 grammes de levure et une cuillère de sel. Étape 2 : couvrez et laissez lever deux heures, sans pétrir, la pâte travaille toute seule. Étape 3 : enfournez dans une cocotte chaude à 240 degrés, 30 minutes avec le couvercle puis 15 minutes sans. Résultat : une croûte qui craque et une mie bien aérée.",
        'segments': [
            {'start': 0.0, 'end': 5.4, 'duration': 5.4, 'start_formatted': '00:00', 'text': "Vous n'avez pas de pétrin ? Aucun problème, voici mon pain maison en trois étapes."},
            {'start': 5.5, 'end': 17.8, 'duration': 12.3, 'start_formatted': '00:05', 'text': "Étape 1 : mélangez 500 grammes de farine, 350 millilitres d'eau tiède, 7 grammes de levure et une cuillère de sel."},
            {'start': 17.9, 'end': 27.6, 'duration': 9.7, 'start_formatted': '00:17', 'text': "Étape 2 : couvrez et laissez lever deux heures, sans pétrir, la pâte travaille toute seule."},
            {'start': 27.7, 'end': 41.0, 'duration': 13.3, 'start_formatted': '00:27', 'text': "Étape 3 : enfournez dans une cocotte chaude à 240 degrés, 30 minutes avec le couvercle puis 15 minutes sans."},
            {'start': 41.1, 'end': 47.5, 'duration': 6.4, 'start_formatted': '00:41', 'text': "Résultat : une croûte qui craque et une mie bien aérée."}
        ],
        'summary': "Recette d'un pain maison sans pétrissage : quatre ingrédients, deux heures de pousse et une cuisson en cocotte pour une croûte croustillante.",
        'key_takeaways': [
            "Ingrédients : 500 g de farine, 350 ml d'eau tiède, 7 g de levure, une cuillère de sel.",
            "Pousse de deux heures à couvert, sans pétrir.",
            "Cuisson en cocotte à 240 °C : 30 min couvert puis 15 min découvert."
        ],
        'topics': ["#Cuisine", "#PainMaison", "#Recette", "#Boulangerie", "#FaitMaison", "#Facile"],
        'stats': {
            'word_count': 82,
            'reading_time_minutes': 0.4,
            'wpm': 103,
            'processing_time_seconds': 1.1
        }
    }
}
SAMPLE_DEMOS['youtube']['exports'] = {
    'srt': generate_srt(SAMPLE_DEMOS['youtube']['segments']),
    'vtt': generate_vtt(SAMPLE_DEMOS['youtube']['segments'])
}
SAMPLE_DEMOS['facebook']['exports'] = {
    'srt': generate_srt(SAMPLE_DEMOS['facebook']['segments']),
    'vtt': generate_vtt(SAMPLE_DEMOS['facebook']['segments'])
}

# ---------------------------------------------------------------------
# Exemples en arabe et en anglais : chaque page sert l'exemple dans sa langue
# (un visiteur arabophone ne doit pas recevoir une transcription francaise).
# ---------------------------------------------------------------------
SAMPLE_TEXTS = {
    'ar': {
        'youtube': {
            'title': "التركيب الضوئي في دقيقة واحدة",
            'description': "مراجعة سريعة للتركيب الضوئي قبل الامتحان.",
            'segments': [
                "اليوم نراجع التركيب الضوئي في دقيقة واحدة، مثالي قبل الفرض.",
                "يلتقط النبات ضوء الشمس بفضل اليخضور، وهو الصبغة الخضراء في أوراقه.",
                "وبهذه الطاقة يحوّل الماء الذي تمتصّه الجذور وثاني أكسيد الكربون الموجود في الهواء.",
                "فيصنع الغلوكوز، وهو وقوده، ويطلق الأكسجين الذي نتنفّسه.",
                "احفظ المعادلة: الماء مع ثاني أكسيد الكربون، بوجود الضوء، يعطيان الغلوكوز والأكسجين.",
            ],
            'summary': "مراجعة سريعة للتركيب الضوئي: يلتقط اليخضور الضوء ليحوّل الماء وثاني أكسيد الكربون إلى غلوكوز مع إطلاق الأكسجين.",
            'key_takeaways': [
                "اليخضور يلتقط طاقة الضوء.",
                "المواد الأولية: الماء (من الجذور) وثاني أكسيد الكربون (من الهواء).",
                "النواتج: غلوكوز للنبات وأكسجين يُطلق في الهواء.",
                "المعادلة: ماء + ثاني أكسيد الكربون + ضوء = غلوكوز + أكسجين.",
            ],
            'topics': ["#أحياء", "#التركيب_الضوئي", "#مراجعة", "#بكالوريا"],
        },
        'instagram': {
            'title': "كيف تبني روتينًا صباحيًا لا يتوقف",
            'description': "ساعتك الأولى في الصباح تحدّد بقية يومك. إليك طريقة استغلالها.",
            'segments': [
                "هذه طريقة الكتل الثلاث التي يعتمدها أكثر الناس إنتاجية منذ لحظة الاستيقاظ.",
                "الكتلة الأولى: عشرون دقيقة من الحركة وشرب الماء، دون أي شاشة.",
                "الكتلة الثانية: عشرون دقيقة من التعلّم أو القراءة المركّزة.",
                "الكتلة الثالثة: عشرون دقيقة على أهم مشروع لديك قبل أن تبدأ الإشعارات.",
                "جرّب هذا سبعة أيام ولاحظ صفاء ذهنك.",
            ],
            'summary': "طريقة 20/20/20 لاستغلال الساعة الأولى من الصباح بعيدًا عن الشاشات.",
            'key_takeaways': [
                "الكتلة 1: حركة وماء دون شاشة.",
                "الكتلة 2: قراءة أو تعلّم.",
                "الكتلة 3: العمل على المهمة الأهم قبل الإشعارات.",
                "التجربة المقترحة: سبعة أيام متتالية.",
            ],
            'topics': ["#إنتاجية", "#روتين", "#عادات", "#تركيز"],
        },
        'tiktok': {
            'title': "3 مستجدات في الذكاء الاصطناعي ستغيّر أدواتك في 2026",
            'description': "جولة سريعة في آخر تطورات الذكاء الاصطناعي التوليدي والوكلاء المستقلين.",
            'segments': [
                "تظن أن الذكاء الاصطناعي بلغ ذروته؟ انتظر حتى ترى هذا.",
                "أولًا، نماذج التفريغ الجديدة صارت تفهم نبرة الصوت والسخرية واللهجات المحلية بدقة عالية جدًا.",
                "ثانيًا، الوكلاء المحليون يستطيعون الآن برمجة تطبيقات كاملة من متصفحك دون إرسال بياناتك إلى خادم خارجي.",
                "وثالثًا، توليد الفيديو في الوقت الحقيقي أصبح أخيرًا في متناول الجميع.",
                "المستقبل يتحرّك بسرعة، فابقَ متابعًا!",
            ],
            'summary': "ثلاث قفزات في الذكاء الاصطناعي: تفريغ صوتي يفهم الفروق الدقيقة، ووكلاء يعملون محليًا، وتوليد فيديو فوري.",
            'key_takeaways': [
                "تفريغ صوتي دقيق يلتقط النبرة واللهجة.",
                "وكلاء برمجة يعملون على جهازك مباشرة.",
                "توليد فيديو واقعي في الوقت الحقيقي.",
            ],
            'topics': ["#ذكاء_اصطناعي", "#تقنية", "#ابتكار", "#مستقبل"],
        },
        'facebook': {
            'title': "خبز منزلي دون عجن في 3 خطوات",
            'description': "خبز منزلي مقرمش بأربعة مكوّنات فقط.",
            'segments': [
                "ليس عندك عجّانة؟ لا مشكلة، هذا خبزي المنزلي في ثلاث خطوات.",
                "الخطوة الأولى: اخلط 500 غرام من الفرينة و350 مليلترًا من الماء الدافئ و7 غرامات من الخميرة وملعقة ملح.",
                "الخطوة الثانية: غطِّ العجين واتركه يتخمّر ساعتين دون عجن، فهو يشتغل وحده.",
                "الخطوة الثالثة: اخبزه في قدر ساخن على 240 درجة، 30 دقيقة بالغطاء ثم 15 دقيقة دونه.",
                "النتيجة: قشرة مقرمشة ولبّ خفيف.",
            ],
            'summary': "وصفة خبز منزلي دون عجن: أربعة مكوّنات، وتخمير ساعتين، وخَبز في قدر للحصول على قشرة مقرمشة.",
            'key_takeaways': [
                "المكوّنات: 500 غ فرينة، 350 مل ماء دافئ، 7 غ خميرة، ملعقة ملح.",
                "تخمير ساعتين مغطّى دون عجن.",
                "الخَبز على 240 درجة: 30 دقيقة بالغطاء ثم 15 دقيقة دونه.",
            ],
            'topics': ["#طبخ", "#خبز_منزلي", "#وصفة", "#سهل"],
        },
    },
    'en': {
        'youtube': {
            'title': "Photosynthesis Explained in 1 Minute",
            'description': "A quick refresher to revise photosynthesis before the exam.",
            'segments': [
                "Today we're revising photosynthesis in one minute, perfect before a test.",
                "The plant captures sunlight thanks to chlorophyll, the green pigment in its leaves.",
                "With that energy, it transforms water drawn up by the roots and carbon dioxide from the air.",
                "It makes glucose, its fuel, and releases oxygen, the oxygen we breathe.",
                "Remember the equation: water plus carbon dioxide, with light, give glucose plus oxygen.",
            ],
            'summary': "A quick photosynthesis refresher: chlorophyll captures light to turn water and CO2 into glucose, releasing oxygen.",
            'key_takeaways': [
                "Chlorophyll captures light energy.",
                "Raw materials: water (roots) and CO2 (air).",
                "Products: glucose for the plant, oxygen released.",
                "Equation: 6 CO2 + 6 H2O → C6H12O6 + 6 O2.",
            ],
            'topics': ["#Biology", "#Photosynthesis", "#Revision", "#Science"],
        },
        'instagram': {
            'title': "How to Build an Unstoppable Morning Routine",
            'description': "Your first hour of the morning shapes the rest of your day. Here's how to use it.",
            'segments': [
                "Here's the three-block method the most productive people use from the moment they wake up.",
                "Block one: twenty minutes of movement and water. No screens.",
                "Block two: twenty minutes of learning or focused reading.",
                "Block three: twenty minutes on your most important project before the notifications start.",
                "Try it for seven days and notice how clear your mind feels.",
            ],
            'summary': "The 20/20/20 method for making the most of your first morning hour without screens.",
            'key_takeaways': [
                "Block 1: movement and water, no screens.",
                "Block 2: reading or learning.",
                "Block 3: deep work on the top task before notifications.",
                "Suggested trial: seven days in a row.",
            ],
            'topics': ["#Productivity", "#Routine", "#Habits", "#Focus"],
        },
        'tiktok': {
            'title': "3 AI Breakthroughs That Will Replace Most of Your Tools in 2026",
            'description': "A quick tour of the latest advances in generative AI and autonomous agents.",
            'segments': [
                "Think AI has peaked? Wait until you see this.",
                "First, new transcription models now understand tone, irony and regional accents with very high accuracy.",
                "Second, local agents can now code entire apps right in your browser without sending your data to an outside server.",
                "And third, real-time video generation is finally available to everyone.",
                "The future is moving fast, stay tuned!",
            ],
            'summary': "Three big leaps in AI: nuanced speech transcription, agents that run locally, and real-time video generation.",
            'key_takeaways': [
                "Accurate transcription that catches tone and accent.",
                "Coding agents running directly on your machine.",
                "Real-time photorealistic video generation.",
            ],
            'topics': ["#AI", "#Tech2026", "#Innovation", "#Future"],
        },
        'facebook': {
            'title': "No-Knead Homemade Bread in 3 Steps",
            'description': "Crusty homemade bread with just four ingredients.",
            'segments': [
                "No stand mixer? No problem, here's my homemade bread in three steps.",
                "Step one: mix 500 grams of flour, 350 millilitres of warm water, 7 grams of yeast and a spoonful of salt.",
                "Step two: cover and leave it to rise for two hours, no kneading, the dough does the work.",
                "Step three: bake in a hot pot at 240 degrees, 30 minutes with the lid on, then 15 minutes without.",
                "The result: a crackling crust and an airy crumb.",
            ],
            'summary': "A no-knead homemade bread recipe: four ingredients, a two-hour rise and baking in a pot for a crisp crust.",
            'key_takeaways': [
                "Ingredients: 500 g flour, 350 ml warm water, 7 g yeast, a spoonful of salt.",
                "Two-hour covered rise, no kneading.",
                "Bake at 240 °C: 30 min covered, then 15 min uncovered.",
            ],
            'topics': ["#Cooking", "#HomemadeBread", "#Recipe", "#Easy"],
        },
    },
}


def localized_sample(platform: str, lang: str) -> dict:
    """Exemple `platform` dans la langue `lang` (fr, ou toute langue sans traduction, = original)."""
    base = SAMPLE_DEMOS[platform]
    t = SAMPLE_TEXTS.get(lang, {}).get(platform)
    if not t:
        return base
    d = copy.deepcopy(base)
    d['language'] = lang
    d['metadata']['title'] = t['title']
    d['metadata']['description'] = t['description']
    for seg, text in zip(d['segments'], t['segments']):
        seg['text'] = text
    d['transcript'] = " ".join(t['segments'])
    for k in ('summary', 'key_takeaways', 'topics'):
        d[k] = t[k]
    if isinstance(d.get('stats'), dict):
        d['stats']['word_count'] = len(d['transcript'].split())
    d['exports'] = {'srt': generate_srt(d['segments']), 'vtt': generate_vtt(d['segments'])}
    return d
