cask "transcription-page" do
  arch arm: "arm64", intel: "x64"

  version "1.4.0"
  sha256 arm:   "4def32c7fe8b26587cba124d5166cf64e7ebac82349800a9de62511d495dcf22",
         intel: "198b443bc2731c07f31c9e8e04492fe11705a1df391010c27cf12146402e20d6"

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
