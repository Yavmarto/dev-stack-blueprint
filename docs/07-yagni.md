# 7. Keeping code lean (YAGNI)

AI agents over-produce: speculative abstractions, helpers "for later", extra config, big PRs. The stack counters this at four points.
Nothing here deletes code automatically; it makes extra code visible and asks a human or reviewer agent to justify it.

| Layer | Mechanism | Where |
|---|---|---|
| Planning | PM writes small issues with acceptance criteria **and non-goals** | PM agent instructions (role extra) |
| Writing (code) | **Ponytail** ([dietrichgebert/ponytail](https://github.com/dietrichgebert/ponytail)) owns code-level craft: decision ladder (skip → stdlib → native platform → installed dep → one-liner → minimum code), safety rails, and `ponytail:` shortcut comments | Ponytail skill/plugin (`lite`/`full`/`ultra`, `/ponytail-review`, `/ponytail-audit`, `/ponytail-debt`, `/ponytail-gain`) |
| Writing (workflow) | Slim repo/process guardrails Ponytail doesn't know: `repowise` reuse first, acceptance criteria, ~400-line PR split, role extras (PM/CEO/CTO/QA/Designer/Researcher) | `templates/agents/yagni.md`, applied by `scripts/automation/bin/yagni_agents.py --apply` (idempotent, between markers) |
| Review | PR review adds a **Scope (YAGNI)** section: net lines, new files, manifest/dependency changes (generated/lock/dist/export files excluded). Any flag forces the **CTO** (not QA) as reviewer and asks "is all of this required by the issue?" | `devauto_review.py` (`scope()`), thresholds `DEVAUTO_SCOPE_LINES=400`, `DEVAUTO_SCOPE_NEW_FILES=10` |
| Trend | Weekly audit records net growth per repo on `dev` (7 days) and alerts the owner only on big jumps | `devauto.py weekly-audit` → `state/code-growth.json`, `DEVAUTO_GROWTH_NET_LINES=5000` |

## Dead code
`repowise dead-code` support depends on the language; check it finds something in your repo before relying on it. Otherwise add the
language's own tool to CI (e.g. `knip`/`ts-prune` for TS, `vulture` for Python, `deadcode` for Go, `cargo udeps` for Rust,
`dart_code_linter check-unused-code` for Dart) and let the weekly audit wake the CTO with its findings.

## Tuning
Start strict, loosen per repo via env vars if every PR is flagged. Exclude generated paths by extending `GENERATED`/`GEN_DIRS` in `devauto_review.py`.
