<!-- YAGNI:START -->
## Build only what's needed (YAGNI)
- Implement exactly what the issue's acceptance criteria ask. No "while I'm here" extras, no speculative abstractions, options, config, helpers, layers or future-proofing.
- Prefer the smallest change: reuse existing code (check `repowise search`/`context` first), edit before adding, delete before writing. Removing code is a valid outcome.
- No new dependency unless it clearly replaces more code than it adds; justify it in the PR description.
- No new files/modules/patterns for one-off use. Three similar lines beat a premature abstraction.
- Tests cover the behaviour you changed, not hypothetical cases.
- If a PR would exceed ~400 changed lines (excluding generated/lock files), split the work or explain why in the PR.
- Ideas for "later" go into a Paperclip comment/backlog issue, not into code.
<!-- YAGNI:END -->

Role extras (appended per role by `scripts/automation/bin/yagni_agents.py`):
- **pm:** Split work into small issues with explicit acceptance criteria and a stated non-goal list. One outcome per issue.
- **ceo:** Reject or split goals that don't map to a concrete user need now.
- **cto:** In reviews, request removal of anything not required by the issue (unused code, speculative abstractions, unjustified dependencies). Size alone is a reason to ask for a split.
- **qa:** In reviews, flag scope creep and untested extra code; ask for removal rather than more tests for it.
- **designer:** Design only the screens/states the issue needs; reuse existing components before proposing new ones.
- **researcher:** Recommend the simplest option that meets the need; say explicitly what is not needed yet.
