Prepare this Mac as an always-on AI dev server. Work only on this Mac; report each step in one line.
1. Check macOS version, chip, RAM, free disk. Disable sleep on power (`sudo pmset -c sleep 0 disksleep 0`; ask me to run sudo
   if needed) and enable "start up automatically after power failure".
2. Ensure Homebrew, then: `brew install node git gh jq ripgrep gitleaks trivy` and `curl -LsSf https://astral.sh/uv/install.sh | sh`.
3. Install Tailscale (App Store or brew cask), sign in (I'll take over for login), enable MagicDNS + HTTPS certs in the admin
   console. Print this Mac's MagicDNS name.
4. The language toolchains your projects need (e.g. Node, Python, Go, Rust, JVM). Stack-specific extras: see `addons/`.
5. `gh auth login` (web flow; give me the code). Configure git user.name/email.
6. Optionally register a self-hosted GitHub Actions runner as a launchd service for my org/repos (ask which).
Output: a table of installed versions and the MagicDNS name.
