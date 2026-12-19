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

- **TikTok : le bon son** : quand une musique était ajoutée à la vidéo, l'application transcrivait la chanson au lieu de la voix. C'est corrigé.
  *TikTok: when a song was added to the video, the app transcribed the song instead of the voice. Fixed.*
- **Plus de liens acceptés** : `vt.tiktok.com`, `instagram.com/reels/…`, directs YouTube terminés, et texte de partage collé avec le lien.
  *More links accepted: `vt.tiktok.com`, `instagram.com/reels/…`, finished YouTube live streams, and share text pasted along with the link.*
- **Plusieurs fichiers à la suite** : déposez-les ensemble ou sélectionnez-les avec *Ouvrir des fichiers*. Un fichier illisible n'arrête pas les autres, et tout est rangé dans l'historique.
  *Several files in a row: drop them together or select them with “Open files”. An unreadable file doesn't stop the others, and everything goes to the history.*
- **YouTube** : un refus passager est réessayé tout seul · *a temporary refusal is retried automatically*
- **Clé Groq** : quand le quota du jour est épuisé, un second modèle gratuit prend la suite avant Whisper local ; l'arabe littéraire consomme beaucoup moins d'appels.
  *Groq key: when the daily quota runs out, a second free model takes over before local Whisper; Standard Arabic uses far fewer calls.*
- **Téléchargements plus légers** : près de moitié moins sur Mac, environ 20 % de moins sous Linux. Des composants jamais utilisés ont été retirés.
  *Smaller downloads: almost half the size on Mac, about 20% smaller on Linux. Components the app never used are gone.*
- **Linux** : l'application n'impose plus ses bibliothèques au navigateur qu'elle ouvre · *the app no longer forces its own libraries on the browser it opens*
- **Historique** : deux fichiers de même nom mais de format différent sont gardés tous les deux · *History: two files with the same name but different formats are both kept*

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
