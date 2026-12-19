cask "transcription-page" do
  arch arm: "arm64", intel: "x64"

  version "1.1.1"
  sha256 arm:   "256d8ffb69baae20b6c9e09d904f0b8a0f501611e1930dbf0ef4dfad6aef0305",
         intel: "3f4fa44552e8db3e896988efda8e1199618f5dc43142d1e05516c87bb21f2819"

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
