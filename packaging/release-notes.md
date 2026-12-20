<p align="center">
  <img src="https://raw.githubusercontent.com/skisofrene2001/transcription-page-desktop/main/docs/card-transcript-fr.jpg" alt="transcription.page desktop" width="820">
</p>

<h3 align="center">Vidéo en texte, sur votre ordinateur · Video to text, on your computer</h3>

<p align="center">YouTube · Instagram · TikTok · Facebook — gratuit, open source, sans compte · free, open source, no account</p>

## ⬇️ Télécharger · Download

| | Système · System | Fichier · File |
|:-:|---|---|
| 🪟 | **Windows 10 / 11** (64 bits) | **[Installateur · Installer (.exe)](https://github.com/skisofrene2001/transcription-page-desktop/releases/download/v{VERSION}/transcription-page-{VERSION}-windows-x64-setup.exe)** · [Portable (.zip)](https://github.com/skisofrene2001/transcription-page-desktop/releases/download/v{VERSION}/transcription-page-{VERSION}-windows-x64-portable.zip) |
| 🍎 | **macOS 11+** | **[Puce Apple · Apple Silicon (.dmg)](https://github.com/skisofrene2001/transcription-page-desktop/releases/download/v{VERSION}/transcription-page-{VERSION}-macos-arm64.dmg)** · [Intel (.dmg)](https://github.com/skisofrene2001/transcription-page-desktop/releases/download/v{VERSION}/transcription-page-{VERSION}-macos-x64.dmg) |
| 🐧 | **Linux** (64 bits) | **[x64 (.AppImage)](https://github.com/skisofrene2001/transcription-page-desktop/releases/download/v{VERSION}/transcription-page-{VERSION}-linux-x64.AppImage)** · [ARM64 (.AppImage)](https://github.com/skisofrene2001/transcription-page-desktop/releases/download/v{VERSION}/transcription-page-{VERSION}-linux-arm64.AppImage) · [x64 (.tar.gz)](https://github.com/skisofrene2001/transcription-page-desktop/releases/download/v{VERSION}/transcription-page-{VERSION}-linux-x64.tar.gz) · [ARM64 (.tar.gz)](https://github.com/skisofrene2001/transcription-page-desktop/releases/download/v{VERSION}/transcription-page-{VERSION}-linux-arm64.tar.gz) |

Tout est inclus (moteur, ffmpeg, Whisper) : rien d'autre à installer. · Everything included: nothing else to install.

## 🆕 Nouveautés · What's new

- **Word et PDF** : la transcription et les résultats des outils IA s'enregistrent en document Word ou en PDF, arabe compris.
  *Word and PDF: save the transcript and the AI results as a Word document or a PDF, Arabic included.*
- **Cartes de révision** : questions et réponses tirées de la vidéo, avec un fichier à importer dans Anki *(clé Groq gratuite)*.
  *Flashcards made from the video, with a file to import into Anki (free Groq key).*
- **Résumer, traduire, quiz** : trois boutons sous le texte. Sans clé Groq, le message dit maintenant ce qu'il manque.
  *Summarize, translate, quiz: three buttons under the text. Without a Groq key, the message now says what is missing.*
- **YouTube, téléchargement plus régulier** : le son arrive par morceaux, et une connexion bridée est rouverte au lieu de tout ralentir.
  *Steadier YouTube downloads: the audio comes in pieces, and a throttled connection is reopened instead of slowing everything down.*
- **Windows, mise à jour plus propre** : les fichiers des anciennes versions sont maintenant effacés (144 Mo restaient sur le disque après un passage de la 1.1.1 à la 1.3.0).
  *Windows, cleaner updates: files from older versions are now removed (144 MB were left behind when going from 1.1.1 to 1.3.0).*
- **Windows, application ouverte** : une mise à jour silencieuse la ferme au lieu d'échouer. Attendez la fin d'une transcription en cours avant de mettre à jour.
  *Windows, app still open: a silent update now closes it instead of failing. Let a running transcription finish before you update.*
- **Messages d'erreur plus justes** : vidéo refusée par la plateforme, ou lien TikTok qui ne mène plus à une vidéo, au lieu de « vérifiez le lien ».
  *Clearer errors: video refused by the platform, or a TikTok link that no longer leads to a video, instead of "check the link".*

## ✨ Ce que fait l'application · What it does

- **Transcription** de vidéos YouTube (et Shorts), Instagram, TikTok et Facebook, dans la langue d'origine, darija comprise.
- **Exports** Word, PDF, `.txt` `.md` `.srt` `.vtt` `.json`, vue horodatée, recherche dans le texte.
- **Traduction** (15 langues) et **outils IA** : résumé, fiche et cartes de révision, quiz, chapitres, article… *(clé Groq gratuite)*.
- **Historique** local, interface en **français, anglais et arabe**.
- **Vie privée** : aucune statistique, aucun cookie, vos transcriptions restent sur votre ordinateur.

<details>
<summary><b>🚀 Premier lancement · First launch</b></summary>

**Windows** — SmartScreen peut afficher « Windows a protégé votre ordinateur » (application non signée) : *Informations complémentaires* → *Exécuter quand même*.
*SmartScreen may warn about an unsigned app: More info → Run anyway.*

**macOS** — Ouvrez le `.dmg`, glissez l'app dans *Applications*, puis clic droit → *Ouvrir* → *Ouvrir*. Si macOS indique qu'elle est « endommagée » :
*Open the .dmg, drag the app to Applications, then right-click → Open. If macOS says it is "damaged":*
```
xattr -cr "/Applications/transcription.page.app"
```

**Linux** — AppImage : `chmod +x transcription-page-*.AppImage`, puis lancez-le (s'ouvre dans le navigateur). Sans FUSE, ajoutez `--appimage-extract-and-run`. Archive : décompressez puis lancez `./transcription-page` ; `./installer.sh` l'ajoute au menu.
*AppImage: make it executable and run it (opens in your browser); without FUSE, add --appimage-extract-and-run. Archive: extract and run ./transcription-page; ./installer.sh adds a menu entry.*
</details>

<details>
<summary><b>🔑 Clé Groq gratuite (facultative) · Free Groq key (optional)</b></summary>

Sans clé, la reconnaissance vocale tourne sur votre ordinateur (Whisper). Avec une clé gratuite : Whisper large-v3 rapide et précis, traduction et outils IA.
*Without a key, speech recognition runs locally. With a free key: fast Whisper large-v3, translation and AI tools.*

1. [console.groq.com/keys](https://console.groq.com/keys) → *Create API Key*
2. Application → *Réglages / Settings* → *Clé Groq / Groq key* → *Enregistrer / Save*
</details>

---

<p align="center">🌐 <a href="https://transcription.page">transcription.page</a> · ❤️ <a href="https://transcription.page/soutenir/">Soutenir le projet · Support the project</a></p>
