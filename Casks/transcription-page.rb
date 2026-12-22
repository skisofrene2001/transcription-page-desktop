cask "transcription-page" do
  arch arm: "arm64", intel: "x64"

  version "1.5.0"
  sha256 arm:   "adb4d5f5cc1a25007beb913340fe4584b5180f204c95550e822ae51ddee2edb9",
         intel: "4876251418894d8f3a6d9c0e15611170eb7b1ed540837d199e98c7bb5ca78e23"

  url "https://github.com/skisofrene2001/transcription-page-desktop/releases/download/v#{version}/transcription-page-#{version}-macos-#{arch}.dmg"
  name "transcription.page"
  desc "Turn YouTube, Instagram, TikTok and Facebook videos into text"
  homepage "https://transcription.page/"

  livecheck do
    url :url
    strategy :github_latest
  end

  app "transcription.page.app"

  zap trash: "~/Library/Application Support/transcription.page"

  caveats <<~EOS
    This app is not notarized by Apple yet. If macOS refuses to open it, see:
      https://github.com/skisofrene2001/transcription-page-desktop#install
  EOS
end
