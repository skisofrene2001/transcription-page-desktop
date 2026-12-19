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

- **Linux : un AppImage**, un seul fichier à télécharger et à lancer, sans rien décompresser (x64 et ARM64). L'archive `.tar.gz` reste disponible.
  *Linux: an AppImage, one file to download and run (x64 and ARM64). The `.tar.gz` is still there.*
- **Téléchargements encore plus légers** : ffmpeg est maintenant réduit au son, la seule chose dont l'application a besoin.
  *Even smaller downloads: ffmpeg is now built for sound only, which is all the app needs.*
- **Choix du modèle expliqué** dans les réglages : précision, vitesse et poids.
  *The model setting now explains accuracy, speed and size.*
- **Messages d'erreur plus clairs** : vidéo réservée aux adultes, publication sans vidéo, plateforme qui ne répond pas ; une connexion expirée est réessayée.
  *Clearer errors: age-restricted video, post without a video, platform not answering; timed-out connections are retried.*
- **Vidéos YouTube doublées** : le texte est dans la langue d'origine, même quand seul le doublage a des sous-titres.
  *Dubbed YouTube videos: the text is in the original language, even when only the dub has captions.*

## ✨ Ce que fait l'application · What it does

- **Transcription** de vidéos YouTube (et Shorts), Instagram, TikTok et Facebook, dans la langue d'origine, darija comprise.
- **Exports** `.txt` `.md` `.srt` `.vtt` `.json`, vue horodatée, recherche dans le texte.
- **Traduction** (15 langues) et **outils IA** : résumé, fiche de révision, quiz, chapitres, article… *(clé Groq gratuite)*.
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
