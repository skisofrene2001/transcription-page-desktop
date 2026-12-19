cask "transcription-page" do
  arch arm: "arm64", intel: "x64"

  version "1.2.0"
  sha256 arm:   "8b29859ba606cd193c2cff67bf5ca9e177605699633d07d2cc72a73b80053c45",
         intel: "b8ae1449a923740acfa825c17ebadb988396fe3f4e37e2c0292f2de31f92be83"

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
