cask "transcription-page" do
  arch arm: "arm64", intel: "x64"

  version "1.1.0"
  sha256 arm:   "d8a30a3130aa1d281d4d498828aad78610e909dd8218d6f1a681a660165f8e58",
         intel: "cdad40ffeb0677ed3341701424ec08c67319e92a190057c247bca2223075ea16"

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
