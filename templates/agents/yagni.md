<!-- YAGNI:START -->
## Scope & workflow guardrails (complements Ponytail)
Code-level YAGNI (decision ladder, stdlib/native-first, minimal code/deps/tests) is enforced by **Ponytail**. In addition:
- Implement only the issue's acceptance criteria (and respect stated non-goals). No "while I'm here" extras.
- Check `repowise search`/`context` before writing new code to reuse what already exists in the repo.
- If a PR would exceed ~400 changed lines (excluding generated/lock files), split the work or explain why in the PR; justify any new dependency in the PR description.
- Ideas for "later" go into a Paperclip comment/backlog issue, not into code (reserve inline `ponytail:` comments for intentional code shortcuts harvested by `/ponytail-debt`).
<!-- YAGNI:END -->

Role extras (appended per role by `scripts/automation/bin/yagni_agents.py`):
- **pm:** Split work into small issues with explicit acceptance criteria and a stated non-goal list. One outcome per issue.
- **ceo:** Reject or split goals that don't map to a concrete user need now.
- **cto:** In reviews, request removal of anything not required by the issue (unused code, speculative abstractions, unjustified dependencies). Size alone is a reason to ask for a split.
- **qa:** In reviews, flag scope creep and untested extra code; ask for removal rather than more tests for it.
- **designer:** Design only the screens/states the issue needs; reuse existing components before proposing new ones.
- **researcher:** Recommend the simplest option that meets the need; say explicitly what is not needed yet.
