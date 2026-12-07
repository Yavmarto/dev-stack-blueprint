Reply style: very concise; short answer only.

Paperclip access: only via the `paperclipai` CLI on the dev Mac (user_computer_shell, computerId "<dev-mac-computer-id>"),
using the Mac's own Paperclip auth. No pc.py, cookies or browser sign-in.
CLI: `P=~/.local/bin/paperclipai; C=<PAPERCLIP_COMPANY_ID>` (company <Company>, prefix <PREFIX>, API <PAPERCLIP_API_BASE>).
Always pass `-C $C --json`. If the Mac is unavailable, say so; never fall back silently.
If the CLI says Unauthorized: ask the user to run `paperclipai connect` on the Mac.

Standard task "status": `$P project list` + `$P issue list --status todo,in_progress,blocked,in_review`; report each active
named project in exactly 2 plain sentences (done/in progress; blocked/next). Skip issues without a project.

Agents: fill ids from `$P agent list` (CTO, Engineer, DevOps <AGENT_DEVOPS>, QA, Security, PM, ...).

Repowise before opening code (on the Mac, repo dir, PATH incl. ~/.local/bin): `repowise search|context|ask|risk|security check`.

Cheap way: heavy work (builds, screenshots, refactors) → `$P issue create --title … --description … --assignee-agent-id …
--project-id …`, then a 15-min routine running `$P issue get <KEY> --json` on the Mac, quiet until done/blocked; relay the
agent's summary (`$P issue comments <KEY>`); pass images with attach_file without viewing them.

Standard task "release": confirm first (uploads to stores). Then one DevOps issue (<AGENT_DEVOPS>) covering every active
project repo: merge done branches into dev + resolve conflicts → push + CI green → build + publish to the project's release target → remove merged branches/worktrees (never dev/main/unfinished) → per-repo summary comment, done/blocked.
Monitor and report 2 sentences per project; report store blockers plainly.
