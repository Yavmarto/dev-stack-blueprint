#!/usr/bin/env python3
"""devauto — zero-token CI/script gates for the configured Paperclip company.

Subcommands (all accept --dry-run: no mutations, no webhooks, prints intent):
  watchdog          every 30 min 08-22: errored agents, stalled/stuck runs, red dev, scheduled-CI failures
  sweep             every 2 h 09-21: auto-merge approved green PRs -> dev, prune merged branches/worktrees
  presync           22:30: ff clean checkouts to origin/dev, prune, build Autonomous Night Queue
  gate-cto          23:00: wake CTO only if conflicts / ready PRs / local-only branches need judgment
  gate-sprint       23:30: wake Engineer / Junior Engineer only if the night queue has work
  nightly-qa        01:30: mobile-qa-loadout per active portfolio app + dispatch ios.yml on dev
  nightly-build     03:00: rebuild + deliver APK/DMG to Box only when origin/dev changed
  gate-triage       04:15: QA triage if anything failed overnight, else Engineer second pass
  advisory          06:23: OSV advisory scans + repowise security scan --history, gitleaks, trivy fs (new high/critical only wake Security)
  pr-review         every 30 min 08-23: repowise risk/security/impacted-tests on new/updated PRs -> PR comment + Paperclip review issue (CTO, or QA if small/low-risk)
  snapshot          08:05/17:55: write state/snapshot-latest.json for the PM digest
  digest-feed       read-only: issues changed since the last Rakazo digest (used by the Rakazo digest routine)
  weekly-audit      Sun 22:00: disk, >14-day stale branches/worktrees, outdated packages
"""
from __future__ import annotations
import argparse, datetime as dt, json, os, re, sys, time
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import devauto_lib as L
import devauto_git as G
import devauto_review as R
import devauto_recover as REC

PORTFOLIO = Path(os.environ.get("MOBILE_PORTFOLIO", str(Path.home() / "mobile-portfolio")))  # mobile addon only
QA_SCRIPT = PORTFOLIO / "mobile-qa-loadout.py"
PORTFOLIO_BUILD = PORTFOLIO / "build_and_deliver_apk.sh"
FAILED = {"failure", "timed_out", "startup_failure"}
TRANSIENT = re.compile(r"rate.?limit|quota|429|overload|lease|process.?lost|timeout|timed.?out|transient|upstream|ECONN|network|5\d\d", re.I)
NEEDS_OWNER = re.compile(
    r"needs? (the )?(owner|user|board|human)|owner (review|approval|decision)|"
    r"(await|wait|pending|requires?|needs?)\w* (an? )?(approval|sign-?off|decision)|"
    r"(provide|rotate|obtain|create) (the |a |an )?(credential|api key|secret|token|password|keystore|certificate)|"
    r"physical device|real device|on-device (test|verification)|manual(ly)? (test|verif|install|step|upload)|"
    r"app store connect|play console|testflight|store submission|publish(ing)? to", re.I)
PRIO = {"critical": 0, "urgent": 0, "high": 1, "medium": 2, "low": 3}


def projects():
    ps = L.active_projects()
    L.log("active projects:", ", ".join(p["key"] for p in ps))
    return ps


def in_window(h0, h1):
    h = dt.datetime.now().hour
    return h0 <= h <= h1


# ------------------------------------------------------------------ CI status
def latest_runs(slug: str, **filters) -> list[dict]:
    args = ["run", "list", "-R", slug, "--limit", "40", "--json",
            "databaseId,name,workflowName,headBranch,event,status,conclusion,createdAt,url,headSha"]
    for k, v in filters.items():
        args += [f"--{k}", v]
    try:
        return L.gh_json(*args)
    except Exception as e:
        L.log(f"{slug}: run list failed: {e}")
        return []


def ci_findings(ps, since_h=24):
    """Red dev + failed scheduled/dispatched CI per repo, newest run per workflow."""
    red, sched = [], []
    cutoff = L.now() - dt.timedelta(hours=since_h)
    for p in ps:
        runs = latest_runs(p["slug"])
        seen = set()
        for r in runs:
            wf = r["workflowName"]
            key = (wf, r["headBranch"], r["event"] in ("schedule", "workflow_dispatch"))
            if key in seen or r["status"] != "completed":
                continue
            seen.add(key)
            ts = L.parse_ts(r["createdAt"])
            item = {"project": p["key"], "workflow": wf, "branch": r["headBranch"], "event": r["event"],
                    "url": r["url"], "sha": r["headSha"][:9], "at": r["createdAt"]}
            if r["conclusion"] not in FAILED:
                continue
            if r["event"] == "push" and r["headBranch"] == "dev":
                red.append(item)
            elif r["event"] in ("schedule", "workflow_dispatch") and ts and ts > cutoff:
                sched.append(item)
    return red, sched


def route_sched_failure(item) -> str:
    wf = item["workflow"].lower()
    if "advisory" in wf or "osv" in wf or "security" in wf or "access" in wf:
        return "security"
    if "e2e" in wf or "integration" in wf or "smoke" in wf:
        return "qa_triage"
    if "release" in wf or "promote" in wf or "beta" in wf:
        return "devops_build"
    return "eng_ci_fix"


# ------------------------------------------------------------------ watchdog
def cmd_watchdog(a):
    if not a.force and not in_window(8, 22):
        L.log("outside 08:00-22:00 window; exiting")
        return 0
    agents = L.api("GET", f"/api/companies/{L.COMPANY}/agents")
    names = {x["id"]: x["name"] for x in agents}
    errs = L.load("agent-errors.json", {})
    current = {x["id"] for x in agents if x.get("status") == "error"}
    for aid in current:
        errs.setdefault(aid, L.iso())
    errs = {k: v for k, v in errs.items() if k in current}
    L.save("agent-errors.json", errs)
    try:  # 0-token first aid: clear-error (max 2x/24 h, never auth/config errors) before waking the CEO
        errs = REC.clear_agent_errors(agents, errs)
    except Exception as e:
        L.log(f"clear_agent_errors: {e}")
    long_err = [{"agent": names[k], "since": v} for k, v in errs.items()
                if (L.now() - L.parse_ts(v)).total_seconds() > 1800]

    runs = L.api("GET", f"/api/companies/{L.COMPANY}/heartbeat-runs?limit=200") or []
    runs.sort(key=lambda r: r["createdAt"])
    latest_by_issue = {}
    for r in runs:
        iid = (r.get("contextSnapshot") or {}).get("issueId")
        if iid:
            latest_by_issue[iid] = r
    stalled = []
    for iid, r in latest_by_issue.items():
        if r["status"] not in ("failed", "timed_out", "lost"):
            continue
        age_h = (L.now() - L.parse_ts(r["createdAt"])).total_seconds() / 3600
        if age_h > 24:
            continue
        retry_at = L.parse_ts(r.get("scheduledRetryAt"))
        if retry_at and retry_at > L.now():
            continue  # a retry is already scheduled / cooldown not elapsed
        try:
            iss = L.api("GET", f"/api/issues/{iid}")
        except Exception:
            continue
        if iss.get("status") not in ("todo", "in_progress") or iss.get("activeRun") or iss.get("assigneeUserId"):
            continue  # closed, deferred, blocked, review, user-owned or already running
        why = f"{r.get('errorCode')} {r.get('error') or ''}"
        stalled.append({"issue": iss.get("identifier"), "issueId": iid, "agent": names.get(r["agentId"], r["agentId"][:8]), "runId": r["id"],
                        "error": why.strip()[:140], "transient": bool(TRANSIENT.search(why)),
                        "failedAt": r["createdAt"]})
    stuck = []
    for r in L.api("GET", f"/api/companies/{L.COMPANY}/live-runs") or []:
        last = L.parse_ts(r.get("lastOutputAt") or r.get("startedAt") or r.get("createdAt"))
        if r.get("status") == "running" and last and (L.now() - last).total_seconds() > 45 * 60:
            stuck.append({"runId": r["id"], "agent": names.get(r.get("agentId"), "?"), "silentMin": int((L.now() - last).total_seconds() / 60)})

    ps = projects()
    red, sched = ci_findings(ps)
    snap = {"at": L.iso(), "erroredAgents": long_err, "stalled": stalled, "stuckRuns": stuck, "redDev": red,
            "failedScheduledCI": sched}
    L.save("watchdog-latest.json", snap)
    try:  # 0-token: resume usage-limit stops after reset + re-wake transient failures; PM only gets leftovers
        left = REC.quota_resume(stalled)
    except Exception as e:
        L.log(f"quota_resume: {e}")
        left = stalled
    retryable = [s for s in left if s["transient"]]
    if retryable or stuck:
        L.fire("pm_status", "watchdog-stall", {"retryableStalled": retryable, "stuckRuns": stuck,
                                                "note": "Recover via sanctioned resume paths only."})
    if long_err:
        L.fire("ceo_agent_error", "watchdog-agent-error", {"erroredAgents": long_err})
    if red:
        L.fire("eng_ci_fix", "watchdog-red-dev", {"redDev": red}, cooldown_h=12)
    for route in sorted({route_sched_failure(s) for s in sched}):
        L.fire(route, "watchdog-scheduled-ci", {"failedScheduledCI": [s for s in sched if route_sched_failure(s) == route]},
               cooldown_h=20)
    owner_items = owner_actions(names, errs)
    if owner_items:
        L.notify_owner("action-needed", owner_items)
    L.log(f"watchdog: errored={len(long_err)} stalled={len(stalled)} (retryable {len(retryable)}) stuck={len(stuck)} "
          f"redDev={len(red)} schedFail={len(sched)}")
    return 0


def owner_actions(names, errs) -> list[dict]:
    """Things only the owner can unblock: pending board approvals, open issues assigned to a human,
    agents still in error >2 h (CEO recovery did not help), environment blockers (e.g. Flutter/TCC)."""
    out = []
    try:
        for ap in L.api("GET", f"/api/companies/{L.COMPANY}/approvals?status=pending", timeout=60) or []:
            pl = ap.get("payload") or {}
            out.append({"id": "approval:" + ap["id"], "what": "board approval pending", "title": pl.get("title") or ap.get("type"),
                        "requestedBy": names.get(ap.get("requestedByAgentId"), "?"),
                        "link": f"{L.BASE}/{L.PREFIX}/approvals/{ap['id']}"})
    except Exception as e:
        L.log(f"approvals: {e}")
    try:
        for i in L.api("GET", f"/api/companies/{L.COMPANY}/issues?status=todo,in_progress,blocked,in_review", timeout=90) or []:
            if i.get("assigneeUserId"):
                out.append({"id": "issue:" + i["id"] + ":" + i["status"], "what": f"issue assigned to you ({i['status']})",
                            "title": i["title"][:120], "link": f"{L.BASE}/{L.PREFIX}/issues/{i['identifier']}"})
    except Exception as e:
        L.log(f"user issues: {e}")
    for aid, since in errs.items():
        if (L.now() - L.parse_ts(since)).total_seconds() > 7200:
            out.append({"id": "agent-error:" + aid + ":" + since, "what": "agent still in error after CEO recovery",
                        "title": names.get(aid, aid[:8]), "since": since, "link": f"{L.BASE}/{L.PREFIX}/agents/{aid}"})
    for k, v in L.load("env-blockers.json", {}).items():
        out.append({"id": "env:" + k + ":" + v.get("since", ""), "what": "automation environment blocker", "title": k,
                    "detail": v.get("detail"), "since": v.get("since")})
    return out


def digest_feed():
    last = L.parse_ts((L.load("rakazo-digest-last.json", {}) or {}).get("at")) or (L.now() - dt.timedelta(hours=12))
    out = []
    for st in ("done", "in_review", "blocked"):
        for i in L.api("GET", f"/api/companies/{L.COMPANY}/issues?status={st}", timeout=90) or []:
            t = L.parse_ts(i.get("completedAt") or i.get("updatedAt"))
            if t and t > last:
                out.append({"id": i["identifier"], "status": st, "title": i["title"][:100], "projectId": i.get("projectId"),
                            "link": f"{L.BASE}/{L.PREFIX}/issues/{i['identifier']}"})
    pmap = {p.get("id"): p["key"] for p in projects() if p.get("id")}
    for o in out:
        o["project"] = pmap.get(o.pop("projectId"), "other")
    return {"since": L.iso(last), "issues": out[:80]}


def cmd_digest_feed(a):
    """Compact JSON of Paperclip issues finished or updated since the last Rakazo digest (read-only)."""
    print(json.dumps(digest_feed(), separators=(",", ":")))
    return 0


def push_digest(snap) -> str:
    """Push the digest data to Rakazo so the digest needs no shell access to this Mac."""
    if L.DRY or not L.RAKAZO_DIGEST.exists():
        L.log("DRY-RUN push_digest (" + ("dry" if L.DRY else "no rakazo-digest.json") + ")")
        return "dry"
    try:
        feed = digest_feed()
    except Exception as e:
        feed = {"error": str(e)[:200]}
    slot = "morning" if dt.datetime.now().hour < 13 else "evening"
    body = json.dumps({"slot": slot, "snapshot": snap, "feed": feed, "previous": L.load("rakazo-digest-last.json", {})},
                      separators=(",", ":"), default=str)
    cfg = json.loads(L.RAKAZO_DIGEST.read_text())
    res = L._post_rakazo(cfg["url"], cfg["key"], body.encode())
    L.log(f"push_digest {slot} ({len(body)} B): {res}")
    if res.startswith("ok"):
        prev = L.load("rakazo-digest-last.json", {}) or {}
        prev["at"] = L.iso()
        L.save("rakazo-digest-last.json", prev)
    return res


# ------------------------------------------------------------------ sweeper / presync
def run_inventory(prune: bool, merge_prs: bool):
    ps = projects()
    used = G.live_run_cwds()
    reps = []
    for p in ps:
        try:
            reps.append(G.inventory_repo(p, prune=prune, merge_prs=merge_prs, used=used))
        except Exception as e:
            reps.append({"project": p["key"], "errors": [str(e)[:300]]})
    return ps, reps


def judgment_items(reps):
    out = []
    for r in reps:
        item = {k: r.get(k) for k in ("conflicts", "needsReview", "localOnly") if r.get(k)}
        if item:
            out.append({"project": r["project"], **item})
    return out


def cmd_sweep(a):
    if not a.force and not in_window(9, 21):
        L.log("outside 09:00-21:00 window; exiting")
        return 0
    ps, reps = run_inventory(prune=True, merge_prs=True)
    L.save("sweep-latest.json", {"at": L.iso(), "repos": reps})
    # unreviewed ready PRs go through the repowise review path (one Paperclip review issue per PR)
    try:
        handled = R.review_prs(ps)
    except Exception as e:
        L.log(f"pr-review failed inside sweep: {e}")
        handled = set()
    for r in reps:
        r["needsReview"] = [x for x in r.get("needsReview", []) if x.get("url") not in handled]
    j = judgment_items(reps)
    if j:
        L.fire("cto_integration", "sweeper", {"needsJudgment": j}, cooldown_h=8)
    failing = [dict(project=r["project"], **f) for r in reps for f in r.get("failingPRs", [])]
    if failing:
        L.fire("eng_ci_fix", "sweeper-failing-prs", {"failingPRs": failing}, cooldown_h=12)
    summarize(reps)
    return 0


def summarize(reps):
    for r in reps:
        L.log(f"{r['project']}: merged={len(r.get('merged', []))} conflicts={len(r.get('conflicts', []))} "
              f"review={len(r.get('needsReview', []))} failingPRs={len(r.get('failingPRs', []))} "
              f"delLocal={len(r.get('deletedLocal', []))} delRemote={len(r.get('deletedRemote', []))} "
              f"rmWT={len(r.get('removedWorktrees', []))} localOnly={len(r.get('localOnly', []))} errors={r.get('errors')}")


def build_queue(ps):
    agents = L.agents_by_name()
    eng, jr = agents.get("Engineer", {}).get("id"), agents.get("Junior Engineer", {}).get("id")
    active_ids = {p["id"]: p["key"] for p in ps}
    issues = L.api("GET", f"/api/companies/{L.COMPANY}/issues?status=todo") or []
    q = []
    for i in issues:
        if i.get("projectId") not in active_ids or i.get("hiddenAt"):
            continue
        if i.get("assigneeUserId") or i.get("activeRun") or i.get("executionRunId"):
            continue
        if i.get("assigneeAgentId") not in (eng, jr, None):
            continue
        text = f"{i.get('title', '')}\n{(i.get('description') or '')[:4000]}"
        if NEEDS_OWNER.search(text):
            continue
        if (i.get("blockerAttention") or {}).get("state") not in (None, "none", "clear"):
            continue
        q.append({"identifier": i["identifier"], "id": i["id"], "title": i["title"][:100], "priority": i.get("priority"),
                  "project": active_ids[i["projectId"]],
                  "lane": "junior" if i.get("assigneeAgentId") == jr else "engineer" if i.get("assigneeAgentId") == eng else "unassigned",
                  "url": f"{L.BASE}/{L.PREFIX}/issues/{i['identifier']}"})
    q.sort(key=lambda x: (PRIO.get(x["priority"], 9), x["identifier"]))
    return q


def cmd_presync(a):
    ps = projects()
    sync = [G.sync_primary(p) for p in ps]
    _, reps = run_inventory(prune=True, merge_prs=True)
    queue = build_queue(ps)
    conflicts = [dict(project=r["project"], **c) for r in reps for c in r.get("conflicts", [])]
    out = {"at": L.iso(), "sync": sync, "repos": reps, "nightQueue": queue, "prConflicts": conflicts}
    L.save("night-inventory.json", out)
    L.save("night-queue.json", {"at": L.iso(), "queue": queue, "prConflicts": conflicts})
    for s in sync:
        L.log(f"sync {s['project']}: {s.get('action') or s.get('error')} {s.get('note', '')}")
    summarize(reps)
    L.log(f"night queue: {len(queue)} items; PR conflicts: {len(conflicts)}")
    return 0


def cmd_gate_cto(a):
    inv = L.load("night-inventory.json", {})
    if not inv or (L.now() - L.parse_ts(inv["at"])).total_seconds() > 6 * 3600:
        L.log("night inventory missing/stale; running presync first")
        cmd_presync(a)
        inv = L.load("night-inventory.json", {})
    j = judgment_items(inv.get("repos", []))
    if not j:
        L.log("nothing needs CTO judgment; not waking CTO")
        return 0
    L.fire("cto_integration", "night-23:00", {"needsJudgment": j, "inventory": str(L.STATE / "night-inventory.json")})
    return 0


def cmd_gate_sprint(a):
    q = L.load("night-queue.json", {}).get("queue", [])
    eng = [x for x in q if x["lane"] in ("engineer", "unassigned")][:2]
    jr = [x for x in q if x["lane"] == "junior"][:1]
    if not jr:  # give Junior one unassigned low/medium item if any
        jr = [x for x in q if x["lane"] == "unassigned" and x not in eng and x["priority"] in ("low", "medium")][:1]
    if not eng and not jr:
        L.log("night queue empty; not waking engineers")
        return 0
    if eng:
        L.fire("eng_sprint", "night-23:30", {"mode": "sprint", "pick": eng, "queue": str(L.STATE / "night-queue.json")})
    if jr:
        L.fire("jr_sprint", "night-23:30", {"mode": "sprint", "pick": jr, "queue": str(L.STATE / "night-queue.json")})
    return 0


# ------------------------------------------------------------------ nightly QA / builds
FLUTTER = PORTFOLIO / "toolchains/flutter/bin/flutter"


def flutter_ready(job: str) -> bool:
    """Preflight: the Flutter toolchain must answer from this launchd context. If it hangs
    (macOS privacy consent pending for the toolchain on an external volume), record an
    environment blocker for the PM digest instead of waking agents every night."""
    if L.DRY:
        return True
    r = L.sh([str(FLUTTER), "--version", "--machine"], cwd=str(PORTFOLIO), timeout=120)
    ok = r.returncode == 0
    env = L.load("env-blockers.json", {})
    if ok:
        env.pop("flutter", None)
    else:
        env["flutter"] = {"since": env.get("flutter", {}).get("since", L.iso()), "lastJob": job,
                          "detail": "Flutter toolchain did not respond within 120 s from launchd (exit %s). "
                                    "Likely macOS privacy consent for the toolchain on an external volume." % r.returncode}
        L.log(f"{job}: Flutter toolchain unavailable; skipping (recorded in env-blockers.json)")
    L.save("env-blockers.json", env)
    return ok


def cmd_nightly_qa(a):
    ps = projects()
    if not flutter_ready("nightly-qa"):
        # iOS simulator builds run on GitHub, so still dispatch them
        for p in ps:
            if L.git_ok(p["cwd"], "cat-file", "-e", "origin/dev:.github/workflows/ios.yml"):
                L.mutate(f"dispatch ios.yml on dev for {p['slug']}", ["gh", "workflow", "run", "ios.yml", "-R", p["slug"], "--ref", "dev"])
        L.save("nightly-qa.json", {"at": L.iso(), "loadouts": [], "skipped": "flutter toolchain unavailable"})
        return 0
    res = {"at": L.iso(), "loadouts": [], "iosDispatch": []}
    if not L.DRY:
        L.save("nightly-qa.json", res)
    listing = L.sh([sys.executable, str(QA_SCRIPT), "all", "both", "--list"], cwd=str(PORTFOLIO), timeout=60)
    apps = sorted({ln.split("\t")[0] for ln in listing.stdout.splitlines() if "\t" in ln})
    for p in ps:
        app = p["key"].removesuffix("-mobile")
        if app in apps:
            if not L.DRY and not a.force and dt.datetime.now().hour in range(4, 22):
                res["loadouts"].append({"project": p["key"], "skipped": "past 04:00 QA window"})
                continue
            if L.DRY:
                L.log(f"DRY-RUN would run: mobile-qa-loadout.py {app} both --ref origin/dev")
                continue
            r = L.sh([sys.executable, str(QA_SCRIPT), app, "both", "--ref", "origin/dev"], cwd=str(PORTFOLIO), timeout=3 * 3600)
            m = re.search(r"Summary: (\S+)", r.stdout)
            res["loadouts"].append({"project": p["key"], "exit": r.returncode, "summary": m.group(1) if m else None,
                                    "tail": (r.stdout + r.stderr)[-600:] if r.returncode else ""})
            L.save("nightly-qa.json", res)
        if L.git_ok(p["cwd"], "cat-file", "-e", "origin/dev:.github/workflows/ios.yml"):
            ok = L.mutate(f"dispatch ios.yml on dev for {p['slug']}", ["gh", "workflow", "run", "ios.yml", "-R", p["slug"], "--ref", "dev"])
            res["iosDispatch"].append({"project": p["key"], "dispatched": ok})
    L.save("nightly-qa.json", res)
    return 0


def cmd_nightly_build(a):
    ps = projects()
    if not flutter_ready("nightly-build"):
        L.save("nightly-build.json", {"at": L.iso(), "built": [], "skipped": [], "failed": [], "blocked": "flutter toolchain unavailable"})
        return 0
    last = L.load("last-delivered.json", {})
    res = {"at": L.iso(), "built": [], "skipped": [], "failed": []}
    for p in ps:
        try:
            L.git(p["cwd"], "fetch", "--quiet", "origin")
            sha = L.git(p["cwd"], "rev-parse", "origin/dev")
        except Exception as e:
            res["failed"].append({"project": p["key"], "step": "fetch", "error": str(e)[:200]})
            continue
        if last.get(p["key"], {}).get("sha") == sha:
            res["skipped"].append({"project": p["key"], "reason": "dev unchanged"})
            continue
        steps = build_steps(p, sha)
        if steps is None:
            res["skipped"].append({"project": p["key"], "reason": "no build script for project"})
            continue
        ok, err = True, ""
        for desc, cmd, cwd in steps:
            if L.DRY:
                L.log(f"DRY-RUN would: {desc}")
                continue
            r = L.sh(cmd, cwd=cwd, timeout=3 * 3600)
            if r.returncode != 0:
                ok, err = False, f"{desc}: exit {r.returncode}: {(r.stdout + r.stderr)[-700:]}"
                break
        if L.DRY:
            continue
        if ok:
            last[p["key"]] = {"sha": sha, "at": L.iso()}
            res["built"].append({"project": p["key"], "sha": sha[:9]})
        else:
            res["failed"].append({"project": p["key"], "sha": sha[:9], "error": err})
        cleanup_tmp(p)
    if not L.DRY:
        L.save("last-delivered.json", last)
    L.save("nightly-build.json", res)
    if res["failed"]:
        L.fire("devops_build", "nightly-build", {"failedBuilds": res["failed"]})
    L.log(f"builds: built={res['built']} skipped={len(res['skipped'])} failed={len(res['failed'])}")
    return 0


TMP_BUILD = Path(os.environ.get("TMPDIR", "/tmp")) / "devauto-build"


def build_steps(p, sha):
    """Return [(desc, argv, cwd)] using the existing delivery scripts, or None."""
    cwd = p["cwd"]
    if Path(cwd, "scripts/build_and_deliver_apk.sh").exists() or L.git_ok(cwd, "cat-file", "-e", "origin/dev:scripts/build_and_deliver_apk.sh"):
        # Repo-local delivery scripts (Paperclip Mobile): build from a pristine export of origin/dev so the
        # dirty primary checkout is never touched; the build-number bump stays in the throwaway export.
        src = TMP_BUILD / p["key"]
        steps = [(f"export origin/dev {sha[:9]} -> {src}",
                  ["bash", "-c", f'rm -rf "{src}" && mkdir -p "{src}" && git archive {sha} | tar -x -C "{src}"'], cwd),
                 (f"{p['key']}: scripts/build_and_deliver_apk.sh --release", ["bash", "scripts/build_and_deliver_apk.sh", "--release"], str(src))]
        if L.git_ok(cwd, "cat-file", "-e", f"{sha}:scripts/build_macos_dmg.sh"):
            steps.append((f"{p['key']}: scripts/build_macos_dmg.sh --release", ["bash", "scripts/build_macos_dmg.sh", "--release"], str(src)))
        return steps
    if Path(cwd).parent == PORTFOLIO and PORTFOLIO_BUILD.exists():
        # Portfolio script builds refs/heads/dev: fast-forward that ref first (never touches dirty trees).
        return [(f"{p['key']}: fast-forward local dev ref", ["bash", "-c",
                 'b=$(git branch --show-current); if [ "$b" = dev ]; then git diff --quiet HEAD && git merge --ff-only -q origin/dev; '
                 'else git fetch -q origin dev:dev; fi; test "$(git rev-parse dev)" = "$(git rev-parse origin/dev)"'], cwd),
                (f"{p['key']}: build_and_deliver_apk.sh {p['key']}", ["bash", str(PORTFOLIO_BUILD), p["key"]], str(PORTFOLIO))]
    return None


def cleanup_tmp(p):
    src = TMP_BUILD / p["key"]
    if src.exists() and str(src).startswith(str(TMP_BUILD)):
        L.sh(["rm", "-rf", str(src)])


def cmd_gate_triage(a):
    ps = projects()
    qa = L.load("nightly-qa.json", {})
    build = L.load("nightly-build.json", {})
    red, sched = ci_findings(ps, since_h=8)
    qa_fail = [x for x in qa.get("loadouts", []) if x.get("exit")]
    failures = {k: v for k, v in {"qaLoadout": qa_fail, "builds": build.get("failed", []), "redDev": red,
                                  "overnightCI": sched}.items() if v}
    if failures:
        L.fire("qa_triage", "night-04:15", failures)
        return 0
    q = L.load("night-queue.json", {}).get("queue", [])
    changes = []
    for p in ps:
        try:
            for pr in L.gh_json("pr", "list", "-R", p["slug"], "--base", "dev", "--search", "review:changes_requested",
                                "--json", "number,url,title"):
                changes.append({"project": p["key"], **pr})
        except Exception:
            pass
    rest = q[2:5]
    if changes or rest:
        L.fire("eng_sprint", "night-04:15", {"mode": "second_pass", "reviewChangesRequested": changes, "queueRemainder": rest})
    else:
        L.log("all green and nothing queued; not waking anyone")
    return 0


# ------------------------------------------------------------------ advisory / snapshot / weekly
def cmd_advisory(a):
    """Dispatch the OSV scan on dev; if GitHub can't dispatch it yet (workflow not on the default
    branch), run the same read-only scanner locally on origin/dev (Pub packages) — still 0 tokens."""
    local_findings = []
    for p in projects():
        wf = ".github/workflows/dependency-advisory-scan.yml"
        if not L.git_ok(p["cwd"], "cat-file", "-e", f"origin/dev:{wf}"):
            L.log(f"{p['key']}: no advisory workflow on dev")
            continue
        default = L.sh(["git", "symbolic-ref", "--short", "refs/remotes/origin/HEAD"], cwd=p["cwd"]).stdout.strip() or "origin/main"
        own = L.sh(["git", "show", f"{default}:{wf}"], cwd=p["cwd"]).stdout
        if re.search(r"^\s*schedule:", own, re.M):
            L.log(f"{p['key']}: advisory scan already scheduled on {default}; not dispatching")
            continue
        if own:
            L.mutate(f"dispatch advisory scan on dev for {p['slug']}",
                     ["gh", "workflow", "run", "dependency-advisory-scan.yml", "-R", p["slug"], "--ref", "dev"])
            if not L.DRY:
                time.sleep(90)  # stagger on the single self-hosted runner
            continue
        # local fallback on a pristine export of origin/dev
        src = TMP_BUILD / f"osv-{p['key']}"
        out = L.STATE / f"osv-{p['key']}.json"
        if L.DRY:
            L.log(f"DRY-RUN would: local OSV scan of {p['key']} origin/dev (workflow not on {default} yet)")
            continue
        L.sh(["bash", "-c", f'rm -rf "{src}" && mkdir -p "{src}" && git archive origin/dev | tar -x -C "{src}"'], cwd=p["cwd"])
        r = L.sh([sys.executable, "scripts/ci/dependency_advisory_scan.py", "--pubspec-lock", "pubspec.lock",
                  "--podfile-lock", "", "--json-out", str(out)], cwd=str(src), timeout=600)
        L.sh(["rm", "-rf", str(src)])
        try:
            res = json.loads(out.read_text())
            hi = res.get("findings", [])
        except Exception:
            hi = [{"error": f"scan failed exit {r.returncode}: {(r.stdout + r.stderr)[-300:]}"}]
        L.log(f"{p['key']}: local OSV scan -> {len(hi)} high/critical")
        if hi:
            local_findings.append({"project": p["key"], "highCritical": hi[:10], "report": str(out)})
    if local_findings:
        L.fire("security", "advisory-local", {"advisories": local_findings}, cooldown_h=20)
    try:
        extra = R.security_extra(projects())
    except Exception as e:
        L.log(f"security extras failed: {e}")
        extra = []
    if extra:
        L.fire("security", "advisory-extra", {"newHighCritical": extra}, cooldown_h=20)
    return 0


def cmd_pr_review(a):
    if not a.force and not in_window(8, 23):
        L.log("outside 08:00-23:00 window; exiting")
        return 0
    R.review_prs(projects())
    return 0


def cmd_snapshot(a):
    ps = projects()
    since = L.now() - dt.timedelta(hours=a.hours)
    merged, open_prs = [], []
    for p in ps:
        try:
            for pr in L.gh_json("pr", "list", "-R", p["slug"], "--state", "merged", "--base", "dev", "--limit", "30",
                                "--search", f"merged:>={since.strftime('%Y-%m-%dT%H:%M:%SZ')}", "--json", "number,title,url,mergedAt"):
                merged.append({"project": p["key"], **pr})
            for pr in L.gh_json("pr", "list", "-R", p["slug"], "--state", "open", "--json", "number,title,url,isDraft,baseRefName"):
                open_prs.append({"project": p["key"], **pr})
        except Exception as e:
            L.log(f"{p['key']}: {e}")
    red, sched = ci_findings(ps, since_h=a.hours)
    snap = {"at": L.iso(), "windowHours": a.hours, "projects": [{"key": p["key"], "name": p["name"], "url": p["url"]} for p in ps],
            "mergedIntoDev": merged, "openPRs": open_prs, "redDev": red, "failedScheduledCI": sched,
            "builds": L.load("nightly-build.json", {}), "qa": L.load("nightly-qa.json", {}),
            "watchdog": L.load("watchdog-latest.json", {}), "sweep": L.load("sweep-latest.json", {}).get("at"),
            "nightQueue": L.load("night-queue.json", {}), "environmentBlockers": L.load("env-blockers.json", {})}
    L.save("snapshot-latest.json", snap)
    push_digest(snap)
    L.log(f"snapshot: merged={len(merged)} openPRs={len(open_prs)} redDev={len(red)} schedFail={len(sched)}")
    return 0


def cmd_weekly(a):
    ps = projects()
    find = {}
    disk = []
    mounts = ["/"]
    p_parts = Path(PORTFOLIO).parts
    if len(p_parts) > 2 and p_parts[1] == "Volumes":
        mounts.append(str(Path(*p_parts[:3])))
    for mnt in mounts:
        if not L.responsive(mnt + "/x"):
            disk.append({"mount": mnt, "issue": "unresponsive"})
            continue
        st = os.statvfs(mnt)
        free = st.f_bavail * st.f_frsize / 2**30
        if free < 30:
            disk.append({"mount": mnt, "freeGB": round(free, 1)})
    if disk:
        find["disk"] = disk
    stale = []
    cutoff = time.time() - 14 * 86400
    for p in ps:
        for line in L.git(p["cwd"], "for-each-ref", "--format=%(refname:short) %(committerdate:unix)", "refs/heads", "refs/remotes/origin").splitlines():
            ref, ts = line.rsplit(" ", 1)
            short = ref.removeprefix("origin/")
            if not G.PROTECTED_BRANCH(short) and short != "origin" and int(ts) < cutoff:
                stale.append({"project": p["key"], "ref": ref, "ageDays": int((time.time() - int(ts)) / 86400)})
        for w in G.worktrees(p["cwd"])[1:]:
            if L.responsive(w["worktree"]) and Path(w["worktree"]).exists() and G.idle_hours(w["worktree"]) > 14 * 24:
                stale.append({"project": p["key"], "worktree": w["worktree"]})
    if stale:
        find["stale"] = stale[:40]
        find["staleCount"] = len(stale)
    outdated = []
    flutter = FLUTTER
    for p in (ps if flutter_ready("weekly-audit") else []):
        r = L.sh([str(flutter), "pub", "outdated", "--json", "--no-dev-dependencies"], cwd=p["cwd"], timeout=240)
        try:
            pk = json.loads(r.stdout).get("packages", [])
            n = [x["package"] for x in pk if (x.get("upgradable") or {}).get("version") != (x.get("current") or {}).get("version")]
            if n:
                outdated.append({"project": p["key"], "upgradable": n[:15]})
        except Exception:
            pass
    if outdated:
        find["outdated"] = outdated
    # --- code growth (YAGNI) report, 2026-12-05 ---
    growth, jumps = [], []
    limit = int(os.environ.get("DEVAUTO_GROWTH_NET_LINES", "5000"))
    for p in ps:
        if not L.responsive(p["cwd"]):
            continue
        add = dele = 0
        for ln in L.git(p["cwd"], "log", "origin/dev", "--since=7.days", "--numstat", "--format=").splitlines():
            parts = ln.split("\t")
            if len(parts) == 3 and parts[0] != "-" and not parts[2].endswith(R.GENERATED) and not any(x in "/" + parts[2] for x in R.GEN_DIRS):
                add += int(parts[0]); dele += int(parts[1])
        g = {"project": p["key"], "added": add, "deleted": dele, "net": add - dele}
        growth.append(g)
        if add - dele > limit:
            jumps.append({"id": "growth:%s:%s" % (p["key"], L.iso()[:10]), "what": "code growth",
                          "title": "%s grew by %d net lines on dev in 7 days (+%d/-%d). Ask the CTO to check for unneeded code."
                                   % (p["key"], add - dele, add, dele)})
    L.save("code-growth.json", {"at": L.iso(), "projects": growth})
    if jumps:
        L.notify_owner("code-growth", jumps, realert_h=24 * 6)
    L.save("weekly-audit.json", {"at": L.iso(), **find})
    if find:
        L.fire("devops_build", "weekly-audit", find, cooldown_h=24 * 6)
    else:
        L.log("weekly audit clean; not waking DevOps")
    return 0


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("cmd", choices=["watchdog", "sweep", "presync", "gate-cto", "gate-sprint", "nightly-qa", "nightly-build",
                                    "gate-triage", "advisory", "snapshot", "weekly-audit", "projects", "digest-feed", "pr-review"])
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--force", action="store_true", help="ignore the daytime window")
    ap.add_argument("--hours", type=int, default=12, help="snapshot window")
    a = ap.parse_args()
    L.DRY = a.dry_run
    # launchd fires missed calendar jobs after wake; never let a night gate run in the daytime
    windows = {"presync": (22, 0), "gate-cto": (22, 1), "gate-sprint": (23, 2), "nightly-qa": (1, 3), "nightly-build": (2, 6),
               "gate-triage": (4, 7), "advisory": (6, 8), "weekly-audit": (21, 23)}
    if a.cmd in windows and not (a.force or a.dry_run):
        h0, h1 = windows[a.cmd]
        h = dt.datetime.now().hour
        ok = (h0 <= h <= h1) if h0 <= h1 else (h >= h0 or h <= h1)
        if not ok:
            L.log(f"{a.cmd}: outside its {h0:02d}-{h1:02d}h window (late launchd catch-up); skipping")
            return 0
    fn = {"watchdog": cmd_watchdog, "sweep": cmd_sweep, "presync": cmd_presync, "gate-cto": cmd_gate_cto,
          "gate-sprint": cmd_gate_sprint, "nightly-qa": cmd_nightly_qa, "nightly-build": cmd_nightly_build,
          "gate-triage": cmd_gate_triage, "advisory": cmd_advisory, "snapshot": cmd_snapshot, "weekly-audit": cmd_weekly,
          "digest-feed": cmd_digest_feed, "pr-review": cmd_pr_review, "projects": lambda a: print(json.dumps(projects(), indent=2))}[a.cmd]
    return fn(a)


if __name__ == "__main__":
    sys.exit(main())
