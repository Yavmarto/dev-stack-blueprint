# 04 — Onboard a local project

Onboard project `"<name>"` at `<path>` into the on-device stack:

1. Confirm the repo is cloned at `<path>` with `dev` as the integration branch (and `main` for releases).
2. **Repowise**: add `<path>` to `~/repowise-workspace` (`repowise workspace add <path>`), run `repowise workspace update`, and run `repowise hook install --security` inside `<path>`.
3. **`AGENTS.md`**: ensure `<path>/AGENTS.md` includes:
   - the Repowise block (call Repowise first; use `repowise distill` for noisy commands), and
   - the YAGNI block from `templates/agents/yagni.md` (between `YAGNI:START` / `YAGNI:END` markers).
4. **Optional — Architecture**:
   - If the repo needs architecture-as-code, scaffold `architecture/` (`spec.c4`, `model.c4`, `deployment.c4`, `views.c4`, `make arch`) and verify `likec4 validate architecture`.
   - For quick interactive visuals or onboarding maps, use `/archify` or ask Floorplan ("Make me a floorplan of this app").
5. **Optional — Frontend UI**:
   - Run `/impeccable init` in `<path>` to create `DESIGN.md` / `PRODUCT.md`.
6. Run `bash <blueprint-path>/on-device/scripts/local-review.sh --base origin/dev` inside `<path>` as a smoke test.

Report each step in one line.
