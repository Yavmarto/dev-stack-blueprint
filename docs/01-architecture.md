# 1. Architecture

Diagrams: `architecture/export/*.png` (source: `architecture/*.c4`, run `make serve` for the interactive site).

## The idea in one paragraph
One always-on Apple Silicon Mac is the **dev server**: it holds the repos, toolchains, signing identities, the CI runner,
**Paperclip AI** and its agent team, **Repowise** and **LikeC4**. **Rakazo** (hosted) is the human-facing layer: bots you chat
with from anywhere. Bots don't edit code themselves for heavy work; they **delegate** by creating Paperclip issues, then
watch them with zero-token quiet watches and report back in two lines. A deterministic **launchd automation layer (devauto)**
does everything that doesn't need judgment (merging green+approved PRs, pruning, nightly QA/builds, scans) and only fires a
Paperclip routine webhook when an agent must think. Everything talks over a **Tailscale tailnet**; nothing is public.

## Layers
| Layer | Component | Role | Token cost |
|---|---|---|---|
| Human | Owner on phone/laptop | Chats, approves releases/instruction changes | – |
| Front door | Rakazo bots (Chief, Status, per-project, helpers) | Status, delegation, release orchestration, alerts | Claude, only on chat / change |
| Orchestration | Paperclip AI (:3100, embedded Postgres) | Companies → projects → issues → agents; heartbeats, routines, webhooks | – |
| Workers | Paperclip agents via Antigravity CLI (`agy`) | Do repo work in worktrees, open PRs, build, upload | Gemini, per heartbeat |
| Knowledge | Repowise + Graphify | Codebase index (MCP/CLI/hooks/PR risk) + local tree-sitter knowledge graph (code, docs, schemas, PDFs) | ~0 (no LLM needed) |
| Design & Visualization | LikeC4 + Archify + Floorplan | Architecture-as-code (`.c4`), interactive HTML/SVG diagrams, zoomable plain-English codebase maps | 0 / per run |
| Agent skills & plugins | Ponytail, Impeccable, UI/UX Pro Max (`uupm.cc`) | YAGNI decision ladder; frontend design systems, anti-AI-slop rules & searchable UI/UX guidelines | 0 (prompt/local DB) |
| Automation | devauto (launchd) + GitHub Actions self-hosted runner | Deterministic gates, CI, builds, scans | 0 |
| Network | Tailscale (MagicDNS, `tailscale serve`) | Private reachability + HTTPS | – |

## Key relationships
- **Rakazo → Paperclip**: `paperclipai` CLI run on the dev Mac through Rakazo's user-computer connector (Mac's own CLI auth; no cookies, no MCP).
  Rakazo can only add *public HTTPS* MCP servers, so the Paperclip MCP is intentionally not used.
- **Rakazo → Mac**: the user-computer connector (`user_computer_shell/observe/act`) — only during chat turns; scheduled
  routines run on the Team Computer and can't reach the Mac's shell, only HTTP over the tailnet.
- **Paperclip → agents**: heartbeat scheduler wakes an agent on assignment, wakeup API, routine or webhook; the
  `antigravity_local` adapter runs `agy -p …` in the project workspace (`project.workspaces[].cwd`).
- **Agents → Repowise**: MCP server `repowise mcp` registered for `agy` (`~/.gemini/antigravity-cli/mcp/repowise`);
  repo `AGENTS.md` contains a Repowise block telling agents to call it first and to use `repowise distill`.
- **Bots/scripts → Repowise**: CLI on the Mac (`repowise ask|search|context|risk|security check|impacted-tests`).
- **Repos → Repowise**: `post-commit` hook queues an index sync; `pre-commit` hook blocks commits that add high+ findings.
- **devauto → GitHub/Repowise/Paperclip**: PR review comment + review issue; auto-merge approved+green; webhook gates.
- **devauto → Rakazo**: inbound routine webhook for instant alerts / digests (secrets in `$DEVAUTO_ROOT/secrets/*.json`).
- **Agents → LikeC4 / Archify / Floorplan**: agents author `architecture/*.c4` in project repos (`likec4 validate` + exports in CI/Make), generate interactive HTML/SVG architecture/flow diagrams with **Archify**, and produce zoomable plain-English codebase maps + health checks with **Floorplan**.
- **Agents → Graphify**: local `tree-sitter` knowledge graph (`graphify query|path|explain` or MCP) for structural + multimodal repo traversal alongside Repowise.
- **Agents → Ponytail / Impeccable / UI/UX Pro Max**: agent skills and plugins enforcing minimal YAGNI code (**Ponytail**) and structured, accessible frontend/UI design (**Impeccable** and **UI/UX Pro Max**).
- **Owner → agy Remote Control**: `agy remote-control start` registers the Mac at antigravity.google.com.

## Flows (dynamic views)
- `delegate` — bot → issue → agent → PR → comment → quiet watch → 2-line report.
- `prReview` — PR opened → devauto pr-review (repowise risk/security/tests) → comment + CTO/QA issue → approval → sweep merges.
- `release` — confirmed by owner → DevOps issue → merge done branches → CI green → build/package → publish (registry, store, or deploy target) → summary.
