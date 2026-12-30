"""Idempotently add the YAGNI section to every Paperclip agent's AGENTS.md (between markers)."""
import sys, re
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
import devauto_lib as L
BASE = Path.home() / ".paperclip/instances/default/companies" / L.COMPANY / "agents"
START, END = "<!-- YAGNI:START -->", "<!-- YAGNI:END -->"
COMMON = """## Scope & workflow guardrails (complements Ponytail)
Code-level YAGNI (decision ladder, stdlib/native-first, minimal code/deps/tests) is enforced by **Ponytail**. In addition:
- Implement only the issue's acceptance criteria (and respect stated non-goals). No "while I'm here" extras.
- Check `repowise search`/`context` before writing new code to reuse what already exists in the repo.
- If a PR would exceed ~400 changed lines (excluding generated/lock files), split the work or explain why in the PR; justify any new dependency in the PR description.
- Ideas for "later" go into a Paperclip comment/backlog issue, not into code (reserve inline `ponytail:` comments for intentional code shortcuts harvested by `/ponytail-debt`)."""
ROLE = {
 "pm": "- Split work into small issues with explicit acceptance criteria and a stated non-goal list. One outcome per issue.",
 "ceo": "- Reject or split goals that don't map to a concrete user need now.",
 "cto": "- In reviews, request removal of anything not required by the issue (unused code, speculative abstractions, unjustified dependencies). Size alone is a reason to ask for a split.",
 "qa": "- In reviews, flag scope creep and untested extra code; ask for removal rather than more tests for it.",
 "designer": "- Design only the screens/states the issue needs; reuse existing components before proposing new ones.",
 "researcher": "- Recommend the simplest option that meets the need; say explicitly what is not needed yet.",
}
for name, a in L.agents_by_name().items():
    f = BASE / a["id"] / "instructions" / "AGENTS.md"
    if not f.exists():
        print("skip", name); continue
    extra = ROLE.get((a.get("role") or "").lower(), "")
    block = "\n".join([START, COMMON] + ([extra] if extra else []) + [END])
    s = f.read_text()
    s = re.sub(re.escape(START) + ".*?" + re.escape(END), block, s, flags=re.S) if START in s else s.rstrip() + "\n\n" + block + "\n"
    if "--apply" in sys.argv:
        f.write_text(s)
    print(("updated " if "--apply" in sys.argv else "would update "), name, a.get("role"))
