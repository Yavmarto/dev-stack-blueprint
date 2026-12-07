Install Repowise on this Mac and wire it into agents, bots and git.
1. `uv tool install repowise`; ensure ~/.local/bin on PATH. Report `repowise --version`.
2. Create a workspace at ~/repowise-workspace containing every active Paperclip project repo (read each project's workspace
   `cwd` from the Paperclip API — don't hardcode). Index everything (`repowise workspace update`).
3. Agents: register the MCP server for Antigravity (`agy mcp add repowise -- repowise mcp ~/repowise-workspace` or the
   equivalent), verify with a test `agy -p` run in one repo that calls repowise tools. Add the Repowise block to each repo's
   AGENTS.md (repowise can generate it) telling agents to call repowise first and to use `repowise distill`.
   Also register it for every agent CLI on the Mac (user scope, `<R>` = full repowise path, `<W>` = ~/repowise-workspace):
   `claude mcp add -s user -t stdio repowise -- <R> mcp <W>`, `codex mcp add repowise -- <R> mcp <W>`,
   `gemini mcp add -s user repowise <R> -- mcp <W> --transport stdio`; verify with each CLI's `mcp list`.
4. Hooks: `repowise hook install --workspace --security` (post-commit sync + pre-commit security check).
5. UI: start `repowise serve` on 127.0.0.1:7337/7338 as a launchd service with FORWARDED_ALLOW_IPS set to the proxy address,
   then `tailscale serve --bg --https=7338 http://127.0.0.1:7338`. Give me the URL.
6. No LLM key is required; `repowise ask` returns best-guess files without one.
Report: repos indexed, hook status per repo, MCP test result, UI URL.
