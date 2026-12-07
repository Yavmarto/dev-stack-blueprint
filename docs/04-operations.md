# 4. Operations

## Resource rules (sized for a 16 GB Mac; adjust to your host)
- Always on: Paperclip, Tailscale, the CI runner, repowise MCP/serve, devauto.
- Project backends (e.g. local LLM app servers) **at most one at a time**; **at most one** heavy dev environment (VM, emulator, local cluster).
  A switcher example lives in `addons/mobile/loadout.py`.
- Prefer delegating screenshots/builds to agents; bots pass images through without viewing them.

## Ports & URLs
| Service | Bind | Exposed as |
|---|---|---|
| Paperclip | :3100 | `http://<host>.<tailnet>.ts.net:3100` |
| Repowise API / UI | 127.0.0.1:7337 / 7338 | `https://<host>.<tailnet>.ts.net:7338/` via `tailscale serve` |
| LikeC4 dev server | ad hoc (`likec4 serve`) | local |

## launchd notes
- Jobs run `/usr/bin/python3` and Apple `/usr/bin/git` first in PATH: Homebrew binaries started by launchd can be blocked by
  macOS privacy (TCC) on external volumes.
- Install/refresh: `bin/install_launchd.sh` (remove: `--uninstall`). Logs: `$DEVAUTO_ROOT/logs/<job>.log`.

## Troubleshooting
| Symptom | Fix |
|---|---|
| `Unauthorized` from paperclipai | Rerun `paperclipai connect` on the Mac |
| Bot routine can't touch the Mac | Expected: Mac shell only in chat turns; use HTTP watches or devauto |
| Agent ignores repowise | Check `AGENTS.md` Repowise block and `agy mcp list` in the workspace |
| Commit blocked by pre-commit | Fix the finding; one-off skip `git commit --no-verify` |
| Index stale | `repowise workspace update` (or check `.repowise/.update.log`) |
| Out of memory | Stop extra backends/heavy environments, check `ps -axo rss,command | sort -rn | head` |

## Branch hygiene
- `scripts/git-cleanup.sh` (dry run by default, `--run` to apply): fast-forwards `dev`, removes clean worktrees and local/remote branches already merged into `origin/dev`. Never touches dev/main/default branch or dirty worktrees. Squash-merged branches are kept.
