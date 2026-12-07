"""devauto_recover — 0-token recovery that used to need PM/CEO agent runs.

quota_resume():  issues stopped by a provider usage limit ("hit your 5-hour limit · resets 9:30pm")
                 or a transient failed run -> once the reset time passed: blocked->todo + wake the assignee.
clear_agent_errors(): agents in status=error -> POST /agents/:id/clear-error (max 2x per 24 h each);
                 auth/credential/config errors are never cleared (owner alert instead).
Both return what they could NOT fix, so callers only fire agent routines / owner alerts for leftovers.
"""
from __future__ import annotations
import datetime as dt, os, re
from zoneinfo import ZoneInfo
import devauto_lib as L

AMS = ZoneInfo(os.environ.get("TZ", "UTC"))  # local timezone from stack.env
LIMIT = re.compile(r"(hit your [\w\- ]*limit|usage limit|rate.?limit|quota (exceeded|exhausted)|429)", re.I)
RESETS = re.compile(r"resets\s+(?:at\s+)?(\d{1,2})(?::(\d{2}))?\s*([ap]m)?", re.I)
NO_AUTO = re.compile(r"auth|credential|login|unauthori[sz]ed|forbidden|api key|token|permission|org.?chain|config", re.I)
MAX_TRIES = 2


def _reset_at(text: str, posted: dt.datetime) -> dt.datetime:
    """Absolute reset time from 'resets 9:30pm'; default posted+5h when no time is given."""
    m = RESETS.search(text or "")
    if not m:
        return posted + dt.timedelta(hours=5)
    h, mi, ap = int(m.group(1)), int(m.group(2) or 0), (m.group(3) or "").lower()
    if ap == "pm" and h < 12:
        h += 12
    if ap == "am" and h == 12:
        h = 0
    loc = posted.astimezone(AMS)
    t = loc.replace(hour=h % 24, minute=mi, second=0, microsecond=0)
    if t < loc:
        t += dt.timedelta(days=1)
    return t.astimezone(dt.timezone.utc)


def _tries(state: dict, key: str) -> int:
    cut = L.now() - dt.timedelta(hours=24)
    state[key] = [t for t in state.get(key, []) if L.parse_ts(t) and L.parse_ts(t) > cut]
    return len(state[key])


def _wake(agent_id: str, issue: dict, reason: str) -> str:
    body = {"source": "on_demand", "triggerDetail": "manual", "reason": reason, "payload": {"issueId": issue["id"]},
            "idempotencyKey": f"devauto-{reason}-{issue['identifier']}-{L.now():%Y%m%d%H}"}
    if L.DRY:
        L.log(f"DRY-RUN wake {issue['identifier']} -> {agent_id[:8]} ({reason})")
        return "dry"
    r = L.api("POST", f"/api/agents/{agent_id}/wakeup", body, timeout=90) or {}
    return r.get("status") or "ok"


def quota_resume(stalled: list[dict]) -> list[dict]:
    """Resume usage-limit stops. `stalled` = watchdog's failed-run list; returns the entries still unresolved."""
    state = L.load("quota-resume.json", {})
    done, cut = set(), L.now() - dt.timedelta(hours=48)
    cands = []
    for st in ("blocked", "todo"):
        for i in L.api("GET", f"/api/companies/{L.COMPANY}/issues?status={st}", timeout=120) or []:
            t = L.parse_ts(i.get("updatedAt"))
            if i.get("assigneeAgentId") and not i.get("assigneeUserId") and t and t > cut:
                cands.append(i)
    for i in cands:
        try:
            cs = L.api("GET", f"/api/issues/{i['id']}/comments", timeout=60) or []
        except Exception as e:
            L.log(f"quota: comments {i['identifier']}: {e}")
            continue
        cs.sort(key=lambda c: c.get("createdAt", ""))
        last = cs[-1] if cs else None
        if not last or not LIMIT.search(last.get("body") or ""):
            continue
        posted = L.parse_ts(last["createdAt"])
        reset = _reset_at(last.get("body"), posted)
        if L.now() < reset + dt.timedelta(minutes=5):
            L.log(f"quota: {i['identifier']} waits for reset {reset.astimezone(AMS):%H:%M}")
            done.add(i["id"])
            continue
        if _tries(state, i["identifier"]) >= MAX_TRIES:
            continue
        if i["status"] == "blocked":
            if L.DRY:
                L.log(f"DRY-RUN {i['identifier']} blocked -> todo (usage limit reset)")
            else:
                L.api("PATCH", f"/api/issues/{i['id']}", {"status": "todo", "comment":
                      "devauto: provider usage limit has reset; resuming automatically (0-token watchdog)."}, timeout=60)
        res = _wake(i["assigneeAgentId"], i, "quota_reset_resume")
        L.log(f"quota: resumed {i['identifier']} ({res})")
        if not L.DRY:
            state[i["identifier"]].append(L.iso())
        done.add(i["id"])
    left = []
    for s in stalled:
        if s["issueId"] in done:
            continue
        if not s.get("transient") or _tries(state, s["issue"]) >= MAX_TRIES:
            left.append(s)
            continue
        try:
            iss = L.api("GET", f"/api/issues/{s['issueId']}", timeout=60)
            res = _wake(iss["assigneeAgentId"], iss, "transient_retry")
            L.log(f"transient: re-woke {s['issue']} ({res})")
            if not L.DRY:
                state[s["issue"]].append(L.iso())
        except Exception as e:
            L.log(f"transient retry {s['issue']}: {e}")
            left.append(s)
    if not L.DRY:
        L.save("quota-resume.json", state)
    return left


def clear_agent_errors(agents: list[dict], errs: dict) -> dict:
    """Clear errored agents twice/24 h before anyone is woken. Returns errs still needing escalation."""
    state = L.load("agent-clear.json", {})
    left = {}
    by_id = {a["id"]: a for a in agents}
    for aid, since in errs.items():
        a = by_id.get(aid, {})
        reason = a.get("errorReason") or ""
        if NO_AUTO.search(reason) or _tries(state, aid) >= MAX_TRIES:
            left[aid] = since
            continue
        if L.DRY:
            L.log(f"DRY-RUN clear-error {a.get('name', aid[:8])}: {reason[:100]}")
            continue
        try:
            L.api("POST", f"/api/agents/{aid}/clear-error", {}, timeout=60)
            state[aid].append(L.iso())
            L.log(f"cleared error on {a.get('name', aid[:8])}: {reason[:100]}")
        except Exception as e:
            L.log(f"clear-error {a.get('name', aid[:8])}: {e}")
            left[aid] = since
    if not L.DRY:
        L.save("agent-clear.json", state)
    return left
