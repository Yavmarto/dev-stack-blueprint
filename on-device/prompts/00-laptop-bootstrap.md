# 00 — Daily-driver laptop bootstrap

Prepare this Mac as an on-device AI development workstation. Keep default sleep/power settings (do **not** disable sleep or install always-on daemons). Report each step in one line.

1. Check macOS version, chip, RAM, and free disk.
2. Ensure Homebrew, then install core tools:
   `brew install node git gh jq ripgrep gitleaks trivy`
   and `uv`: `curl -LsSf https://astral.sh/uv/install.sh | sh` (ensure `~/.local/bin` is on `PATH`).
   Verify Node.js is 18+.
3. Install the language toolchains my projects need (ask me which: e.g. Python, Go, Rust, Flutter/Dart, Xcode/Android — see `addons/`).
4. Authenticate GitHub CLI (`gh auth login`, web flow) and verify `git config user.name` and `user.email`.
5. Output a compact table of installed tool versions.
