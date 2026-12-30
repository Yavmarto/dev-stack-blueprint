# Replication prompts

Paste each prompt into a Rakazo bot that has the user-computer connector to the target Mac (or into any coding agent with a
shell on it). Run in order. Replace `<…>` placeholders; every prompt asks the agent to verify and report briefly.
Values you create along the way go into `config/stack.env`.

| # | Prompt | Result |
|---|---|---|
| 00 | host-bootstrap | Mac prepared: Homebrew, Node, uv, gh, Tailscale, toolchains, power/sleep |
| 01 | paperclip | Paperclip running on :3100 over the tailnet, company + agents |
| 02 | antigravity | `agy` installed, adapter plugin, models, Remote Control; optional Claude Code and Codex CLI |
| 03 | repowise | Workspace, MCP for agents, hooks, UI via tailscale serve |
| 04 | likec4 | LikeC4 installed + architecture task template |
| 05 | automation | devauto deployed with launchd, Paperclip routines, Rakazo alert webhook |
| 06 | rakazo-bots | Chief / Status / Project bots with instructions + Paperclip access |
| 07 | add-project | Onboard a new repo/project into all of the above |
| 08 | yagni-guardrails | Agents told to build only what's needed; PR scope flags; weekly growth alert |
| 09 | agent-skills | Graphify, Archify, Floorplan, Ponytail, Impeccable, and UI/UX Pro Max (`uupm.cc`) |
| 90 | update-blueprint | Refresh this repo from the live machine |
