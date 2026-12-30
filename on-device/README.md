# On-Device Stack (Daily Driver)

A lightweight, laptop-friendly version of the Dev Stack Blueprint for developing directly on your **daily driver Mac** — no always-on server, no background company OS, no chat bots, no Tailscale required.

You keep the full **knowledge, visualization, YAGNI, and UI/UX agent toolchain** locally, and replace always-on daemons with on-demand commands and git hooks.

## What changes vs. the Dev Server stack

| Layer | Always-on Dev Server (`../`) | On-Device Daily Driver (`on-device/`) |
|---|---|---|
| Host & power | Always-on Mac (`sleep 0`) | Normal laptop/desktop (default sleep & battery) |
| Front door | Rakazo bots (chat from phone) | Your terminal / IDE directly |
| Orchestration | Paperclip AI (:3100, Postgres, heartbeats, routines) | **Dropped** — drive agents directly (or via worktrees/subagents) |
| Agent runtime | `agy` / `claude` / `codex` via Paperclip adapters | **Antigravity (`agy`)**, **Claude Code**, or **Codex CLI** interactively |
| Knowledge | Repowise (launchd UI + `tailscale serve`) + Graphify | **Repowise** (MCP + CLI + git hooks; UI on demand) + **Graphify** |
| Visualization | LikeC4 + Archify + Floorplan | **LikeC4** + **Archify** + **Floorplan** (all local on `127.0.0.1`) |
| Skills & YAGNI | Paperclip `yagni_agents.py` (workflow/roles) + Ponytail + Impeccable + UI/UX Pro Max | **Ponytail** (code-level YAGNI) + `local-review.sh` (PR scope) + **Impeccable** + **UI/UX Pro Max (`uupm.cc`)** |
| Automation & CI | `devauto` (launchd jobs) + self-hosted Actions runner | **Git hooks** + on-demand `on-device/scripts/local-review.sh` + GitHub-hosted CI |
| Network | Tailscale tailnet + MagicDNS + `tailscale serve` | **Localhost only (`127.0.0.1`)** (Tailscale optional) |

## Layout

| Path | What |
|---|---|
| `on-device/prompts/` | Copy-paste setup prompts (`00` → `04`) for a daily-driver Mac |
| `on-device/architecture/` | Standalone LikeC4 model (`*.c4`) for the on-device stack |
| `on-device/scripts/local-review.sh` | On-demand pre-PR check: Repowise risk/security/tests + YAGNI scope + gitleaks |

## Quick start

1. Run the prompts in [`on-device/prompts/`](prompts/README.md) in order (`00` → `04`) in your local coding agent (`agy`, `claude`, or `codex`).
2. Work in git branches/worktrees off `dev` (see `../docs/05-conventions.md`).
3. Before opening a PR, run:
   ```bash
   bash on-device/scripts/local-review.sh
   ```
4. Start web UIs only when you need them:
   - `repowise serve` (`http://127.0.0.1:7338`)
   - `likec4 serve architecture` (local interactive C4 viewer)
   - Floorplan (`floorplan/index.html` on `127.0.0.1`)

## Daily-driver hygiene
- **Zero background daemons**: no launchd cron loops, no Postgres server, no self-hosted CI runner draining battery or RAM.
- **Pre-commit safety**: `repowise hook install --workspace --security` keeps the index fresh on commit and blocks high+ security findings before they leave your laptop.
- **Worktrees for parallel agents**: if you run multiple agents at once on the same repo, give each its own `git worktree` and clean up merged ones with `../scripts/git-cleanup.sh`.
- **Upgrade path**: if you later move to a dedicated always-on Mac, your `AGENTS.md`, `architecture/*.c4`, `DESIGN.md`, Repowise workspace, and Graphify/skill configs carry over unchanged.
