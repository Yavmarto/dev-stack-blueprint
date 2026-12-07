# Dev-stack automation (the company)

Zero-token CI/script gates that only wake Paperclip agents when judgment is needed.
Projects and workspaces are discovered at run time from the Paperclip API (no hardcoded list).

| Time (local, `TZ`) | launchd job | What | Wakes (only if needed) |
|---|---|---|---|
| every 30 min 08:00–22:00 | watchdog | errored agents, stalled/stuck runs, red `dev`, failed scheduled CI | PM recovery (webhook), CEO (agent error >30 min), Engineer (red dev), Security/QA/DevOps (scheduled CI) |
| 09:10–21:10 every 2 h | sweep | auto-merge approved+green+mergeable PRs → dev, prune provably-merged branches/worktrees | CTO (conflicts, unreviewed ready PRs, local-only branches), Engineer (PRs failing >2 h) |
| 22:30 | presync | ff clean checkouts / local dev refs, prune, build night queue | – |
| 23:00 | gate-cto | | CTO integration (wave 1) |
| 23:30 | gate-sprint | | Engineer + Junior Engineer sprint (wave 1) |
| 01:30 | nightly-qa | `mobile-qa-loadout.py` per active app + dispatch `ios.yml` on dev | – |
| 03:00 | nightly-build | APK/DMG → Box only when `origin/dev` changed | DevOps on failure |
| 04:15 | gate-triage | | QA triage on any failure, else Engineer second pass (wave 2) |
| 06:23 | advisory | OSV scans on dev (dispatch, or local read-only scan until the workflow is on main) | Security on high/critical |
| 06:23 / 07:17 | GitHub schedules | Paperclip Mobile OSV scan + Android E2E | picked up by watchdog |
| 08:05, 17:55 | snapshot | `state/snapshot-latest.json` for PM digest | – |
| 08:15, 18:00 | Paperclip schedule | PM digest | PM |
| Sun 22:00 | weekly-audit | disk, >14-day stale refs/worktrees, outdated packages | DevOps if action needed |
| Sun 23:00 / 23:40, Mon 01:00 | Paperclip schedules | Researcher API drift, PM grooming, Security sweep | – |

Commands: `bin/devauto.py <cmd> --dry-run [--force]`; routines: `bin/setup_routines.py [--dry-run] [key...]`.
Webhook secrets: `secrets/webhooks.json` (0600, never print). Findings dedup: `state/fired.json`.
Install/refresh launchd: `bin/install_launchd.sh` (remove: `bin/install_launchd.sh --uninstall`).
Notes: launchd jobs run `/usr/bin/python3` and Apple `/usr/bin/git` first in PATH because Homebrew binaries
are blocked by macOS privacy (TCC) from external volumes when started by launchd.
