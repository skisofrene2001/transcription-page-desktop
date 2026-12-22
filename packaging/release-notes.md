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

- **La vidéo à côté du texte** : YouTube, TikTok ou votre propre fichier se lisent dans l'application et la phrase prononcée est surlignée. Touchez une phrase pour y aller. *(Si TikTok refuse la lecture, le lien vers la vidéo reste.)*
  *Video next to the text: YouTube, TikTok or your own file play inside the app and the spoken sentence is highlighted. Click a sentence to jump to it. (If TikTok refuses playback, the link to the video remains.)*
- **Poser des questions à la suite** : l'IA répond avec l'horodatage du passage et se souvient des questions précédentes *(clé Groq gratuite)*.
  *Ask follow-up questions: the AI answers with the timestamp of the passage and remembers your previous questions (free Groq key).*
- **Texte au propre et extraits à publier** : ponctuation et parties remises en ordre ; meilleurs passages minutés, avec accroche et sous-titres *(clé Groq gratuite)*.
  *Clean text and clips to post: punctuation and sections tidied up; the best passages with timings, a hook and subtitles (free Groq key).*
- **Recherche dans l'historique**, et une transcription en cours reprend si la page est rechargée.
  *Search your history, and a running transcription resumes if the page is reloaded.*
- **Longues vidéos en darija** : beaucoup moins d'appels à Groq. S'il refuse un passage, les sous-titres de la vidéo ou le modèle local prennent le relais, et un message le dit.
  *Long videos in Darija: far fewer Groq calls. If a passage is refused, the video's captions or the local model take over, and a message says so.*
- **Citations vérifiées** : celles que l'IA n'a pas tirées du texte sont retirées.
  *Checked quotes: any quote that is not in the transcript is removed.*
- **Sous-titres mieux découpés** : deux lignes au plus par écran.
  *Better subtitle splitting: two lines per screen at most.*

## ✨ Ce que fait l'application · What it does

- **Transcription** de vidéos YouTube (et Shorts), Instagram, TikTok et Facebook, dans la langue d'origine, darija comprise.
- **Exports** Word, PDF, `.txt` `.md` `.srt` `.vtt` `.json`, vue horodatée, recherche dans le texte.
- **Traduction** (15 langues) et **outils IA** : résumé, fiche et cartes de révision, quiz, chapitres, article… *(clé Groq gratuite)*.
- **Historique** local, interface en **français, anglais et arabe**.
- **Vie privée** : aucune statistique, vos transcriptions restent sur votre ordinateur ; les lecteurs YouTube et TikTok ne se chargent que si vous lancez la vidéo.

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
