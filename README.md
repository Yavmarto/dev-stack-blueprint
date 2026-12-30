# Dev Stack Blueprint — Rakazo × Paperclip AI × Repowise × LikeC4

A reproducible blueprint for an **AI-run software studio on one always-on Mac** — plus an **[On-Device (Daily Driver) edition](on-device/README.md)** if you develop directly on your laptop without a dedicated dev server:

- **Rakazo** bots are the chat front door (status, delegation, releases, alerts).
- **Paperclip AI** is the "company OS": projects, issues and a team of AI agents (CEO, CTO, Engineer, QA, DevOps…) that do the actual repo work.
- **Antigravity CLI (`agy`)** is the example agent runtime; Claude Code and Codex CLI are supported alternatives.
- **Repowise** gives agents, bots and scripts a pre-built map of every codebase (MCP + CLI + git hooks + PR risk/security).
- **Graphify** builds a local `tree-sitter` knowledge graph across code, docs, schemas, and PDFs (CLI + MCP + agent skill).
- **LikeC4**, **Archify**, and **Floorplan** cover architecture & visualization: architecture-as-code (`.c4`), interactive HTML/SVG technical diagrams, and zoomable plain-English codebase maps.
- **Agent skills & plugins** keep output sharp and lean: **Ponytail** (YAGNI decision ladder), **Impeccable** (frontend design systems & anti-AI-slop), and **UI/UX Pro Max** (`uupm.cc`, local UI/UX design intelligence).
- **devauto** is a zero-token launchd automation layer that only wakes an agent when judgment is needed.
- **Tailscale** keeps everything private; **GitHub Actions** runs CI on a self-hosted runner on the same Mac.

![Landscape](architecture/export/index.png)

## Repository layout

| Path | What |
|---|---|
| `docs/` | Architecture, components, workflows, operations, conventions |
| `architecture/` | LikeC4 model (`*.c4`) + exported PNGs (`export/`) |
| `prompts/` | Copy-paste prompts that rebuild this setup on a new machine / for a new project |
| `templates/rakazo-bots/` | Instruction templates for the Rakazo bots |
| `templates/launchd/` | Example launchd job |
| `scripts/paperclip-client/pc.py` | Legacy board-API client (Rakazo bots now use the `paperclipai` CLI on the Mac) |
| `scripts/automation/` | The devauto zero-token automation (reference implementation) |
| `on-device/` | Daily-driver laptop variant (no Paperclip/Rakazo/launchd daemons; local prompts, LikeC4 model & `local-review.sh`) |
| `addons/` | Optional stack-specific extras (e.g. `addons/mobile`: store releases, simulator load-out) |
| `scripts/inventory.sh` | Writes a snapshot of the live machine to `docs/inventory.local.md` (gitignored) |
| `config/stack.env.example` | All machine/company specific values live here |

## Quick start (new machine)

1. Read `docs/01-architecture.md` (10 min).
2. Run the prompts in `prompts/` in order (`00` → `09`) with your Rakazo bot (or any coding agent with shell access to the Mac).
3. `cp config/stack.env.example config/stack.env` and fill it in.
4. `make check` (validate diagrams, syntax-check scripts, secret scan).

## Keeping it up to date

- `make inventory` — snapshot versions, launchd jobs, Paperclip agents, repowise repos into `docs/inventory.local.md` (gitignored; never commit it).
- `make sync-automation` — pull the live `$DEVAUTO_ROOT/bin` back into `scripts/automation/bin` (then run `make personal` and fix anything it flags).
- `make diagrams` — validate + export the LikeC4 views; `make serve` opens the live LikeC4 site.
- Change the architecture in `architecture/*.c4` first, then the docs.

See `docs/06-updating.md`.

## Keeping code lean
See `docs/07-yagni.md`: YAGNI rules + **Ponytail** skill for every agent, PR scope flags, weekly code-growth alert.
