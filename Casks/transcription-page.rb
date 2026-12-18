cask "transcription-page" do
  version "1.0.5"
  sha256 "9de93ba9cad2fdfd04124bc4ee7bff445ee95312b13985094a8e32d5292d95a8"

  url "https://github.com/skisofrene2001/transcription-page-desktop/releases/download/v#{version}/transcription-page-#{version}-macos-arm64.dmg"
  name "transcription.page"
  desc "Turn YouTube, Instagram, TikTok and Facebook videos into text"
  homepage "https://transcription.page/"

  livecheck do
    url :url
    strategy :github_latest
  end

  depends_on arch: :arm64

  app "transcription.page.app"

  zap trash: "~/Library/Application Support/transcription.page"

  caveats <<~EOS
    This app is not notarized by Apple yet. If macOS refuses to open it, see:
      https://github.com/skisofrene2001/transcription-page-desktop#install
  EOS
end
