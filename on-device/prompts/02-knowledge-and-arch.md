# 02 — Knowledge graph, codebase index & visualization

Install the local knowledge and architecture tools on this Mac (all local; no always-on launchd services or Tailscale required).

1. **Repowise**:
   - `uv tool install repowise`; report `repowise --version`.
   - Create a workspace at `~/repowise-workspace` pointing at my active local repos (ask me for the folder paths), then run `repowise workspace update`.
   - Register Repowise MCP for every installed agent CLI (`<R>` = full path to `repowise`, `<W>` = `~/repowise-workspace`):
     - Antigravity: `agy mcp add repowise -- <R> mcp <W>`
     - Claude Code: `claude mcp add -s user -t stdio repowise -- <R> mcp <W>`
     - Codex: `codex mcp add repowise -- <R> mcp <W>`
     Verify with each CLI's `mcp list`.
   - Install git hooks: `repowise hook install --workspace --security` (post-commit sync + pre-commit security check).
   - Note: run `repowise serve` on demand (`http://127.0.0.1:7338`) whenever you want the web UI — no background daemon needed.
2. **Graphify** (`Graphify-Labs/graphify`):
   - `uv tool install graphifyy` (or `"graphifyy[all]"`), report `graphify --version`.
   - Run `graphify install` to wire skills/instructions/hooks into the installed agent CLIs.
3. **LikeC4**:
   - `npm i -g likec4`, report `likec4 --version`.
4. **Archify** (`tt-a1i/archify`):
   - `npx skills add tt-a1i/archify -g`.
5. **Floorplan** (`haydenschmitty/floorplan`):
   - Claude Code: `claude plugin marketplace add haydenschmitty/floorplan && claude plugin install floorplan@floorplan`.
   - Codex (if used): **Plugins → Add a marketplace → `haydenschmitty/floorplan`**.

Report: installed versions, repos indexed, hook status, and MCP verification result.
