"""Shared helpers for the configured Paperclip company zero-token automation.

Everything here is deterministic (0 LLM tokens). Agents are only woken through
Paperclip routine webhooks via fire(), with compact JSON findings and dedup.
"""
from __future__ import annotations
import datetime as dt, hashlib, json, os, re, subprocess, sys, time, urllib.request, urllib.error
from pathlib import Path

HOME = Path.home()
ROOT = Path(os.environ.get("DEVAUTO_ROOT", str(HOME / "dev-automation")))
STATE = ROOT / "state"
SECRETS = ROOT / "secrets" / "webhooks.json"
LOGS = ROOT / "logs"
BASE = os.environ.get("PAPERCLIP_API_BASE", "http://127.0.0.1:3100")
COMPANY = os.environ.get("PAPERCLIP_COMPANY_ID", "")
PREFIX = os.environ.get("PAPERCLIP_COMPANY_PREFIX", "")
TZ_NOTE = os.environ.get("TZ", "UTC")
PROTECTED = re.compile(r"^(dev|main|master|develop|release.*|gh-pages|HEAD)$")
DRY = False

for d in (STATE, LOGS):
    d.mkdir(parents=True, exist_ok=True)


def now() -> dt.datetime:
    return dt.datetime.now(dt.timezone.utc)


def iso(t: dt.datetime | None = None) -> str:
    return (t or now()).strftime("%Y-%m-%dT%H:%M:%SZ")


def parse_ts(s: str | None) -> dt.datetime | None:
    if not s:
        return None
    try:
        return dt.datetime.fromisoformat(s.replace("Z", "+00:00"))
    except ValueError:
        return None


def log(*a):
    print(f"[{dt.datetime.now().strftime('%H:%M:%S')}]", *a, flush=True)


# ---------------------------------------------------------------- state files
def load(name: str, default):
    p = STATE / name
    try:
        return json.loads(p.read_text())
    except Exception:
        return default


def save(name: str, data) -> None:
    p = STATE / name
    tmp = p.with_suffix(p.suffix + ".tmp")
    tmp.write_text(json.dumps(data, indent=2, default=str) + "\n")
    tmp.replace(p)


# ---------------------------------------------------------------- paperclip api
def _board_token() -> str:
    d = json.loads((HOME / ".paperclip/auth.json").read_text())
    return d["credentials"][BASE]["token"]


def api(method: str, path: str, body=None, timeout=30):
    data = None if body is None else json.dumps(body).encode()
    req = urllib.request.Request(BASE + path, data=data, method=method)
    req.add_header("Authorization", "Bearer " + _board_token())
    if data is not None:
        req.add_header("Content-Type", "application/json")
    with urllib.request.urlopen(req, timeout=timeout) as r:
        raw = r.read()
        return json.loads(raw) if raw else None


INACTIVE_PROJECT = {"paused", "archived", "cancelled", "canceled", "completed", "done"}


def active_projects() -> list[dict]:
    """Discover active (non-archived, non-paused) projects with a git workspace at runtime."""
    out, seen = [], set()
    for p in api("GET", f"/api/companies/{COMPANY}/projects"):
        if p.get("archivedAt") or p.get("pausedAt") or (p.get("status") or "") in INACTIVE_PROJECT:
            continue
        ws = [w for w in (p.get("workspaces") or []) if w.get("cwd")]
        ws.sort(key=lambda w: not w.get("isPrimary"))
        if not ws:
            continue
        w = ws[0]
        m = re.search(r"github\.com[:/]([^/]+/[^/.]+)", w.get("repoUrl") or "")
        slug = m.group(1) if m else None
        if slug in seen:
            continue
        seen.add(slug)
        out.append({
            "id": p["id"], "key": p.get("urlKey"), "name": p["name"], "status": p.get("status"),
            "cwd": w["cwd"], "slug": slug, "base": w.get("repoRef") or w.get("defaultRef") or "dev",
            "url": f"{BASE}/{PREFIX}/projects/{p.get('urlKey')}",
        })
    return out


def agents_by_name() -> dict:
    return {a["name"]: a for a in api("GET", f"/api/companies/{COMPANY}/agents")}


# ---------------------------------------------------------------- webhooks (agent wakeups)
def fire(key: str, gate: str, findings: dict, cooldown_h: float = 6, dedup: bool = True) -> str:
    """Fire routine webhook `key` with compact findings. Dedups identical findings."""
    hooks = json.loads(SECRETS.read_text()) if SECRETS.exists() else {}
    hook = hooks.get(key)
    body_core = json.dumps(findings, sort_keys=True, default=str)
    fp = hashlib.sha256((key + body_core).encode()).hexdigest()[:16]
    fired = load("fired.json", {})
    last = fired.get(fp)
    if dedup and last and (now() - parse_ts(last)).total_seconds() < cooldown_h * 3600:
        log(f"skip fire {key}: identical findings already sent at {last}")
        return "dedup"
    text = json.dumps(findings, separators=(",", ":"), default=str)
    if len(text) > 7000:
        detail = STATE / f"findings-{gate}-{fp}.json"
        detail.write_text(json.dumps(findings, indent=2, default=str))
        text = text[:6500] + f'..." [truncated; full findings: {detail}]'
    payload = {"findings": text, "gate": gate, "firedAt": iso()}
    if DRY or not hook:
        log(f"DRY-RUN fire {key} ({'no webhook configured' if not hook else 'dry'}): {text[:600]}")
        return "dry"
    req = urllib.request.Request(BASE + f"/api/routine-triggers/public/{hook['publicId']}/fire",
                                 data=json.dumps(payload).encode(), method="POST")
    req.add_header("Content-Type", "application/json")
    req.add_header("Authorization", "Bearer " + hook["secret"])
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            res = r.read().decode()[:300]
    except urllib.error.HTTPError as e:
        res = f"HTTP {e.code}: {e.read().decode()[:300]}"
        log(f"fire {key} failed: {res}")
        return res
    fired[fp] = iso()
    # keep the dedup table small
    cutoff = now() - dt.timedelta(days=3)
    fired = {k: v for k, v in fired.items() if parse_ts(v) and parse_ts(v) > cutoff}
    save("fired.json", fired)
    log(f"fired {key}: {res}")
    return "fired"


# ---------------------------------------------------------------- shell helpers
def sh(args, cwd=None, check=False, timeout=600, env=None) -> subprocess.CompletedProcess:
    try:
        return subprocess.run(args, cwd=cwd, capture_output=True, text=True, timeout=timeout, check=check,
                              env=env)
    except subprocess.TimeoutExpired as e:
        log(f"TIMEOUT after {timeout}s: {' '.join(map(str, args))[:160]}")
        return subprocess.CompletedProcess(args, 124, stdout="", stderr=f"timeout after {timeout}s")


def git(cwd, *args, timeout=180) -> str:
    r = sh(["git", *args], cwd=cwd, timeout=timeout)
    if r.returncode != 0:
        raise RuntimeError(f"git {' '.join(args)}: {r.stderr.strip()[:300]}")
    return r.stdout.strip()


def git_ok(cwd, *args) -> bool:
    return sh(["git", *args], cwd=cwd).returncode == 0


def gh_json(*args, timeout=120):
    r = sh(["gh", *args], timeout=timeout)
    if r.returncode != 0:
        raise RuntimeError(f"gh {' '.join(args[:4])}: {r.stderr.strip()[:300]}")
    return json.loads(r.stdout or "null")


def mutate(desc: str, args, cwd=None) -> bool:
    """Run a mutating command unless dry-run. Returns success."""
    if DRY:
        log(f"DRY-RUN would: {desc}")
        return True
    r = sh(args, cwd=cwd)
    if r.returncode != 0:
        log(f"FAILED {desc}: {r.stderr.strip()[:300]}")
        return False
    log(f"done: {desc}")
    return True


# ---------------------------------------------------------------- volume guard
_VOL_CACHE: dict[str, bool] = {}


def responsive(path: str, timeout: float = 8.0) -> bool:
    """True when the volume holding `path` answers a directory listing in time.

    External volumes (e.g. /Volumes/<drive>) can block indefinitely when macOS
    privacy consent is pending or the disk sleeps; never let that hang a job.
    """
    import threading
    parts = Path(path).parts
    vol = str(Path(*parts[:3])) if len(parts) > 2 and parts[1] == "Volumes" else "/"
    if vol in _VOL_CACHE:
        return _VOL_CACHE[vol]
    ok = {"v": False}

    def probe():
        try:
            os.listdir(vol)
            ok["v"] = True
        except Exception:
            ok["v"] = False
    t = threading.Thread(target=probe, daemon=True)
    t.start()
    t.join(timeout)
    _VOL_CACHE[vol] = ok["v"] and not t.is_alive()
    if _VOL_CACHE[vol] and vol != "/":
        r = sh(["git", "-C", vol, "rev-parse", "--is-inside-work-tree"], timeout=timeout)
        _VOL_CACHE[vol] = r.returncode != 124
    if not _VOL_CACHE[vol]:
        log(f"volume {vol} unresponsive; skipping paths on it this pass")
    return _VOL_CACHE[vol]


# ---------------------------------------------------------------- Rakazo chat alerts (owner must act)
RAKAZO_DIGEST = ROOT / "secrets" / "rakazo-digest.json"  # digest webhook, written by bin/set_rakazo_digest.sh
RAKAZO_ALERT = ROOT / "secrets" / "rakazo-alert.json"   # {"url": ..., "key": ...} written by bin/set_rakazo_alert.sh


def _post_rakazo(url: str, key: str, body: bytes) -> str:
    """Standard Webhooks signing (key never sent); fall back to bearer if the server rejects it."""
    import base64, hmac, uuid
    mid, ts = "msg_" + uuid.uuid4().hex, str(int(time.time()))
    raw = key[6:] if key.startswith("whsec_") else key
    try:
        secret = base64.b64decode(raw, validate=True) if key.startswith("whsec_") else raw.encode()
    except Exception:
        secret = raw.encode()
    sig = base64.b64encode(hmac.new(secret, f"{mid}.{ts}.".encode() + body, hashlib.sha256).digest()).decode()
    attempts = [{"webhook-id": mid, "webhook-timestamp": ts, "webhook-signature": "v1," + sig},
                {"Authorization": "Bearer " + key}]
    last = ""
    for h in attempts:
        req = urllib.request.Request(url, data=body, method="POST")
        req.add_header("Content-Type", "application/json")
        for k, v in h.items():
            req.add_header(k, v)
        try:
            with urllib.request.urlopen(req, timeout=30) as r:
                return f"ok {r.status}"
        except urllib.error.HTTPError as e:
            last = f"HTTP {e.code}"
            if e.code not in (401, 403):
                return last
        except Exception as e:
            return f"error {e}"
    return last


def notify_owner(kind: str, items: list[dict], realert_h: float = 72) -> str:
    """Post an instant 'Action needed' alert in the owner's Rakazo chat. Each item (by its 'id')
    is sent once, and again only if it is still open after realert_h hours."""
    sent = load("owner-alerted.json", {})
    fresh = [i for i in items if not (sent.get(i["id"]) and (now() - parse_ts(sent[i["id"]])).total_seconds() < realert_h * 3600)]
    if not fresh:
        return "dedup"
    body = json.dumps({"kind": kind, "items": fresh, "firedAt": iso()}, default=str)
    if DRY or not RAKAZO_ALERT.exists():
        log(f"DRY-RUN notify_owner ({'no rakazo-alert.json' if not RAKAZO_ALERT.exists() else 'dry'}): {body[:600]}")
        return "dry"
    cfg = json.loads(RAKAZO_ALERT.read_text())
    res = _post_rakazo(cfg["url"], cfg["key"], body.encode())
    log(f"notify_owner {kind}: {res}")
    if res.startswith("ok"):
        for i in fresh:
            sent[i["id"]] = iso()
        save("owner-alerted.json", sent)
    return res
