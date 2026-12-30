# 01 — Local agent runtime(s)

Set up my interactive coding agent CLI(s) on this Mac (no Paperclip server or Rakazo bots).

1. **Antigravity CLI (`agy`)**: install to `~/.local/bin/agy`, run `agy update`, and let me complete Google OAuth sign-in. Report `agy --version`.
2. **Optional — Claude Code**: `brew install --cask claude-code`; verify `claude --version`; let me run `claude` to sign in interactively.
3. **Optional — Codex CLI**: `brew install --cask codex`; verify `codex --version`; let me run `codex login` interactively.
4. Smoke test each installed CLI in one repo with a trivial prompt ("reply with the repo name and current git branch").
5. Never copy credentials or tokens into any repository or log.
