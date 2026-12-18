# Contributing

Thanks for helping. Bug reports, translations, packaging and documentation are all welcome, in English, French or Arabic.

## Report a bug

[Open an issue](../../issues/new/choose) with your system, the app version (bottom of the window) and the video link if it is public. Never paste your Groq key. The log file is `app.log` in the [data folder](README.md#privacy); read it before you share it.

## Change the code

1. Set the project up as described in [Build from source](README.md#build-from-source).
2. Make your change, then run the interface check:

   ```bash
   pip install playwright && playwright install chromium
   python tests/interface.py
   ```

3. Open a pull request that says what changes for the person using the app.

## What lives where

| Path | Contents | Editable here? |
|---|---|---|
| `app/main.py`, `app/server.py`, `app/settings.py`, `app/paths.py` | The desktop app and its local server | Yes |
| `app/web/desktop.js`, `app/web/desktop.css` | Interface parts specific to the app | Yes |
| `packaging/`, `outils/`, `tests/`, `.github/` | Installers, build tools, checks | Yes |
| `app/transcription_engine.py`, the rest of `app/web/` | Generated from the website | No, please open an issue |

The server must keep listening on `127.0.0.1` only, and the app must stay free of analytics.
