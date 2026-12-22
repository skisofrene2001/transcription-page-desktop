# transcription.page for desktop

**Turn YouTube, Instagram, TikTok and Facebook videos, or your own files, into text.** Free, open source, no account.

[![Latest release](https://img.shields.io/github/v/release/skisofrene2001/transcription-page-desktop)](../../releases/latest)
[![Build](https://img.shields.io/github/actions/workflow/status/skisofrene2001/transcription-page-desktop/build.yml)](../../actions)
[![MIT license](https://img.shields.io/github/license/skisofrene2001/transcription-page-desktop)](LICENSE)

**English** · [Français](README.fr.md)

![Demo: a YouTube link is pasted, then the transcript, subtitles and export menu appear](docs/demo.gif)

<sub>A real transcription of a public NASA video, without an API key. The wait is sped up.</sub>

**[Download for Windows, macOS or Linux](../../releases/latest)**, or try it in your browser at [transcription.page](https://transcription.page/en/).

## What it does

- **Paste a link, get the text.** It uses the video's captions when they exist, and speech recognition when they don't.
- **Open files from your computer**, audio or video. Drop them on the window or use *Open files*: they are transcribed one after the other.
- **Watch and read together**: YouTube, TikTok or your own file plays next to the text, the spoken sentence is highlighted, and a click on a sentence jumps to it.
- **Read it your way**: paragraphs, one sentence per line, or with timestamps. Search inside the text.
- **Export** to Word, PDF, `.txt`, `.md`, `.srt`, `.vtt` or `.json`.
- **Runs without an API key.** Whisper transcribes on your computer.
- **Add a free Groq key** for faster recognition, translation, and AI tools such as summaries, questions about the video, clean text, clips to post, quizzes and flashcards (with Anki export).
- **English, French and Arabic interface**, with full right-to-left layout.

| ![Paste a link, read the video: a transcript in the app](docs/card-transcript-en.jpg) | ![Runs on your own computer: settings with the optional Groq key](docs/card-local-en.jpg) | ![English, French and Arabic: the interface in Arabic](docs/card-arabic-en.jpg) |
|---|---|---|

## Install

| System | File |
|---|---|
| Windows 10/11 (64-bit) | `…-windows-x64-setup.exe`, or `…-portable.zip` to run without installing |
| macOS 11+, Apple Silicon (M1 and later) | `…-macos-arm64.dmg` |
| macOS, Intel | `…-macos-x64.dmg` |
| Linux (64-bit) | `…-linux-x64.AppImage`, or `…-linux-x64.tar.gz` |
| Linux (ARM 64-bit) | `…-linux-arm64.AppImage`, or `…-linux-arm64.tar.gz` |

Or install it from a terminal:

```bash
# macOS (Homebrew)
brew tap skisofrene2001/transcription-page https://github.com/skisofrene2001/transcription-page-desktop
brew install --cask skisofrene2001/transcription-page/transcription-page

# Windows (Scoop)
scoop bucket add transcription-page https://github.com/skisofrene2001/transcription-page-desktop
scoop install transcription-page/transcription-page
```

FFmpeg and the speech engine are included. The Whisper model is downloaded the first time it is needed.

The app is not code-signed yet, so your system will warn you on first launch:

- **Windows**: in the SmartScreen window, choose *More info*, then *Run anyway*.
- **macOS**: drag the app to *Applications*, then right-click it and choose *Open*. If macOS says the app is damaged, run `xattr -cr "/Applications/transcription.page.app"` in Terminal.
- **Linux, AppImage**: one file, nothing to extract. Make it executable (`chmod +x transcription-page-*.AppImage`), then run it. It opens in your browser and stops when you close the tab. If your system has no FUSE, add `--appimage-extract-and-run`.
- **Linux, archive**: extract it and run `./transcription-page`. `./installer.sh` adds it to your applications menu.

## Optional: a free Groq key

| | Without a key | With a key |
|---|---|---|
| Video captions | Yes | Yes |
| Speech recognition | On your computer, slower | Whisper large-v3 on Groq, faster |
| Translation, summaries, quizzes | No | Yes |

Create a key at [console.groq.com/keys](https://console.groq.com/keys), then paste it in *Settings*.

## Which model should I choose?

Without a key, choose the Whisper model in *Settings*. These are our own measurements on a 2013 desktop processor (Intel Core i5-4570, no graphics card):

| Model | Download | Wrong words: English | French | Arabic | Speed |
|---|---|---|---|---|---|
| Fast (tiny) | 80 MB | 3 to 4% | 24 to 27% | 50 to 53% | 14 to 44× playback |
| Balanced (base) | 150 MB | 3 to 4% | 20 to 36% | 29 to 38% | 18 to 23× |
| Accurate (small) | 490 MB | 2 to 3% | 12 to 17% | 17 to 27% | about 6× |

The sample is small: clear synthetic voices, about 2 minutes 30 per language. Real videos are slower and less accurate, so treat these as rough estimates. [Full method and limits](https://transcription.page/en/guides/whisper-tiny-vs-base-vs-small/).

If a transcript is full of errors, look at background noise first. With noise as loud as the voice, `small` got 6 to 11% of words wrong in English and 51 to 59% in Arabic, and cleaning the audio made it worse. [What we measured](https://transcription.page/en/guides/background-noise-transcription-errors/).

## Privacy

- No analytics, no account, and no cookies of its own. The YouTube or TikTok player only loads when you press play, and then follows that platform's rules.
- Your computer downloads videos directly from the platform.
- Your history and your key stay on your computer. With a key, audio and text are sent to Groq for processing, and nowhere else.
- On startup, the app reads the public releases page on GitHub to tell you about a new version. Set `TP_NO_UPDATE_CHECK=1` to turn this off.
- Data folder: `%APPDATA%\transcription.page` on Windows, `~/Library/Application Support/transcription.page` on macOS, `~/.config/transcription.page` on Linux.

## Troubleshooting

- **The platform blocks access**: platforms change often. Install the latest version of the app.
- **Port 47821 is in use**: set the `TP_PORT` environment variable to another port.
- **Blank window on Windows**: install [Microsoft Edge WebView2](https://developer.microsoft.com/microsoft-edge/webview2/), or start the app with `--browser`.

Something else? [Open an issue](../../issues/new/choose) with your system, the app version and, if you can, the video link.

## Build from source

```bash
python -m venv .venv
.venv/bin/pip install -r requirements-build.txt   # Windows: .venv\Scripts\pip
.venv/bin/python outils/preparer_binaires.py      # downloads ffmpeg and deno into bin/
.venv/bin/python app/main.py                      # add --browser to use your browser
```

Package it with `pyinstaller packaging/transcription-page.spec`. Pushing a `vX.Y.Z` tag makes GitHub Actions build every system and publish the release.

`app/web/` and `app/transcription_engine.py` are generated from the website's code, so changes made there are overwritten. Describe those in an issue instead of a pull request.

See [CONTRIBUTING.md](CONTRIBUTING.md) to take part.

## Support the project

If it saves you time, a star helps other people find it. You can also [support the project](https://transcription.page/en/support/).

## License and credits

[MIT](LICENSE) for the code in this repository. FFmpeg ships as a separate program under its own license (GPL/LGPL).

Built with [yt-dlp](https://github.com/yt-dlp/yt-dlp), [faster-whisper](https://github.com/SYSTRAN/faster-whisper), [FFmpeg](https://ffmpeg.org), [Deno](https://deno.com) and [pywebview](https://pywebview.flowrl.com). Demo video: NASA, which does not endorse this project.

Please respect each platform's terms of use and the rights of video authors.
