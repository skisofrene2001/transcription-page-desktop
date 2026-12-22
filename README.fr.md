# transcription.page — application de bureau

Transformez une vidéo **YouTube, Instagram, TikTok ou Facebook**, ou **un fichier audio ou vidéo de votre ordinateur**, en texte.
Même outil que [transcription.page](https://transcription.page), en application **Windows, macOS et Linux** :
transcription, lecture de la vidéo à côté du texte, traduction, résumé, questions sur la vidéo, quiz, cartes de révision, exports Word, PDF, Anki, `.txt` `.md` `.srt` `.vtt` `.json`, historique local.

[English](README.md) · **Français**

![Démonstration : un lien YouTube collé, puis le texte, les sous-titres et les exports](docs/demo.gif)

<sub>Vraie transcription d'une vidéo publique de la NASA, sans clé ; l'attente est accélérée.</sub>

| ![Collez un lien, lisez la vidéo : une transcription dans l'application](docs/card-transcript-fr.jpg) | ![Tourne sur votre ordinateur : les réglages et la clé Groq facultative](docs/card-local-fr.jpg) | ![Français, anglais et arabe : l'interface en arabe](docs/card-arabic-fr.jpg) |
|---|---|---|

## Télécharger

Page **[Releases](../../releases/latest)** :

| Système | Fichier |
|---|---|
| Windows 10/11 (64 bits) | `…-windows-x64-setup.exe` (installateur) ou `…-portable.zip` |
| macOS 11+, puce Apple (M1 et suivantes) | `…-macos-arm64.dmg` |
| macOS, processeur Intel | `…-macos-x64.dmg` |
| Linux 64 bits | `…-linux-x64.AppImage` ou `…-linux-x64.tar.gz` |
| Linux ARM 64 bits | `…-linux-arm64.AppImage` ou `…-linux-arm64.tar.gz` |

Tout est inclus (moteur, ffmpeg, Whisper) : rien d'autre à installer.

### Premier lancement

- **Windows** : SmartScreen peut afficher « Windows a protégé votre ordinateur » (application non signée) → *Informations complémentaires* → *Exécuter quand même*.
- **macOS** : ouvrez le `.dmg`, glissez l'application dans *Applications*. Au premier lancement : clic droit → *Ouvrir* → *Ouvrir*. Si macOS dit que l'application est « endommagée » : `xattr -cr "/Applications/transcription.page.app"` dans le Terminal.
- **Linux, AppImage** : un seul fichier, rien à décompresser. Rendez-le exécutable (`chmod +x transcription-page-*.AppImage`), puis lancez-le : l'outil s'ouvre dans votre navigateur et s'arrête quand vous fermez l'onglet. Sans FUSE sur votre système, ajoutez `--appimage-extract-and-run`.
- **Linux, archive** : décompressez, lancez `./transcription-page`. `./installer.sh` l'ajoute au menu des applications.

### En ligne de commande

```bash
# macOS (Homebrew)
brew tap skisofrene2001/transcription-page https://github.com/skisofrene2001/transcription-page-desktop
brew install --cask skisofrene2001/transcription-page/transcription-page

# Windows (Scoop)
scoop bucket add transcription-page https://github.com/skisofrene2001/transcription-page-desktop
scoop install transcription-page/transcription-page
```

## Clé Groq (gratuite, facultative, recommandée)

Sans clé, la reconnaissance vocale tourne **sur votre ordinateur** (Whisper, plus lent ; le modèle est téléchargé la première fois).
Avec une clé **Groq** gratuite : Whisper large-v3 rapide et précis, darija, **traduction** et onglet **IA** (résumé, quiz…).

1. Créez une clé sur [console.groq.com/keys](https://console.groq.com/keys).
2. Dans l'application : *Réglages* → *Clé Groq* → *Enregistrer*.

La clé reste sur votre ordinateur (`settings.json` dans le dossier de configuration ci-dessous) et n'est envoyée qu'à Groq.

## Quel modèle choisir ?

Sans clé, choisissez le modèle Whisper dans les *Réglages*. Voici nos propres mesures, sur un processeur de 2013 (Intel Core i5-4570, sans carte graphique) :

| Modèle | Téléchargement | Mots faux : français | Arabe | Anglais | Vitesse |
|---|---|---|---|---|---|
| Rapide (tiny) | 80 Mo | 24 à 27 % | 50 à 53 % | 3 à 4 % | 14 à 44 fois la lecture |
| Équilibrée (base) | 150 Mo | 20 à 36 % | 29 à 38 % | 3 à 4 % | 18 à 23 fois |
| Précise (small) | 490 Mo | 12 à 17 % | 17 à 27 % | 2 à 3 % | environ 6 fois |

L'échantillon est petit : des voix de synthèse claires, environ 2 minutes 30 par langue. Les vraies vidéos sont plus lentes à traiter et donnent plus d'erreurs : prenez ces chiffres comme un ordre de grandeur. [Méthode et limites](https://transcription.page/guides/whisper-tiny-base-ou-small/).

Si une transcription est pleine d'erreurs, cherchez d'abord du côté du bruit de fond. Avec un bruit aussi fort que la voix, `small` s'est trompé sur 22 à 28 % des mots en français et 51 à 59 % en arabe, et nettoyer le son a aggravé le résultat. [Ce que nous avons mesuré](https://transcription.page/guides/bruit-de-fond-et-erreurs-de-transcription/).

## Vie privée

- Aucune statistique, aucun compte, aucun cookie de l'application. Le lecteur YouTube ou TikTok ne se charge que si vous lancez la vidéo, et suit alors les règles de la plateforme. L'historique reste dans l'application.
- Les vidéos sont téléchargées directement depuis YouTube/Instagram/TikTok/Facebook par votre ordinateur.
- Au démarrage, l'application lit la page publique des versions sur GitHub pour signaler une mise à jour. `TP_NO_UPDATE_CHECK=1` désactive cette lecture.
- Données : `%APPDATA%\transcription.page` (Windows), `~/Library/Application Support/transcription.page` (macOS), `~/.config/transcription.page` (Linux). Journal : `app.log`.

## Problèmes fréquents

- **« La plateforme bloque l'accès »** : YouTube change souvent ; installez la dernière version de l'application.
- **Port 47821 occupé** : variable d'environnement `TP_PORT` pour en choisir un autre.
- **Fenêtre blanche (Windows)** : installez [Microsoft Edge WebView2](https://developer.microsoft.com/microsoft-edge/webview2/), ou lancez avec `--browser`.

## Développement

```bash
python -m venv .venv && .venv/bin/pip install -r requirements-build.txt   # Windows : .venv\Scripts\pip
python outils/preparer_binaires.py        # ffmpeg + deno dans bin/
python app/main.py                        # ou : python app/main.py --browser
pyinstaller packaging/transcription-page.spec
```

Une nouvelle version : `git tag vX.Y.Z && git push --tags` → GitHub Actions construit Windows, macOS et Linux et publie la version.

`app/web/` et `app/transcription_engine.py` proviennent du site (`outils/synchroniser.py`).

Licence MIT (code de ce dépôt). FFmpeg est fourni comme programme séparé, sous sa propre licence (GPL/LGPL, sources sur ffmpeg.org). Utilise [yt-dlp](https://github.com/yt-dlp/yt-dlp), [faster-whisper](https://github.com/SYSTRAN/faster-whisper), [FFmpeg](https://ffmpeg.org), [Deno](https://deno.com), [pywebview](https://pywebview.flowrl.com). Respectez les conditions d'utilisation des plateformes et les droits des auteurs des vidéos.
