# 09 — Agent skills, knowledge graph & visualization tools

Install the stack's knowledge-graph, diagramming, YAGNI, and UI/UX agent skills/plugins on this Mac (requires Node.js 18+ and `uv`):

1. **Graphify** (`Graphify-Labs/graphify` — local tree-sitter knowledge graph for code, docs, schemas, PDFs):
   - `uv tool install graphifyy` (or `uv tool install "graphifyy[all]"`), report `graphify --version`.
   - Run `graphify install` to register skills/instructions/hooks for the installed agent CLIs.
2. **Archify** (`tt-a1i/archify` — interactive HTML/SVG architecture, workflow, sequence, data-flow & lifecycle diagrams):
   - `npx skills add tt-a1i/archify -g`.
3. **Floorplan** (`haydenschmitty/floorplan` — zoomable plain-English codebase map & health checks):
   - Claude Code: `claude plugin marketplace add haydenschmitty/floorplan && claude plugin install floorplan@floorplan`.
   - Codex (if used): **Plugins → Add a marketplace → `haydenschmitty/floorplan`**.
4. **Ponytail** (`dietrichgebert/ponytail` — YAGNI decision-ladder skill/plugin):
   - Skills CLI: `npx skills add DietrichGebert/ponytail --skill ponytail`.
   - Or as a plugin in Claude Code (`/plugin marketplace add DietrichGebert/ponytail`, then `/plugin install ponytail@ponytail`)
     or Codex (`codex plugin marketplace add DietrichGebert/ponytail && codex plugin add ponytail@ponytail`).
5. **Impeccable** (`https://impeccable.style/` — frontend design system & anti-AI-slop skill):
   - `npx impeccable install`. In frontend repos, run `/impeccable init` to create `DESIGN.md` / `PRODUCT.md`.
6. **UI/UX Pro Max** (`https://www.uupm.cc/`, `nextlevelbuilder/ui-ux-pro-max-skill` — local UI/UX design intelligence DB):
   - `npm install -g ui-ux-pro-max-cli`, report `uipro --version`.
   - Initialize globally or per frontend repo: `uipro init --ai all --global` (or target a specific CLI with `--ai claude|cursor|windsurf|copilot`).

Verify each installed CLI/skill is visible to the active agent runtime(s) and report installed versions / locations in one line each.
