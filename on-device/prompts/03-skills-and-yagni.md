# 03 — Agent skills (YAGNI & UI/UX)

Install the lean-code and frontend design skills on this Mac:

1. **Ponytail** (`dietrichgebert/ponytail` — YAGNI 7-rung decision ladder):
   - Skills CLI: `npx skills add DietrichGebert/ponytail --skill ponytail`.
   - Or plugin install:
     - Claude Code: `/plugin marketplace add DietrichGebert/ponytail`, then `/plugin install ponytail@ponytail`
     - Codex: `codex plugin marketplace add DietrichGebert/ponytail && codex plugin add ponytail@ponytail`
2. **Impeccable** (`https://impeccable.style/` — frontend design system & anti-AI-slop):
   - `npx impeccable install`.
3. **UI/UX Pro Max** (`https://www.uupm.cc/`, `nextlevelbuilder/ui-ux-pro-max-skill`):
   - `npm install -g ui-ux-pro-max-cli`, report `uipro --version`.
   - Initialize globally: `uipro init --ai all --global` (or narrow with `--ai claude|cursor|windsurf|copilot`).
4. **PR scope check**:
   - Ponytail already covers code-level YAGNI; you don't need to duplicate `templates/agents/yagni.md` into `AGENTS.md` on a daily driver.
   - Verify `bash on-device/scripts/local-review.sh --help` works for on-demand PR scope (~400 lines / 10 new files / manifest changes), Repowise risk/security, and gitleaks checks.

Report installed versions/locations in one line each.
