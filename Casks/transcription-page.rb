cask "transcription-page" do
  arch arm: "arm64", intel: "x64"

  version "1.3.0"
  sha256 arm:   "2c1ba29984cadc392d3a707b1e5820e9af1af83afa4dffd47b57bed03e884a1c",
         intel: "3f6b20e50f288a988da09b5f12b8e3861e793a68cc8570e28f88600318639b3a"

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
