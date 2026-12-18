"""Fiches Homebrew (Casks/) et Scoop (bucket/) d'une version publiée.

    python outils/paquets.py 1.0.5        # empreintes SHA-256 lues dans la release GitHub
"""
import json
import os
import re
import sys
import urllib.request

REPO = "skisofrene2001/transcription-page-desktop"
RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DESC = "Turn YouTube, Instagram, TikTok and Facebook videos into text"


def empreintes(version: str) -> dict:
    req = urllib.request.Request(f"https://api.github.com/repos/{REPO}/releases/tags/v{version}",
                                 headers={"Accept": "application/vnd.github+json"})
    if os.environ.get("GH_TOKEN"):
        req.add_header("Authorization", "Bearer " + os.environ["GH_TOKEN"])
    with urllib.request.urlopen(req, timeout=60) as r:
        return {a["name"]: (a.get("digest") or "").removeprefix("sha256:") for a in json.load(r)["assets"]}


def ecrire(chemin: str, texte: str) -> None:
    chemin = os.path.join(RACINE, chemin)
    os.makedirs(os.path.dirname(chemin), exist_ok=True)
    with open(chemin, "w", encoding="utf-8", newline="\n") as f:
        f.write(texte)


def main() -> None:
    version = sys.argv[1].lstrip("v")
    if not re.fullmatch(r"\d+\.\d+\.\d+", version):
        raise SystemExit("Version attendue : X.Y.Z")
    sha = empreintes(version)
    base = f"https://github.com/{REPO}/releases/download/v"
    dmg, dmg_intel, portable = (sha.get(f"transcription-page-{version}-{s}", "")
                                for s in ("macos-arm64.dmg", "macos-x64.dmg", "windows-x64-portable.zip"))
    if not all(re.fullmatch(r"[0-9a-f]{64}", s) for s in (dmg, dmg_intel, portable)):
        raise SystemExit("Empreinte absente de la release")

    ecrire("Casks/transcription-page.rb", f'''cask "transcription-page" do
  arch arm: "arm64", intel: "x64"

  version "{version}"
  sha256 arm:   "{dmg}",
         intel: "{dmg_intel}"

  url "https://github.com/{REPO}/releases/download/v#{{version}}/transcription-page-#{{version}}-macos-#{{arch}}.dmg"
  name "transcription.page"
  desc "{DESC}"
  homepage "https://transcription.page/"

  livecheck do
    url :url
    strategy :github_latest
  end

  app "transcription.page.app"

  zap trash: "~/Library/Application Support/transcription.page"

  caveats <<~EOS
    This app is not notarized by Apple yet. If macOS refuses to open it, see:
      https://github.com/{REPO}#install
  EOS
end
''')
    ecrire("bucket/transcription-page.json", json.dumps({
        "version": version,
        "description": DESC,
        "homepage": "https://transcription.page/",
        "license": "MIT",
        "architecture": {"64bit": {
            "url": f"{base}{version}/transcription-page-{version}-windows-x64-portable.zip", "hash": portable}},
        "bin": "transcription-page.exe",
        "shortcuts": [["transcription-page.exe", "transcription.page"]],
        "checkver": {"github": f"https://github.com/{REPO}"},
        "autoupdate": {"architecture": {"64bit": {
            "url": f"{base}$version/transcription-page-$version-windows-x64-portable.zip"}}},
    }, indent=4) + "\n")
    print(f"Fiches Homebrew et Scoop : {version}")


if __name__ == "__main__":
    main()
