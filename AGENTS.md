# TubeDock — agent setup guide

Help the user install the published version of TubeDock on their own computer. Do not assume access to their browser or terminal. Tell the user if their system is not supported.

## 1. Preflight

- Supported: Apple Silicon macOS, Microsoft Edge, Homebrew installed under /opt/homebrew.
- Check `uname -m`, `sw_vers`, and whether Edge, Git and Homebrew are present.
- Verify this is the intended repository and review the installer. Never fetch or run a random install script; do not use sudo or access account passwords, cookies, or browser history.
- If dependencies are missing, explain the changes and install `brew install ffmpeg uv node@24` with appropriate user consent. If Homebrew or Edge is missing, use their official installation guidance and ask the user for any OS consent.

## 2. Install

- Clone the repository locally (or use its source archive). For a release, prefer the corresponding tagged version when available. Review `install.command` and `requirements.txt`.
- Run `zsh install.command` from the repository. It installs the native host and extension files under `~/Library/Application Support/TubeDock`. The installer registers the native host only for TubeDock’s fixed extension ID.
- Do not change existing proxy, browser sign-in, system security settings, or install unrelated extensions. Preserve the user's existing TubeDock settings/downloads when updating.

## 3. Browser step

- Open `edge://extensions/` and enable Developer mode if the user agrees. Select Load unpacked and choose `~/Library/Application Support/TubeDock/extension`. If already installed, use Reload instead.
- If the browser protects this action or shows an OS or browser permission prompt, ask the user to complete it manually. Do not bypass these controls.
- Open the toolbar icon, confirm the manager loads, and inspect Settings → local download engine to verify the native host responds. Avoid downloading real third-party media during setup; use the synthetic fixtures for any optional tests.
- Tell the user that the session reuse toggle is enabled by default in the current version. They can disable it before use. Never export or share browser session tokens.

## 4. Hand back

State whether dependencies, host registration, extension load and native host response were verified. List any remaining user actions. Do not claim end-to-end success if the browser step is pending. Use only authorized downloads.
