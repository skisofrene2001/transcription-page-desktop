<p align="center">
  <img src="https://raw.githubusercontent.com/skisofrene2001/transcription-page-desktop/main/docs/transcript.jpg" alt="transcription.page desktop" width="820">
</p>

<h3 align="center">Vidéo en texte, sur votre ordinateur · Video to text, on your computer</h3>

<p align="center">YouTube · Instagram · TikTok · Facebook — gratuit, open source, sans compte · free, open source, no account</p>

## ⬇️ Télécharger · Download

| | Système · System | Fichier · File |
|:-:|---|---|
| 🪟 | **Windows 10 / 11** (64 bits) | **[Installateur · Installer (.exe)](https://github.com/skisofrene2001/transcription-page-desktop/releases/download/v{VERSION}/transcription-page-{VERSION}-windows-x64-setup.exe)** · [Portable (.zip)](https://github.com/skisofrene2001/transcription-page-desktop/releases/download/v{VERSION}/transcription-page-{VERSION}-windows-x64-portable.zip) |
| 🍎 | **macOS 11+** | **[Puce Apple · Apple Silicon (.dmg)](https://github.com/skisofrene2001/transcription-page-desktop/releases/download/v{VERSION}/transcription-page-{VERSION}-macos-arm64.dmg)** · [Intel (.dmg)](https://github.com/skisofrene2001/transcription-page-desktop/releases/download/v{VERSION}/transcription-page-{VERSION}-macos-x64.dmg) |
| 🐧 | **Linux** (64 bits) | **[x64 (.tar.gz)](https://github.com/skisofrene2001/transcription-page-desktop/releases/download/v{VERSION}/transcription-page-{VERSION}-linux-x64.tar.gz)** · [ARM64 (.tar.gz)](https://github.com/skisofrene2001/transcription-page-desktop/releases/download/v{VERSION}/transcription-page-{VERSION}-linux-arm64.tar.gz) |

Tout est inclus (moteur, ffmpeg, Whisper) : rien d'autre à installer. · Everything included: nothing else to install.

## 🆕 Nouveautés · What's new

- **Plus de phrases inventées sur un silence final** : sans clé Groq, quand l'enregistrement se termine par au moins 2 secondes de silence.
  *No more made-up sentences over a silent ending: without a Groq key, when the recording ends with 2 seconds of silence or more.*
- **Réglage du modèle plus clair** : il indique qu'il sert quand il n'y a pas de clé Groq · *Clearer model setting: it now says it is used without a Groq key*

Depuis la v1.1.0 · *Since v1.1.0*

- **Vos propres fichiers** : déposez un fichier audio ou vidéo dans la fenêtre, ou cliquez sur *Ouvrir un fichier*.
  *Your own files: drop an audio or video file on the window, or click “Open a file”.*
- **Mac Intel et Linux ARM** · *Intel Macs and Linux ARM*
- **Avis de nouvelle version** en bas de page · *A note in the footer when a new version is out*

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

**Linux** — Décompressez puis lancez `./transcription-page` (s'ouvre dans le navigateur). `./installer.sh` l'ajoute au menu des applications.
*Extract and run ./transcription-page (opens in your browser); ./installer.sh adds a menu entry.*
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
