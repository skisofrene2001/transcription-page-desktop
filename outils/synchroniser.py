"""
synchroniser.py
Met a jour la version de bureau a partir du site transcription.page (dossier parent) :
- copie le moteur (backend/transcription_engine.py) dans app/
- construit le site (construire-site.py --dev) et n'en garde que l'outil (FR, EN, AR),
  sans statistiques, cookies, pages SEO ni liens internes au site.

A lancer depuis le projet du site, avant chaque nouvelle version :
    python desktop/outils/synchroniser.py
"""

import os
import re
import shutil
import subprocess
import sys
import tempfile
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
DESKTOP = os.path.dirname(HERE)
SITE = os.path.dirname(DESKTOP)
APP = os.path.join(DESKTOP, "app")
WEB = os.path.join(APP, "web")

SITE_URL = "https://transcription.page"
REPO_URL = "https://github.com/skisofrene2001/transcription-page-desktop"
VENDOR = {
    "gsap.min.js": "https://cdnjs.cloudflare.com/ajax/libs/gsap/3.12.5/gsap.min.js",
}

# Textes propres a la version de bureau
TXT = {
    "fr": {
        "no_tr": "La traduction passe par votre clé Groq (gratuite, dans les Réglages). Si elle est déjà enregistrée, son quota est atteint : réessayez dans quelques minutes.",
        "no_ai": "Les outils IA passent par votre clé Groq (gratuite, dans les Réglages). Si elle est déjà enregistrée, son quota est atteint : réessayez dans quelques minutes.",
        "footer": "Application de bureau : vos transcriptions restent sur cet ordinateur.",
        "site": "Site web", "support": "Soutenir le projet", "support_path": "/soutenir/",
        "star": "Code source sur GitHub", "file": "Ouvrir des fichiers",
        "q_now": "Fichier {i} sur {n} : {name}", "q_stop": "Arrêter après ce fichier", "q_stopped": "La suite est annulée.",
        "q_end": "Fichiers transcrits : {ok} sur {n}. Retrouvez-les dans l’historique.", "q_fail": "Échec : {names}", "model": "Modèle sur cet ordinateur (utilisé sans clé Groq)", "model_hint": "« Précise » fait le moins d’erreurs en français et en arabe, mais va environ 3 fois moins vite que « Équilibrée ». Téléchargée une seule fois (490 Mo).", "detect": "Collez un lien ou déposez un fichier audio ou vidéo", "update": "Version {v} disponible : télécharger",
        "key": "Clé Groq (gratuite, facultative)",
        "key_hint": "Rapide et précise, active la darija, la traduction et l’onglet IA. Sans clé : Whisper sur cet ordinateur.",
        "key_get": "Obtenir une clé", "key_save": "Enregistrer",
        "key_saved": "Clé enregistrée sur cet ordinateur.", "key_removed": "Clé supprimée.",
        "key_bad": "Clé refusée par Groq.", "key_placeholder": "gsk_…",
    },
    "en": {
        "no_tr": "Translation uses your Groq key (free, in Settings). If it is already saved, its quota is used up: try again in a few minutes.",
        "no_ai": "The AI tools use your Groq key (free, in Settings). If it is already saved, its quota is used up: try again in a few minutes.",
        "footer": "Desktop app: your transcripts stay on this computer.",
        "site": "Website", "support": "Support the project", "support_path": "/en/support/",
        "star": "Source code on GitHub", "file": "Open files",
        "q_now": "File {i} of {n}: {name}", "q_stop": "Stop after this file", "q_stopped": "The remaining files are cancelled.",
        "q_end": "Files transcribed: {ok} of {n}. You can find them in the history.", "q_fail": "Failed: {names}", "model": "Model on this computer (used without a Groq key)", "model_hint": "“Accurate” makes the fewest errors in French and Arabic, but runs about 3 times slower than “Balanced”. Downloaded once (490 MB).", "detect": "Paste a link or drop an audio or video file", "update": "Version {v} is available: download",
        "key": "Groq key (free, optional)",
        "key_hint": "Fast and accurate; enables Darija, translation and the AI tab. Without a key: Whisper on this computer.",
        "key_get": "Get a key", "key_save": "Save",
        "key_saved": "Key saved on this computer.", "key_removed": "Key removed.",
        "key_bad": "Groq rejected this key.", "key_placeholder": "gsk_…",
    },
    "ar": {
        "no_tr": "تعمل الترجمة بمفتاح Groq الخاص بك (مجاني، في الإعدادات). إن كان محفوظًا فقد بلغ حدّه: أعد المحاولة بعد بضع دقائق.",
        "no_ai": "تعمل أدوات الذكاء الاصطناعي بمفتاح Groq الخاص بك (مجاني، في الإعدادات). إن كان محفوظًا فقد بلغ حدّه: أعد المحاولة بعد بضع دقائق.",
        "footer": "تطبيق سطح المكتب: تبقى نصوصك على هذا الحاسوب.",
        "site": "الموقع", "support": "ادعم المشروع", "support_path": "/ar/support/",
        "star": "الشيفرة المصدرية على GitHub", "file": "فتح ملفات",
        "q_now": "الملف {i} من {n}: {name}", "q_stop": "التوقف بعد هذا الملف", "q_stopped": "أُلغيت بقية الملفات.",
        "q_end": "الملفات المفرَّغة: {ok} من {n}. تجدها في السجل.", "q_fail": "تعذّر تفريغ: {names}", "model": "النموذج على هذا الحاسوب (يُستخدم من دون مفتاح Groq)", "model_hint": "«دقيقة» هي الأقل أخطاءً بالعربية والفرنسية، لكنها أبطأ من «متوازنة» بنحو 3 مرات. تُنزَّل مرة واحدة (490 ميغابايت).", "detect": "الصق رابطًا أو أفلت ملفًا صوتيًا أو فيديو", "update": "الإصدار {v} متوفر: تنزيل",
        "key": "مفتاح Groq (مجاني، اختياري)",
        "key_hint": "سريع ودقيق، ويفعّل الدارجة والترجمة وأدوات الذكاء الاصطناعي. بدون مفتاح: Whisper على هذا الحاسوب.",
        "key_get": "احصل على مفتاح", "key_save": "حفظ",
        "key_saved": "تم حفظ المفتاح على هذا الحاسوب.", "key_removed": "تم حذف المفتاح.",
        "key_bad": "رفضت Groq هذا المفتاح.", "key_placeholder": "gsk_…",
    },
}


def esc(s: str) -> str:
    return s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;").replace('"', "&quot;")


def cut(html: str, start: str, end: str, repl: str = "") -> str:
    """Remplace le bloc qui va de `start` a `end` (inclus). Erreur s'il manque : le gabarit a change."""
    i = html.find(start)
    j = html.find(end, i)
    if i < 0 or j < 0:
        raise SystemExit(f"[!] Bloc introuvable dans la page : {start[:60]}")
    return html[:i] + repl + html[j + len(end):]


def footer(lang: str) -> str:
    t = TXT[lang]
    return f'''<footer class="site-footer desktop-footer">
        <div class="footer-brand">
            <span class="brand">
                <span class="brand-mark" aria-hidden="true"><i></i><i></i><i></i><i></i><i></i></span>
                <span class="brand-name">transcription<span class="brand-tld">.page</span></span>
            </span>
            <p>{esc(t["footer"])}</p>
            <p class="desktop-links"><a href="{SITE_URL}{"/" if lang == "fr" else f"/{lang}/"}" target="_blank" rel="noopener">{esc(t["site"])}</a>
            · <a href="{SITE_URL}{t["support_path"]}" target="_blank" rel="noopener">{esc(t["support"])}</a>
            · <a href="{REPO_URL}" target="_blank" rel="noopener">{esc(t["star"])}</a>
            · <span class="desktop-version" id="desktop-version"></span></p>
            <p><a class="desktop-update" id="desktop-update" data-label="{esc(t["update"])}" target="_blank" rel="noopener" hidden></a></p>
        </div>
    </footer>'''


def key_field(lang: str) -> str:
    t = TXT[lang]
    return f'''<div class="field desktop-key" id="desktop-key"
                                 data-saved="{esc(t["key_saved"])}" data-removed="{esc(t["key_removed"])}" data-bad="{esc(t["key_bad"])}">
                                <label class="field-label" for="groq-key">{esc(t["key"])}</label>
                                <div class="desktop-key-row">
                                    <input type="password" id="groq-key" autocomplete="off" spellcheck="false" dir="ltr" placeholder="{esc(t["key_placeholder"])}">
                                    <button type="button" class="text-btn" id="groq-key-save">{esc(t["key_save"])}</button>
                                </div>
                                <small class="desktop-key-hint">{esc(t["key_hint"])}
                                    <a href="https://console.groq.com/keys" target="_blank" rel="noopener">{esc(t["key_get"])}</a></small>
                            </div>
                            '''


def transform(html: str, lang: str) -> str:
    # Aucune mesure d'audience ni bandeau cookies
    html = re.sub(r'\s*<script src="/js/analytics\.js[^"]*"></script>', "", html)
    html = cut(html, '<div class="consent" id="consent"', "</div>\n    </div>")
    # Lien "Application PC" du site : inutile dans l'application elle-meme
    html = cut(html, '<a class="icon-btn" id="btn-app"', "</a>")
    # Pages SEO et cas d'usage : absents de l'application
    html = cut(html, '<section class="usecases" id="usages">', "</section>")
    html = cut(html, '<section class="seo" id="guide">', "</section>")
    html = cut(html, '<section class="desktop-app" id="application"', "</section>")
    html = cut(html, '<footer class="site-footer">', "</footer>", footer(lang))
    # Liens vers le site (don) : ouverts dans le navigateur
    t = TXT[lang]
    html = re.sub(r'(<a class="don-banner" id="don-banner") href="[^"]*"',
                  rf'\1 href="{SITE_URL}{t["support_path"]}" target="_blank" rel="noopener"', html)
    # Bibliotheques en local (pas de CDN)
    html = html.replace(VENDOR["gsap.min.js"], "/js/vendor/gsap.min.js")
    # Champ de la cle Groq dans les reglages
    # (juste avant le reglage des sons, qui n'est visible que sur telephone : jamais dedans)
    sound = '<div class="field field-sound">'
    if html.count(sound) != 1:
        raise SystemExit("[!] Reglages introuvables dans la page")
    html = html.replace(sound, key_field(lang) + sound)
    # Fichier de l'ordinateur, a cote des reglages
    actions = '<button class="text-btn" id="btn-settings"'
    if html.count(actions) != 1:
        raise SystemExit("[!] Bouton Reglages introuvable dans la page")
    html = html.replace(actions, f'''<button type="button" class="text-btn" id="btn-file">
                                <span class="ico ico-sm" data-icon="upload"></span>
                                <span>{esc(t["file"])}</span>
                            </button>
                            <input type="file" id="file-input" accept="audio/*,video/*,.mkv,.m4a,.opus,.ogg" multiple hidden>
                            ''' + actions)
    # Plusieurs fichiers : lequel est en cours, combien il en reste, puis le bilan
    progress = '<div class="progress" id="progress"'
    if html.count(progress) != 1:
        raise SystemExit("[!] Progression introuvable dans la page")
    data = " ".join(f'data-{k}="{esc(t["q_" + k])}"' for k in ("now", "stopped", "end", "fail"))
    html = html.replace(progress, f'''<div class="desktop-queue" id="file-queue" {data} hidden>
                    <p role="status"></p>
                    <button type="button" class="text-btn" id="file-queue-stop">{esc(t["q_stop"])}</button>
                </div>
                ''' + progress)
    html, n = re.subn(r'(id="detect-label" data-i18n="detect\.none">)[^<]*', lambda m: m.group(1) + esc(t["detect"]), html)
    if n != 1:
        raise SystemExit("[!] Texte d'aide introuvable dans la page")
    # Sans cle, ce reglage choisit le modele principal : le libelle du site ("secours") serait trompeur
    html, n = re.subn(r'(data-i18n="set\.model">)[^<]*', lambda m: m.group(1) + esc(t["model"]), html)
    if n != 1:
        raise SystemExit("[!] Reglage du modele introuvable dans la page")
    html, n = re.subn(r'<select id="select-model">(.*?)</select>', lambda m:
                      f'<select id="select-model" aria-describedby="model-hint">{m.group(1)}</select>'
                      f'<small class="desktop-key-hint" id="model-hint">{esc(t["model_hint"])}</small>', html, flags=re.S)
    if n != 1:
        raise SystemExit("[!] Liste des modeles introuvable dans la page")
    # Script et styles propres a l'application
    html = html.replace("</head>", '    <link rel="stylesheet" href="/desktop.css">\n</head>', 1)
    html = html.replace("</body>", '    <script src="/desktop.js" defer></script>\n</body>', 1)
    return html


def main():
    os.makedirs(APP, exist_ok=True)
    shutil.copy2(os.path.join(SITE, "backend", "transcription_engine.py"), os.path.join(APP, "transcription_engine.py"))

    tmp = tempfile.mkdtemp(prefix="tp-desktop-")
    out = os.path.join(tmp, "site")
    subprocess.run([sys.executable, os.path.join(SITE, "construire-site.py"), "--out", out, "--dev"], check=True)

    keep = {f for f in ("desktop.js", "desktop.css") if os.path.isfile(os.path.join(WEB, f))}
    saved = {f: open(os.path.join(WEB, f), "rb").read() for f in keep}
    shutil.rmtree(WEB, ignore_errors=True)
    for folder in ("css", "js"):
        shutil.copytree(os.path.join(out, folder), os.path.join(WEB, folder))
    # Images : sans les visuels des cas d'usage ni les images de partage
    shutil.copytree(os.path.join(out, "img"), os.path.join(WEB, "img"),
                    ignore=shutil.ignore_patterns("usecases", "app", "partage", "og-*.png", "icon-maskable-*.png"))
    os.remove(os.path.join(WEB, "js", "analytics.js"))
    # Mot personnel du createur aux visiteurs du site : rien a faire dans l'application ni dans le depot public
    filet = "    // " + "=" * 69 + "\n"
    for rel, debut, fin in (("js/app.js", filet + "    // Mot du créateur du site", filet + "    // Démarrage"),
                            ("css/style.css", "/* Mot du créateur du site", "/* Sous le résultat : lien vers le code source */")):
        path = os.path.join(WEB, *rel.split("/"))
        with open(path, encoding="utf-8") as f:
            texte = f.read()
        texte = cut(texte, debut, fin, fin)
        texte = re.sub(r"^.*\b(?:check|show)OwnerNote\(\);.*\n", "", texte, flags=re.M)
        if re.search(r"owner-?note|facebook\.com/salah", texte, re.I):
            raise SystemExit(f"[!] Reste du mot du createur dans {rel}")
        with open(path, "w", encoding="utf-8", newline="\n") as f:
            f.write(texte)
    # Aide sous le champ (fichiers acceptes) et messages sans cle Groq (dictionnaire dans l'ordre fr, en, ar)
    path = os.path.join(WEB, "js", "i18n-dict.js")
    with open(path, encoding="utf-8") as f:
        dico = f.read()
    for cle, champ in (("detect.none", "detect"), ("set.model", "model"),
                       ("err.translate_unavailable", "no_tr"), ("err.ai_unavailable", "no_ai")):
        textes = iter([TXT[lang][champ] for lang in ("fr", "en", "ar")])
        dico, n = re.subn(rf'"{re.escape(cle)}": "[^"]*"', lambda m: f'"{cle}": "{next(textes)}"', dico)
        if n != 3:
            raise SystemExit(f"[!] {cle} introuvable dans le dictionnaire")
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        f.write(dico)
    for f, data in saved.items():
        with open(os.path.join(WEB, f), "wb") as fh:
            fh.write(data)

    os.makedirs(os.path.join(WEB, "js", "vendor"), exist_ok=True)
    for name, url in VENDOR.items():
        with urllib.request.urlopen(url, timeout=60) as r, open(os.path.join(WEB, "js", "vendor", name), "wb") as f:
            f.write(r.read())

    for lang, rel in (("fr", "index.html"), ("en", "en/index.html"), ("ar", "ar/index.html")):
        with open(os.path.join(out, rel), encoding="utf-8") as f:
            html = transform(f.read(), lang)
        target = os.path.join(WEB, rel)
        os.makedirs(os.path.dirname(target), exist_ok=True)
        with open(target, "w", encoding="utf-8", newline="\n") as f:
            f.write(html)

    shutil.rmtree(tmp, ignore_errors=True)
    print(f"Version de bureau synchronisee : {WEB}")


if __name__ == "__main__":
    main()
