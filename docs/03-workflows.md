# 3. Workflows

## Status report ("status")
Bot runs `paperclipai project list` + `issue list` on the Mac → 2 sentences per active project. If the CLI says
Unauthorized, the owner reruns `paperclipai connect` on the Mac.

## Delegate work (the cheap way)
1. Bot writes an issue description file (goal, repo/worktree rules, steps, definition of done incl. what to comment/attach).
2. `paperclipai issue create --title … --description … --assignee-agent-id <agentId> --project-id <projectId> --priority high`.
3. Rakazo 15-min routine: `paperclipai issue get ABC-123 --json` on the Mac, quiet until done/blocked; then report
   `issue comments`, attach `issue work-products` images without opening them, cancel the routine.
4. Bot relays the agent's own summary in 2 lines.

## Local PR review bot
devauto `pr-review` (every 30 min daytime + inside `sweep`): for each open non-draft PR → `dev` whose head changed:
`repowise risk origin/dev...<head> --format markdown`, `repowise security check`, `repowise impacted-tests` → one marked PR
comment (upserted) → one Paperclip review issue (CTO; QA when small + low risk + clean). `sweep` auto-merges PRs that are
approved + green + mergeable and prunes provably merged branches/worktrees.

## Security
- Pre-commit: `repowise security check --staged` blocks high+.
- 06:23 `advisory`: OSV dependency scan + `repowise security scan --history` + `gitleaks` (history) + `trivy fs`; only **new**
  high/critical findings (fingerprint baseline) wake the Security agent.

## Release
Owner confirms ("it uploads to the stores") → one DevOps issue covering every project repo:
1. merge branches whose issues are done into `dev`, resolve conflicts; 2. push + CI until green; 3. build all apps, upload
build and publish to the project's target (package registry, container registry, deploy, app stores via `addons/mobile`); 4. remove merged branches/worktrees (never dev/main/unmerged); 5. per-repo summary
comment → done/blocked. Bot monitors and reports 2 sentences per project; store blockers are reported plainly.

## Architecture docs
Agent task: build `architecture/` LikeC4 model (L1–L3, deployment, dynamic/data-flow views, ontology), `likec4 validate`,
exports, `make arch`, PR to dev, attach 3 PNGs.

## Rename a project
Folder (leave a symlink), `gh repo rename`, `git remote set-url`, `git worktree move`/`repair`, Paperclip workspace `cwd`
+ `repoUrl` (PATCH), repowise workspace yaml + `repowise workspace update`, any MCP/agent config paths.

## Remote use
- Chat with Rakazo bots from anywhere.
- Antigravity Remote Control: `agy remote-control start --name "<Mac name>"` → antigravity.google.com.
- SSH over Tailscale for a full terminal.
