# transcription.page — application de bureau

Transformez une vidéo **YouTube, Instagram, TikTok ou Facebook** en texte, sur votre ordinateur.
Même outil que [transcription.page](https://transcription.page), en application **Windows, macOS et Linux** :
transcription, traduction, résumé, quiz, exports `.txt` `.md` `.srt` `.vtt` `.json`, historique local.

*English below · العربية متوفرة في التطبيق*

![Accueil de l'application](docs/accueil.jpg)

| Transcription | Réglages et clé Groq | Interface en arabe |
|---|---|---|
| ![Résultat d'une transcription](docs/resultat.jpg) | ![Réglages](docs/reglages.jpg) | ![Interface en arabe](docs/arabe.jpg) |

## Télécharger

Page **[Releases](../../releases/latest)** :

| Système | Fichier |
|---|---|
| Windows 10/11 (64 bits) | `…-windows-x64-setup.exe` (installateur) ou `…-portable.zip` |
| macOS 11+ (Apple Silicon M1/M2/M3/M4) | `…-macos-arm64.dmg` |
| Linux 64 bits | `…-linux-x64.tar.gz` |

Tout est inclus (moteur, ffmpeg, Whisper) : rien d'autre à installer.

### Premier lancement

- **Windows** : SmartScreen peut afficher « Windows a protégé votre ordinateur » (application non signée) → *Informations complémentaires* → *Exécuter quand même*.
- **macOS** : ouvrez le `.dmg`, glissez l'application dans *Applications*. Au premier lancement : clic droit → *Ouvrir* → *Ouvrir*. Si macOS dit que l'application est « endommagée » : `xattr -cr "/Applications/transcription.page.app"` dans le Terminal.
- **Linux** : décompressez, lancez `./transcription-page` (l'outil s'ouvre dans votre navigateur et s'arrête quand vous fermez l'onglet). `./installer.sh` l'ajoute au menu des applications.

## Clé Groq (gratuite, facultative, recommandée)

Sans clé, la reconnaissance vocale tourne **sur votre ordinateur** (Whisper, plus lent ; le modèle est téléchargé la première fois).
Avec une clé **Groq** gratuite : Whisper large-v3 rapide et précis, darija, **traduction** et onglet **IA** (résumé, quiz…).

1. Créez une clé sur [console.groq.com/keys](https://console.groq.com/keys).
2. Dans l'application : *Réglages* → *Clé Groq* → *Enregistrer*.

La clé reste sur votre ordinateur (`settings.json` dans le dossier de configuration ci-dessous) et n'est envoyée qu'à Groq.

## Vie privée

- Aucune statistique, aucun cookie, aucun compte. L'historique reste dans l'application.
- Les vidéos sont téléchargées directement depuis YouTube/Instagram/TikTok/Facebook par votre ordinateur.
- Données : `%APPDATA%\transcription.page` (Windows), `~/Library/Application Support/transcription.page` (macOS), `~/.config/transcription.page` (Linux). Journal : `app.log`.

## Problèmes fréquents

- **« La plateforme bloque l'accès »** : YouTube change souvent ; installez la dernière version de l'application.
- **Port 47821 occupé** : variable d'environnement `TP_PORT` pour en choisir un autre.
- **Fenêtre blanche (Windows)** : installez [Microsoft Edge WebView2](https://developer.microsoft.com/microsoft-edge/webview2/), ou lancez avec `--browser`.

---

## English

Turn **YouTube, Instagram, TikTok or Facebook** videos into text on your own computer — the [transcription.page](https://transcription.page) tool as a desktop app for **Windows, macOS and Linux**. Download it from **[Releases](../../releases/latest)**.

- First launch: Windows SmartScreen → *More info* → *Run anyway*; macOS → right-click → *Open* (or `xattr -cr "/Applications/transcription.page.app"`); Linux → run `./transcription-page` (opens in your browser), `./installer.sh` adds a menu entry.
- Optional free **Groq key** ([console.groq.com/keys](https://console.groq.com/keys)) → *Settings* → *Groq key*: fast, accurate Whisper large-v3, translation and AI tools. Without it, speech recognition runs locally.
- No analytics, no cookies, no account. Your key and history stay on your computer.

## Développement

```bash
python -m venv .venv && .venv/bin/pip install -r requirements-build.txt   # Windows : .venv\Scripts\pip
python outils/preparer_binaires.py        # ffmpeg + deno dans bin/
python app/main.py                        # ou : python app/main.py --browser
pyinstaller packaging/transcription-page.spec
```

Une nouvelle version : `git tag v1.0.1 && git push --tags` → GitHub Actions construit Windows, macOS et Linux et publie la version.

`app/web/` et `app/transcription_engine.py` proviennent du site (`outils/synchroniser.py`).

Licence MIT (code de ce dépôt). FFmpeg est fourni comme programme séparé, sous sa propre licence (GPL/LGPL, sources sur ffmpeg.org). Utilise [yt-dlp](https://github.com/yt-dlp/yt-dlp), [faster-whisper](https://github.com/SYSTRAN/faster-whisper), [FFmpeg](https://ffmpeg.org), [Deno](https://deno.com), [pywebview](https://pywebview.flowrl.com). Respectez les conditions d'utilisation des plateformes et les droits des auteurs des vidéos.
