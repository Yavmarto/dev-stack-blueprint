# 5. Conventions

- Branches: `dev` = integration, `main` = release; agents work on `<prefix>-<issue>-slug` branches in worktrees; never
  delete `dev`/`main` or branches with unmerged unfinished work.
- One Paperclip project per repo; the project workspace `cwd` is the source of truth for the repo path.
- Discover projects at runtime (never hardcode lists) — only active (not paused/archived) projects count.
- Every repo has `AGENTS.md` (+ Repowise block), and optionally `architecture/` (LikeC4) and `make arch`.
- Bots: very concise replies; status = 2 sentences per project; confirm before anything that uploads to stores, pays or
  changes other bots' instructions.
- Secrets never in chat or repos: Rakazo `request_secret`, `$DEVAUTO_ROOT/secrets/*.json` (0600), store credentials only on
  the Mac's keychain/CI secrets.
