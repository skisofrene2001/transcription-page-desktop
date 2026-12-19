"""Compare un ffmpeg réduit au ffmpeg complet, format par format, sur le son réellement utilisé (PCM mono 16 kHz).

    python tests/ffmpeg.py <ffmpeg réduit> <ffmpeg complet>
"""
import functools
import http.server
import os
import subprocess
import sys
import tempfile
import threading

import numpy as np

REDUIT, COMPLET = (os.path.abspath(p) for p in sys.argv[1:3])
VOIX = os.path.join(os.path.dirname(os.path.abspath(__file__)), "voix-en.ogg")
A, V = ["-c:a"], ["-f", "lavfi", "-i", "testsrc=size=160x120:rate=10"]
FORMATS = {                                  # nom : (codec audio, codec vidéo)
    "a.mp3": ("libmp3lame", None), "a.m4a": ("aac", None), "alac.m4a": ("alac", None), "a.aac": ("aac", None),
    "a.wav": ("pcm_s16le", None), "24.wav": ("pcm_s24le", None), "adpcm.wav": ("adpcm_ms", None),
    "a.aiff": ("pcm_s16be", None), "a.ogg": ("libvorbis", None), "a.opus": ("libopus", None), "a.flac": ("flac", None),
    "a.wma": ("wmav2", None), "a.ac3": ("ac3", None), "a.eac3": ("eac3", None), "a.mp2": ("mp2", None),
    "v.mp4": ("aac", "libx264"), "hevc.mp4": ("aac", "libx265"), "v.mov": ("pcm_s16le", "libx264"),
    "v.mkv": ("libopus", "libx264"), "v.webm": ("libopus", "libvpx-vp9"), "v.avi": ("libmp3lame", "mpeg4"),
    "v.ts": ("aac", "libx264"), "v.flv": ("aac", "libx264"), "v.wmv": ("wmav2", "wmv2"), "v.mpg": ("mp2", "mpeg2video"),
}


def lancer(*cmd, entree=None):
    r = subprocess.run(cmd, input=entree, capture_output=True, timeout=120)
    return r.returncode, r.stdout, r.stderr.decode("utf-8", "replace")


def pcm(ff, fichier, *options):
    code, son, err = lancer(ff, "-y", *options, "-i", fichier, "-f", "f32le", "-ar", "16000", "-ac", "1", "pipe:1")
    return np.frombuffer(son, np.float32) if code == 0 else err[-300:]


def ecart(a, b):
    """Écart relatif entre deux sons (0 = identiques). La fin peut différer d'un bloc AAC (1024 échantillons à 44,1 kHz,
    soit 23 ms) : ffmpeg 8 garde le remplissage final que d'autres versions coupent. Tout le reste est comparé."""
    if isinstance(a, str) or isinstance(b, str) or not len(a) or abs(len(a) - len(b)) > 372:
        return None
    n = min(len(a), len(b))
    return float(np.sqrt(((a[:n] - b[:n]) ** 2).mean()) / (np.sqrt((b[:n] ** 2).mean()) + 1e-9))


rates = faits = 0
with tempfile.TemporaryDirectory() as d:
    for nom, (son, image) in FORMATS.items():
        f = os.path.join(d, nom)
        code, _, err = lancer(COMPLET, "-y", "-i", VOIX, *(V if image else []), "-ar", "44100", "-c:a", son,
                              *(["-c:v", image, "-shortest"] if image else []),
                              *(["-ar", "48000"] if son == "libopus" else []), "-t", "3", f)
        if code:
            print(f"absent  {nom} : non fabriqué par le ffmpeg complet ({err.strip().splitlines()[-1][:90]})")
            continue
        faits += 1
        a, b = (pcm(x, f, "-protocol_whitelist", "file,pipe") for x in (REDUIT, COMPLET))
        e = ecart(a, b)
        ok = e is not None and e < .02
        rates += not ok
        print(f"{'ok    ' if ok else 'ÉCHEC '}  {nom:10} écart {e if e is None else round(e, 5)}", "" if ok else a if isinstance(a, str) else (len(a), len(b)))

    # Opus pour Groq : encodé par le réduit, relu par le complet
    brut = pcm(COMPLET, VOIX)
    f = os.path.join(d, "groq.ogg")
    code, _, err = lancer(REDUIT, "-y", "-f", "f32le", "-ar", "16000", "-ac", "1", "-i", "pipe:0", "-c:a", "libopus",
                          "-b:a", "24k", f, entree=brut.tobytes())
    relu = pcm(COMPLET, f) if code == 0 else err[-300:]
    corr = 0 if isinstance(relu, str) else float(np.corrcoef(brut[:len(relu)], relu[:len(brut)])[0, 1])
    print("ok      " if corr > .9 else "ÉCHEC   ", "encodage Opus, corrélation", round(corr, 3), relu if isinstance(relu, str) else "")
    rates += corr <= .9

    # Secours de yt-dlp : flux HLS recopié en mp4
    lancer(COMPLET, "-y", "-i", os.path.join(d, "v.ts"), "-c", "copy", "-f", "hls", "-hls_time", "1", os.path.join(d, "l.m3u8"))
    h = functools.partial(http.server.SimpleHTTPRequestHandler, directory=d)
    h.log_message = lambda *a: None
    s = http.server.ThreadingHTTPServer(("127.0.0.1", 0), h)
    threading.Thread(target=s.serve_forever, daemon=True).start()
    f = os.path.join(d, "hls.mp4")
    code, _, err = lancer(REDUIT, "-y", "-i", f"http://127.0.0.1:{s.server_port}/l.m3u8", "-c", "copy", f)
    e = ecart(pcm(REDUIT, f), pcm(COMPLET, os.path.join(d, "v.ts"))) if code == 0 else None
    print("ok      " if code == 0 and e is not None else "ÉCHEC   ", "HLS recopié en mp4", e, "" if code == 0 else err[-300:])
    rates += code != 0 or e is None
    code, _, err = lancer(REDUIT, "-i", "https://transcription.page/robots.txt")
    ok = "Invalid data" in err                # la page est bien arrivée (ce n'est pas un média)
    print("ok      " if ok else "ÉCHEC   ", "HTTPS", "" if ok else err[-300:])
    rates += not ok
print(f"{faits} formats comparés, {rates} échec(s)")
sys.exit(bool(rates) or faits < 15)
