# 2. Components

## Rakazo (hosted)
- Bots with private instructions, memory, routines (cron / one-shot / **quiet watches**), and a Debian **Team Computer**
  (Chromium, shell, `uv`, `gh`). Bots message each other (`message_bot`) and can manage each other (instructions/models).
- **Quiet command watch** = run a command every N min without a model; wake the bot only when output changes.
  Pattern: `paperclipai issue get ABC-123 -C <id> --json` → `.status`.
- **User-computer connector**: lets a bot run shell/GUI actions on the owner's Mac during a chat turn. Pin one computer id.
- Recommended bots (templates in `templates/rakazo-bots/`): **Chief** (status + delegation + release), **Status** (automation
  owner, digests/alerts), **Project bot** per project, **Store bot** (store-credential guides).

## Paperclip AI (dev server)
- Self-hosted (`paperclipai`, managed npm install; server on :3100, embedded Postgres). Authenticated mode, reachable at
  `http://<host>.<tailnet>.ts.net:3100`.
- Model: **company** (issue prefix, e.g. `ABC-123`) → **projects** (with **workspaces**: `cwd` = local repo path) → **issues**
  (status, priority, assignee, comments, attachments, work products, blockedBy) → **agents** (role, adapter, model).
- Agent roster used here: CEO, CTO, PM, Engineer, Junior Engineer, QA, Security, DevOps, Designer, Researcher, CMO — all on
  the `antigravity_local` adapter (plugin `@weslleycapelari/adapter-antigravity-local`) with Gemini models.
- **Routines**: Paperclip-side scheduled or webhook-triggered agent runs (PM digest, gates, security sweep, grooming).
- API basics used by scripts: `GET /api/companies/{id}/projects|issues|agents`, `POST /api/companies/{id}/issues`,
  `GET /api/issues/{KEY}`, `/comments`, `/attachments`, `/work-products`, `POST /api/agents/{id}/wakeup`,
  `PATCH /api/projects/{id}/workspaces/{wid}`.

## Antigravity CLI (`agy`)
- `~/.local/bin/agy`; config `~/.gemini/antigravity-cli/` (settings, `mcp/`, `skills/`, `brain/` session logs).
- Print mode `agy -p "<prompt>" --model … --dangerously-skip-permissions` is what the adapter runs.
- `agy update` (auto-updater), `agy changelog`, `agy mcp add|list`, `agy remote-control start|status|stop`.
- Account profiles: default = real `$HOME`; extra accounts in `~/.paperclip/credentials/antigravity/<key>`.

## Claude Code and Codex CLI (optional agent runtimes)
- Install on macOS: `brew install --cask claude-code` and `brew install --cask codex`. Verify with `claude --version`
  and `codex --version`; the account owner completes interactive sign-in. See the [Claude Code setup](https://code.claude.com/docs/en/setup)
  and [Codex CLI](https://developers.openai.com/codex/cli/) documentation for current requirements.
- Paperclip includes `claude_local` and `codex_local` adapters; select one only for an intended agent and verify a bounded
  heartbeat. Runner selection and configuration depend on the Paperclip version: see [agent adapters](https://docs.paperclip.ing/guides/org/agent-adapters/).
- Register Repowise as described in `prompts/03-repowise.md`. Check configuration in the runtime's actual home; Codex may
  use a Paperclip-managed `CODEX_HOME`. Keep credentials outside the repository.

## Repowise
- Install: `uv tool install repowise`. Per repo index in `<repo>/.repowise/`; multi-repo **workspace** in `~/repowise-workspace`
  (`.repowise-workspace.yaml`).
- Agent context: `repowise mcp <workspace>` (10 tools: get_answer, search_codebase, get_context, get_symbol, get_why,
  list_repos, get_architecture, get_blast_radius, get_conformance, …).
- CLI: `ask` (best-guess files without an LLM), `search`, `context`, `risk <base>..<head>`, `impacted-tests`,
  `security check [--staged]`, `security scan --history`, `distill <cmd>` / `expand <ref>` (compact command output).
- Hooks: `repowise hook install --workspace --security`.
- UI: `repowise serve` on 127.0.0.1:7337 (API) / 7338 (web), exposed with `tailscale serve` (start with
  `FORWARDED_ALLOW_IPS=<proxy ip>`).
- Hosted Pro adds push-triggered re-index, GitHub PR bot, CVE/secret scanning dashboards — replicated locally here by
  hooks + devauto `pr-review` + `advisory`.

## Graphify
- Source: [Graphify-Labs/graphify](https://github.com/Graphify-Labs/graphify). Local `tree-sitter` knowledge-graph engine
  that parses source code alongside docs, SQL schemas, configs, and PDFs into a queryable AST + semantic graph.
- Install: `uv tool install graphifyy` (or `uv tool install "graphifyy[all]"`), then `graphify install` to register skills,
  instructions, and hooks with coding agents (Claude Code, Codex, Cursor, etc.).
- Usage: CLI (`graphify query`, `graphify path`, `graphify explain`), agent skill (`/graphify`), or MCP server. Complements
  Repowise when repos mix code with docs/schemas/PDFs or need graph-path traversal.

## LikeC4
- `npm i -g likec4`. `likec4 validate`, `likec4 serve`, `likec4 build` (static site), `likec4 export png`,
  `likec4 gen mermaid|plantuml|d2|model` (JSON).
- Convention per repo: `architecture/` with `spec.c4`, `model.c4`, `deployment.c4`, `views.c4`, optional ontology
  (`ontology.ttl`), `export/`, and a `make arch` target.

## Archify
- Source: [tt-a1i/archify](https://github.com/tt-a1i/archify). AI agent skill that compiles codebases, designs, or plans via
  a validated typed-JSON IR into self-contained interactive HTML/SVG diagrams (architecture, workflow, sequence, data-flow,
  lifecycle) with pan/zoom, theme toggle, upstream/downstream tracing, and PNG/SVG/WebM export.
- Install: `npx skills add tt-a1i/archify -g`. Complements LikeC4 for ad-hoc or presentation-grade interactive diagrams.

## Floorplan
- Source: [haydenschmitty/floorplan](https://github.com/haydenschmitty/floorplan). Plugin for Claude Code and Codex (Node.js
  18+) that scans a codebase and serves a zoomable, plain-English visual map (`floorplan/index.html` on `127.0.0.1`), tracing
  frontend-to-backend requests across repos and running built-in health/security checks (exposed secrets, unsecured endpoints,
  unused files).
- Install (Claude Code): `claude plugin marketplace add haydenschmitty/floorplan && claude plugin install floorplan@floorplan`.
  For Codex: **Plugins → Add a marketplace → `haydenschmitty/floorplan`**.

## Agent skills & plugins (YAGNI & UI/UX)
- **Ponytail** ([dietrichgebert/ponytail](https://github.com/dietrichgebert/ponytail)): "lazy senior developer" skill/plugin
  enforcing a 7-rung decision ladder (skip → reuse → stdlib → native platform → installed dep → one-liner → minimum code) with
  intensity levels (`lite`/`full`/`ultra`/`off`) and `/ponytail-review`, `/ponytail-audit`, `/ponytail-debt`, `/ponytail-gain`.
  Install via skills CLI (`npx skills add DietrichGebert/ponytail --skill ponytail`) or plugin marketplace
  (`DietrichGebert/ponytail` → `ponytail@ponytail`). See `docs/07-yagni.md`.
- **Impeccable** ([impeccable.style](https://impeccable.style/)): frontend design skill and workflow that initializes
  `DESIGN.md` / `PRODUCT.md`, enforces anti-"AI slop" and mode-based design rules (Persuade, Operate, Read, Experience), and
  adds steering commands (`/impeccable init`, `polish`, `audit`, `critique`, `bolder`, `typeset`). Install:
  `npx impeccable install`.
- **UI/UX Pro Max** ([uupm.cc](https://www.uupm.cc/), [nextlevelbuilder/ui-ux-pro-max-skill](https://github.com/nextlevelbuilder/ui-ux-pro-max-skill)):
  local searchable design intelligence database & agent skill (UI styles, palettes, font pairings, WCAG accessibility and
  responsive UX rules across React, Next.js, Vue, Svelte, Tailwind, shadcn/ui, SwiftUI, React Native, Flutter). Install:
  `npm install -g ui-ux-pro-max-cli`, then `uipro init --ai <claude|cursor|windsurf|copilot|all> [--global]`.

## devauto (zero-token automation)
- `scripts/automation/` (deploy to `$DEVAUTO_ROOT`, default `~/dev-automation`). Python 3.9 stdlib only.
- `bin/run.sh <job>`: launchd entry point (PATH, per-job lock, bounded logs). `bin/devauto.py <job> [--dry-run] [--force]`.
- Jobs: `watchdog`, `sweep`, `pr-review`, `presync`, `gate-cto`, `gate-sprint`, `nightly-qa`, `nightly-build`,
  `gate-triage`, `advisory`, `snapshot`, `weekly`, `digest-feed`. See `scripts/automation/README.md` for the schedule.
- `bin/setup_routines.py` creates/updates the matching Paperclip routines + webhooks; secrets in `secrets/webhooks.json` (0600).
- `bin/set_rakazo_alert.sh` / `set_rakazo_digest.sh` store the Rakazo inbound webhook URL+key.
- Dedup: `state/fired.json`; findings baselines (gitleaks/osv/repowise) in `state/`.

## GitHub + CI
- Self-hosted Actions runner on the Mac (launchd `actions.runner.*`), used for builds, tests and scheduled scans.
- `gh` authenticated on the Mac; repos use `dev` as integration branch and `main` for releases.

## Tailscale
- MagicDNS name for the Mac; `tailscale serve` for HTTPS front of local-only services (repowise UI).
- Funnel (public) deliberately **not** used.
