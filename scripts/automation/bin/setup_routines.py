#!/usr/bin/env python3
"""Idempotently create/refactor Paperclip routines + triggers. --dry-run prints the plan."""
import json, os, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import devauto_lib as L

DRY = "--dry-run" in sys.argv
TZ = os.environ.get("TZ", "UTC")
C = L.COMPANY

GUARD = """**Guardrails:** All development work and PRs target `dev`, never `main`. Never modify upstream third-party repos (e.g. `paperclipai/paperclip`). Never force-push, force-delete, reset, or remove dirty/active worktrees or branches without verified merge proof. Work in isolated worktrees, never in someone else's checkout. Skip anything that needs the owner's input, credentials, approvals or manual device actions: leave it with an owner and a link."""

SCRIPTS = """**Use scripts, not manual step-by-step commands** (they are deterministic and cost no tokens):
- `python3 ~/dev-automation/bin/devauto.py <projects|sweep|presync|snapshot|watchdog> --dry-run [--force]` — live project discovery, repo/PR/worktree inventory, CI status. State JSON lives in `~/dev-automation/state/` (`snapshot-latest.json`, `watchdog-latest.json`, `sweep-latest.json`, `night-inventory.json`, `night-queue.json`, `nightly-qa.json`, `nightly-build.json`, `weekly-audit.json`). Read these before re-scanning anything.
- QA: `python3 $MOBILE_PORTFOLIO/mobile-qa-loadout.py <app|all> <ios|android|both> --ref origin/dev` (single-slot lock; respect it).
- Builds: `$MOBILE_PORTFOLIO/build_and_deliver_apk.sh <project>`; Paperclip Mobile `scripts/build_and_deliver_apk.sh`, `scripts/build_macos_dmg.sh`, `scripts/run_integration_tests.sh`, `scripts/check_max_lines.py`.
- CI: `gh workflow run <workflow>.yml -R <owner/repo> --ref dev` and `gh run list/view` instead of re-running checks locally."""

FORMAT = """**Report format (mandatory).** Post one short comment on this routine run issue, deltas since the previous report only, one block per project:
```
project: <project-name>
changes: <material merges, PRs, builds or fixes since last report, with links>
blockers: <only real blockers preventing progress, with owner/link>
next steps: <concrete next step and owner>
Action needed: the owner needs to <exact decision/action with direct link>
```
Omit any field that does not apply. Never write "none", "no blockers" or filler. Omit quiet projects (at most one trailing line `Quiet: a, b`). Include `Action needed:` only when the owner personally must act. Then **mark this routine issue done** so skip_if_active never blocks the next pass."""

FINDINGS = """**Gate payload** (compact JSON from the zero-token script that woke you; on scheduled passes it says so): 

{{findings}}"""


def desc(body: str) -> str:
    return "\n\n".join([body.strip(), FINDINGS, SCRIPTS, GUARD, FORMAT])


ROUTINES = {
    "pm_status": dict(existing=os.environ.get("ROUTINE_PM_STATUS"), agent="PM",
        title="Project status digest and stalled-task recovery",
        schedules=[], webhook=True, drop_old_schedules=True,
        body="""Concise status digest for the company plus stalled-task recovery. Cover every active (non-archived, non-paused) project discovered at run time.

**When woken by the watchdog (gate `watchdog-stall`)**: recover only the issues in the payload. Use the authenticated Paperclip agent API and the issue's supported resume path with an explicit reason and the failed run ID. Retry only when the provider/runtime is ready or its cooldown / Retry-After has elapsed. Skip closed, deferred, active, already-queued, dependency- or approval-blocked and user-owned work; preserve the original assignee. Treat deterministic or repeated failures as blockers. At most one recovery attempt per failure; stop on persistent 429. Verify each retry actually queued. Post a 1–3 line note of what was restarted.

**The twice-daily digest is now posted to the owner's Rakazo chat by the Status bot; this routine has no schedule.** If you are ever run manually for a digest: do not re-scan repos. Read `~/dev-automation/state/snapshot-latest.json` (refreshed at 08:05 / 17:55: merges into dev, open PRs, red dev, failed scheduled CI, Box builds, QA loadouts, watchdog and night queue) plus Paperclip issue activity since your previous digest. The morning briefing covers overnight merges, fresh Box builds, QA/CI/OSV results and blockers; the evening wrap covers the day. Also apply the stalled-task recovery rules above to anything the snapshot lists. If `environmentBlockers` is non-empty (e.g. the Flutter toolchain unavailable to the nightly launchd jobs), report it once as `Action needed:` with the exact fix, then only again if it persists more than 3 days."""),
    "cto_integration": dict(existing=os.environ.get("ROUTINE_CTO_INTEGRATION"), agent="CTO",
        title="Merge project branches into dev and clean up worktrees",
        schedules=[], webhook=True, drop_old_schedules=True,
        body="""Integration pass, woken only when the zero-token gates (22:30 inventory → 23:00 gate, and the 2-hourly daytime PR & worktree sweeper) found something that needs judgment: merge conflicts, ready-but-unreviewed PRs, or eligible local-only branches. Deterministic work (fetch, auto-merge of approved green PRs, pruning provably-merged clean branches/worktrees) is already done by `devauto.py sweep`/`presync` — do not repeat it.

Start from the payload and `~/dev-automation/state/night-inventory.json` / `sweep-latest.json`; refresh with `devauto.py sweep --dry-run --force` rather than manual inventory.
- Resolve merge conflicts in an isolated integration worktree without dropping either side's intended changes; run the relevant checks; merge into `dev` via the GitHub PR.
- Review ready PRs targeting `dev`: verify checks and intent, approve and merge when correct, or request changes with specifics. Respect approvals, required checks, branch protection, drafts, deferred work and active ownership.
- Local-only branches: open a reviewed PR to `dev` when eligible; otherwise leave them with an owner.
- After each merge, verify the exact tip is included in `origin/dev` (or the merged PR's unchanged source tip for squash/rebase) before any cleanup. Leave ambiguous conflicts, failing checks and pending decisions intact with an owner and link. This pass runs first in the 23:00 quota wave so overnight coding starts from a clean `dev`."""),
    "eng_sprint": dict(agent="Engineer", title="Overnight autonomous build sprint (Engineer)", schedules=[], webhook=True,
        body="""Unattended overnight coding, woken at 23:30 (mode `sprint`) and possibly again at 04:15 (mode `second_pass`) by zero-token gates. Nobody is awake: never wait for input.

- **sprint**: take the issues in `pick` (top 1–2 unblocked autonomous `todo` items from `~/dev-automation/state/night-queue.json`). For each: check out the issue, implement in an isolated worktree branched from `origin/dev`, run the repo's lint/test scripts (`flutter analyze`, `flutter test`, `dart format --set-exit-if-changed`, `scripts/check_max_lines.py` where present), and open a clean PR targeting `dev` linked to the issue. Stop after 2 PRs or when quota is low.
- **second_pass**: first address `reviewChangesRequested` PR comments (push fixes to the same branch); if none, complete one item from `queueRemainder` or one small test-hardening task in the same way.
- If an issue turns out to need the owner, credentials, approvals or a physical device, comment why, set it blocked with the owner, and move on."""),
    "jr_sprint": dict(agent="Junior Engineer", title="Overnight autonomous build sprint (Junior Engineer)", schedules=[], webhook=True,
        body="""Unattended overnight work at 23:30, woken by a zero-token gate only when the night queue has a suitable item. Take the single issue in `pick` (documentation, tests, small scoped fixes). Implement in an isolated worktree from `origin/dev`, run the repo lint/test scripts, open a clean PR targeting `dev` linked to the issue. If it needs the owner, credentials, approvals or a device, comment why, set it blocked with the owner, and stop."""),
    "eng_ci_fix": dict(agent="Engineer", title="Fix red dev or repeatedly failing CI", schedules=[], webhook=True,
        body="""Woken only when deterministic CI shows `dev` is red (`redDev`), a scheduled/dispatched workflow failed (`failedScheduledCI`, e.g. nightly iOS simulator build), or a PR has been failing checks for over 2 hours (`failingPRs`). Open the linked run with `gh run view --log-failed`, reproduce with the repo scripts, fix in an isolated worktree from `origin/dev` (or push to the failing PR branch if you own it), and open/update a PR to `dev`. Trivial flakes: re-run once with `gh run rerun --failed` and note it. Repeated non-trivial failures without a clear fix: file a scoped issue with the evidence and owner."""),
    "ceo_agent_error": dict(agent="CEO", title="Escalation: agent stuck in error", schedules=[], webhook=True,
        body="""Woken by the watchdog only when an agent has stayed in `error` for more than 30 minutes (`erroredAgents`). Inspect the agent's recent failed runs and adapter configuration through the Paperclip API. Use normal sanctioned recovery (clear the error once the cause is fixed or was transient; reassign urgent work to a healthy agent with the same role) — never elevate credentials or change budgets/models without a clear cause. If the fix needs the owner (provider login, billing, credentials), say exactly what in `Action needed:`."""),
    "qa_triage": dict(agent="QA", title="Nightly QA triage", schedules=[], webhook=True,
        body="""Woken at 04:15 (second quota wave) only if something failed overnight: `qaLoadout` (01:30 `mobile-qa-loadout.py` results, see `~/dev-automation/state/nightly-qa.json` and the summary paths), `builds` (03:00 Box builds), `redDev` or `overnightCI` — and during the day for failed Android E2E / integration workflows. Triage each failure: read the evidence/logs, re-run the single failing loadout or workflow via the scripts to rule out flakes, bisect against recent `dev` merges (`git log origin/dev`), then file or update one scoped issue per real defect assigned to the right owner (Engineer for code, DevOps for build/infra) with the failing run link and suspected commit. Do not fix product code yourself."""),
    "devops_build": dict(agent="DevOps", title="Build, delivery and maintenance follow-up", schedules=[], webhook=True,
        body="""Woken only when the 03:00 conditional nightly build/delivery failed (`failedBuilds`), a release workflow failed, or the Sunday 22:00 audit found action items (`disk`, `stale` branches/worktrees older than 14 days, `outdated` packages). Diagnose with the existing build scripts (`build_and_deliver_apk.sh`, `build_macos_dmg.sh`) and `~/dev-automation/state/nightly-build.json` / `weekly-audit.json`. Fix infra issues directly; for code causes file a scoped issue for Engineer. Stale items: prune only with verified merge proof; otherwise list them with owners. Dependency bumps go in a PR to `dev`."""),
    "security": dict(agent="Security", title="Security advisories and weekly security sweep", schedules=[("Weekly security sweep", "0 1 * * 1")], webhook=True,
        body="""Two modes. **Webhook** (gate `watchdog-scheduled-ci`): a dependency advisory (OSV) scan or `release-access-check` failed — open the run, separate real high/critical advisories from coverage gaps, open a PR to `dev` bumping the affected package when a fixed version exists, else file a scoped issue with the advisory link and risk. **Weekly (Mon 01:00)**: process open security review tickets, low/medium advisories from the latest scans, and `release-access-check` status across active projects."""),
    "researcher_drift": dict(agent="Researcher", title="Weekly upstream API drift check", schedules=[("Sunday night", "0 23 * * 0")], webhook=False,
        body="""For each active project, compare the upstream backend's current API (release notes, OpenAPI/schema, changelog since the date in the doc) with the project's `docs/API_CAPABILITIES.md` on `origin/dev`. For each material drift (new/removed/changed endpoint, auth, version gate) file or update one scoped `backlog` issue in that project with links, and open a PR to `dev` updating `docs/API_CAPABILITIES.md` when the change is clear. Projects without drift go in `Quiet:`."""),
    "pm_grooming": dict(agent="PM", title="Weekly backlog grooming", schedules=[("Sunday night", "40 23 * * 0")], webhook=False,
        body="""Keep the overnight sprints stocked. For each active project, review `backlog` issues (including tonight's API-drift findings from Researcher) and promote ready, well-scoped items to `todo` with clear acceptance criteria and the right assignee (Engineer / Junior Engineer). Never promote items that need the owner's input, credentials, approvals or device actions — label those clearly instead. Aim for 3–6 autonomous `todo` items across the portfolio."""),
}


def ensure(key, spec, agents, hooks):
    agent_id = agents[spec["agent"]]["id"]
    body = {"title": spec["title"], "description": desc(spec["body"]), "assigneeAgentId": agent_id, "priority": "medium",
            "status": "active", "concurrencyPolicy": "skip_if_active", "catchUpPolicy": "skip_missed",
            "variables": [{"name": "findings", "label": "Gate findings (JSON)", "type": "textarea", "required": False,
                           "defaultValue": "Scheduled pass: no gate payload. Read ~/dev-automation/state/ for the latest snapshot."}]}
    existing = L.api("GET", f"/api/companies/{C}/routines")
    rid = spec.get("existing") or next((r["id"] for r in existing if r["title"] == spec["title"]), None)
    if DRY:
        print(f"[plan] {'update' if rid else 'create'} {key}: {spec['title']} -> {spec['agent']}; schedules={spec['schedules']} webhook={spec['webhook']}")
        return
    if rid:
        cur = L.api("GET", f"/api/routines/{rid}")
        r = L.api("PATCH", f"/api/routines/{rid}", {**body, "baseRevisionId": cur.get("latestRevisionId")})
    else:
        r = L.api("POST", f"/api/companies/{C}/routines", body)
        rid = r["id"]
    cur = L.api("GET", f"/api/routines/{rid}")
    trig = [t for t in cur.get("triggers", []) if not t.get("archived")]
    sched = [t for t in trig if t["kind"] == "schedule"]
    wanted = list(spec["schedules"])
    for t in sched:
        if wanted:
            label, cron = wanted.pop(0)
            L.api("PATCH", f"/api/routine-triggers/{t['id']}", {"label": label, "cronExpression": cron, "timezone": TZ, "enabled": True})
        else:
            L.api("PATCH", f"/api/routine-triggers/{t['id']}", {"archived": True, "enabled": False})
            print(f"  archived old schedule {t.get('label')} ({t.get('cronExpression')})")
    for label, cron in wanted:
        L.api("POST", f"/api/routines/{rid}/triggers", {"kind": "schedule", "label": label, "cronExpression": cron, "timezone": TZ})
    if spec["webhook"]:
        wh = [t for t in trig if t["kind"] == "webhook"]
        if key in hooks and any(t["publicId"] == hooks[key]["publicId"] for t in wh):
            pass
        else:
            pending = Path(L.STATE / f".trig-{key}.json")
            if key == "pm_status" and (L.STATE / ".trig-pm.json").exists():
                created = json.loads((L.STATE / ".trig-pm.json").read_text())
            else:
                created = L.api("POST", f"/api/routines/{rid}/triggers", {"kind": "webhook", "label": "devauto gate", "signingMode": "bearer", "replayWindowSec": 300})
            hooks[key] = {"routineId": rid, "triggerId": created["trigger"]["id"], "publicId": created["trigger"]["publicId"],
                          "secret": created["secretMaterial"]["webhookSecret"]}
            SECRETS = L.SECRETS
            SECRETS.write_text(json.dumps(hooks, indent=2))
            os.chmod(SECRETS, 0o600)
    cur = L.api("GET", f"/api/routines/{rid}")
    print(f"ok {key}: {cur['title']} [{cur['concurrencyPolicy']}/{cur['catchUpPolicy']}] triggers=" +
          ", ".join(f"{t['kind']}:{t.get('cronExpression') or t.get('publicId')}" for t in cur["triggers"] if not t.get("archived")))


def main():
    agents = L.agents_by_name()
    hooks = json.loads(L.SECRETS.read_text()) if L.SECRETS.exists() else {}
    only = [a for a in sys.argv[1:] if not a.startswith("--")]
    for k, spec in ROUTINES.items():
        if only and k not in only:
            continue
        ensure(k, spec, agents, hooks)
    if (L.STATE / ".trig-pm.json").exists() and "pm_status" in hooks and not DRY:
        (L.STATE / ".trig-pm.json").unlink()


if __name__ == "__main__":
    main()
