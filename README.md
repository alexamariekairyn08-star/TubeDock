# TubeDock

**A local-first video download companion for Microsoft Edge on Apple Silicon Macs.**

[简体中文完整版](README.zh-CN.md) · [Agent installation guide](AGENTS.md) · [Privacy](PRIVACY.md)

Current version: **3.2.0**. TubeDock is an independent, unofficial project, not affiliated with YouTube, Google or Microsoft.

- Fluent-style download panel and side-panel manager; light, dark and system themes.
- Choose quality, audio tracks, output format, subtitles and chapters.
- Queue management, configurable parallel transfers, pause/resume and integrity checks.
- Smart MP4 preserves compatible H.264, HEVC and AV1 video streams, converting only audio when necessary. AV1 copy requires macOS 26 or newer and a supported Apple Silicon hardware decoder; the actual stream profile is checked.
- When video must be encoded, TubeDock tries VideoToolbox hardware decoding and encoding first where supported, then falls back to software decoding with hardware encoding, or software encoding. Processing reports real media-time progress and estimated time when available.
- No hosted download service. Only download content you own, are authorized to download, or that the platform permits downloading; respect applicable copyright and platform terms. DRM and live-stream downloading are not supported.

## Install with an agent

Give any agent with local computer access this instruction:

> Install TubeDock from https://github.com/alexamariekairyn08-star/TubeDock. Read AGENTS.md first, follow the documented local setup steps, and verify the extension and native host. Ask me to complete any browser permission or developer-mode confirmation that requires my action.

An agent cannot bypass browser security prompts, OS consent or missing local access. No accounts or session credentials are needed for installation.

## Manual installation

**Supported:** Apple Silicon macOS, Microsoft Edge, Homebrew at /opt/homebrew. Intel Macs, Windows, Linux and other browsers are not verified.

1. Install Microsoft Edge and [Homebrew](https://brew.sh/) if not already installed. Review any installer and approve system prompts yourself.
2. Install dependencies: `brew install ffmpeg uv node@24`.
3. Clone this repository and read the installer before running it:

   ```sh
   git clone https://github.com/alexamariekairyn08-star/TubeDock.git
   cd TubeDock
   zsh install.command
   ```

4. Open Edge at `edge://extensions/`, turn on Developer mode, and select **Load unpacked**. Choose `~/Library/Application Support/TubeDock/extension` (use Shift+Command+G in the folder picker).
5. Open TubeDock from the toolbar. Under Settings, confirm the native download engine responds. Refresh any open YouTube tabs after installation or updates.

The installer uses a user-local Python 3.13 virtual environment and registers the native messaging host for TubeDock's fixed extension ID. No sudo is required. It does not install the extension automatically in your browser.

## Update and uninstall

Update the source checkout with Git, review changes, rerun `zsh install.command`, then reload the extension in Edge. The built-in engine update option only updates yt-dlp, not this extension. To uninstall, remove the extension in Edge and move the TubeDock application support directory and its native messaging manifest into the Trash; retain any downloaded files you want to keep. See [the full Chinese guide](README.zh-CN.md) for exact paths.

## Privacy and development

TubeDock can reuse the current YouTube session **on the user's device** when the option is enabled; it is enabled by default in this version. Turn it off before use if you do not need it. No login is required to install or test. Read [PRIVACY.md](PRIVACY.md) for permissions and data handling. Use only local synthetic fixtures for regression testing. See [the full guide](README.zh-CN.md#开发与测试) for test commands.

Original source code is MIT-licensed; dependencies retain their own licenses. See [LICENSE](LICENSE) and [THIRD_PARTY.md](THIRD_PARTY.md).
