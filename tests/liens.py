"""Toutes les formes de liens que les applications partagent. Sans réseau. python tests/liens.py"""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "app"))
import transcription_engine as e  # noqa: E402

Y, G, T = "dQw4w9WgXcQ", "DgvXIVBmP2u", "7301234567890123456"
YT, IG, TT = f"https://www.youtube.com/watch?v={Y}", f"https://www.instagram.com/reel/{G}/", f"https://www.tiktok.com/@_/video/{T}"
ACCEPTES = {
    f"https://youtu.be/{Y}?si=abc": YT, f"https://m.youtube.com/watch?app=desktop&v={Y}": YT,
    f"https://youtube.com/shorts/{Y}?feature=share": YT, f"https://www.youtube.com/live/{Y}?si=x": YT,
    f"https://www.youtube.com/embed/{Y}": YT, f"Regarde ça : https://youtu.be/{Y}?si=abc !": YT,
    f"à voir (youtu.be/{Y}).": YT,
    f"https://www.instagram.com/reel/{G}/?igsh=a": IG, f"https://www.instagram.com/reels/{G}/": IG,
    f"https://www.instagram.com/un.compte/reel/{G}/": IG, f"https://www.instagram.com/un_compte/p/{G}/": IG,
    "https://www.instagram.com/share/reel/BAabc?x=1": "https://www.instagram.com/share/reel/BAabc/",
    "https://vt.tiktok.com/ZSabc/?k=1": "https://vt.tiktok.com/ZSabc/",
    "https://vm.tiktok.com/ZMabc/": "https://vm.tiktok.com/ZMabc/", "https://www.tiktok.com/t/ZTabc/": "https://www.tiktok.com/t/ZTabc/",
    f"https://www.tiktok.com/@a.b/video/{T}?_r=1": f"https://www.tiktok.com/@a.b/video/{T}",
    f"https://m.tiktok.com/v/{T}.html": TT, f"https://www.tiktok.com/embed/v2/{T}": TT,
    "https://www.facebook.com/reels/123456": "https://www.facebook.com/reel/123456",
    "https://www.facebook.com/share/v/abc/": "https://www.facebook.com/share/v/abc/",
    "https://www.facebook.com/watch?v=123456": "https://www.facebook.com/watch?v=123456",
}
REFUSES = [
    "https://www.youtube.com/@chaine", "https://www.instagram.com/un.compte/", "https://www.instagram.com/reels/audio/123456/",
    "https://www.instagram.com/un.compte/reels/", "https://www.tiktok.com/@a", f"https://www.tiktok.com/@a/photo/{T}",
    "https://www.tiktok.com/?_r=1", "https://www.facebook.com/une.page", "bonjour",
]
BONS = {"video", "short", "reel", "short_link"}
for brut, attendu in ACCEPTES.items():
    d = e.detect_platform(e.extraire_lien(brut))
    assert d["type"] in BONS and d["normalized_url"] == attendu, (brut, d)
for brut in REFUSES:
    d = e.detect_platform(e.extraire_lien(brut))
    assert d["type"] not in BONS, (brut, d)
# TikTok : la piste « audio » est la musique ajoutée, pas le son de la vidéo, sauf son de l'auteur
F = [("audio", "none", "aac", None), ("download", "h264", "aac", None), ("h264_540p", "h264", "aac", 15), ("h265_540p", "h265", "aac", 5),
     ("h265_muet", "h265", "none", 3), ("h264_1080p", "h264", "aac", 40)]
F = [{"format_id": i, "vcodec": v, "acodec": a, "filesize": t and t * 10**6, "url": "https://x/" + i, "ext": "mp4"} for i, v, a, t in F]
with e.yt_dlp.YoutubeDL({"quiet": True, "simulate": True, "extractor_args": {}, **e.OPTS_TIKTOK}) as ydl:
    info = ydl.process_video_result({"id": "1", "title": "t", "extractor": "x", "extractor_key": "X", "webpage_url": "https://x", "formats": F}, download=False)
assert info["format_id"] == "h265_540p", info["format_id"]
AUTEUR = {"duration": 60, "channel": "Moi", "artists": ["Moi"], "formats": F}
assert e._son_de_l_auteur(AUTEUR)
for autre in ({"artists": ["Un chanteur"]}, {"artists": None}, {"channel": None, "artists": [None]}, {"duration": 0}, {"formats": F[1:]}):
    assert not e._son_de_l_auteur({**AUTEUR, **autre}), autre
assert not e._son_de_l_auteur(None)
print("ok      liens :", len(ACCEPTES), "acceptés,", len(REFUSES), "refusés")
