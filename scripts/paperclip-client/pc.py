#!/usr/bin/env python3
"""Tiny Paperclip board-API client used by Rakazo bots (no MCP needed).

Auth: a board session cookie in ~/.pc/cookie (see `cookie`), or PAPERCLIP_BOARD_TOKEN (Bearer).
Config (env or config/stack.env): PAPERCLIP_API_BASE, PAPERCLIP_COMPANY_ID.

  pc.py cookie [--profile DIR]            extract session cookie from a Chromium profile (Linux 'peanuts' key)
  pc.py status                            per-project summary of open issues
  pc.py agents                            list agents (id, role, adapter, model)
  pc.py projects                          list projects + workspace cwd
  pc.py create TITLE DESC_FILE AGENT_ID PROJECT_ID [priority]   create + assign an issue
  pc.py show KEY [KEY...]                 status + latest comment of issues (e.g. ABC-123)
  pc.py state KEY                         prints done|blocked|cancelled|working (for quiet watches)
  pc.py attachments KEY OUTDIR            download image attachments of an issue
"""
import collections, glob, hashlib, json, os, shutil, sqlite3, sys, urllib.request

BASE = os.environ.get("PAPERCLIP_API_BASE", "http://127.0.0.1:3100").rstrip("/")
COMPANY = os.environ.get("PAPERCLIP_COMPANY_ID", "")
CK_FILE = os.path.expanduser("~/.pc/cookie")

def _hdr():
    h = {"Origin": BASE, "Content-Type": "application/json"}
    tok = os.environ.get("PAPERCLIP_BOARD_TOKEN")
    if tok: h["Authorization"] = "Bearer " + tok
    elif os.path.exists(CK_FILE): h["Cookie"] = open(CK_FILE).read().strip()
    return h

def req(method, path, body=None, raw=False):
    data = json.dumps(body).encode() if body is not None else None
    r = urllib.request.Request(BASE + path, data=data, method=method, headers=_hdr())
    out = urllib.request.urlopen(r, timeout=60).read()
    return out if raw else json.loads(out or b"null")

def items(x): return x if isinstance(x, list) else (x or {}).get("items", [])

def cookie(args):
    prof = args[1] if len(args) > 1 and args[0] == "--profile" else None
    cands = [prof] if prof else glob.glob(os.path.expanduser("~/.browser-profiles/*/Default")) + [os.path.expanduser("~/.config/chromium/Default")]
    host = BASE.split("//")[1].split(":")[0]
    from cryptography.hazmat.primitives.ciphers import Cipher, algorithms, modes
    key = hashlib.pbkdf2_hmac("sha1", b"peanuts", b"saltysalt", 1, 16)
    for d in cands:
        f = os.path.join(d, "Cookies")
        if not os.path.exists(f): continue
        shutil.copy(f, "/tmp/pc-ck.db")
        rows = sqlite3.connect("/tmp/pc-ck.db").execute(
            "select name,value,encrypted_value from cookies where host_key like ?", ("%" + host + "%",)).fetchall()
        out = []
        for n, v, ev in rows:
            if v: out.append((n, v)); continue
            if ev[:3] != b"v10": continue
            dec = Cipher(algorithms.AES(key), modes.CBC(b" " * 16)).decryptor()
            p = dec.update(ev[3:]) + dec.finalize(); p = p[:-p[-1]]
            if len(p) > 32 and not all(32 <= b < 127 for b in p[:32]): p = p[32:]
            out.append((n, p.decode("utf-8", "replace")))
        if out:
            os.makedirs(os.path.dirname(CK_FILE), exist_ok=True)
            open(CK_FILE, "w").write("; ".join(f"{n}={v}" for n, v in out)); os.chmod(CK_FILE, 0o600)
            print("saved cookies:", [n for n, _ in out]); return
    sys.exit("no session cookie found: sign in to Paperclip in the bot's browser first")

def status(_):
    projs = {p["id"]: p for p in req("GET", f"/api/companies/{COMPANY}/projects")}
    by = collections.defaultdict(list)
    for i in items(req("GET", f"/api/companies/{COMPANY}/issues")): by[i.get("projectId")].append(i)
    for pid, p in projs.items():
        if p.get("status") in ("archived", "paused", "cancelled", "completed"): continue
        lst = sorted(by.get(pid, []), key=lambda i: i.get("updatedAt", ""), reverse=True)
        print(f"\n## {p['name']} [{p.get('status')}] {dict(collections.Counter(i['status'] for i in lst))}")
        for st in ("in_progress", "blocked", "in_review", "todo"):
            for i in [x for x in lst if x["status"] == st][:5]: print(f"  {st}: {i.get('identifier')} {i['title'][:90]}")
        for i in [x for x in lst if x["status"] == "done"][:3]: print(f"  done({i.get('updatedAt','')[:10]}): {i.get('identifier')} {i['title'][:90]}")

def agents(_):
    for a in items(req("GET", f"/api/companies/{COMPANY}/agents")):
        print(a["id"], a.get("name"), a.get("role"), a.get("adapterType"), (a.get("adapterConfig") or {}).get("model"), a.get("status"))

def projects(_):
    for p in req("GET", f"/api/companies/{COMPANY}/projects"):
        print(p["id"], p["name"], p.get("status"), [w.get("cwd") for w in (p.get("workspaces") or [])])

def create(a):
    title, descf, ag, proj = a[:4]; pr = a[4] if len(a) > 4 else "high"
    x = req("POST", f"/api/companies/{COMPANY}/issues", {"title": title, "description": open(descf).read(),
            "status": "todo", "priority": pr, "assigneeAgentId": ag, "projectId": proj})
    print("CREATED", x.get("identifier"), x["id"])
    try: req("POST", f"/api/agents/{ag}/wakeup", {"source": "on_demand", "triggerDetail": "manual", "reason": title[:80]}); print("woken")
    except Exception as e: print("wake failed (agent will pick it up on its next heartbeat):", e)

def show(keys):
    for k in keys:
        i = req("GET", f"/api/issues/{k}")
        print(f"## {k} {i['status']} {i['title'][:80]}")
        cs = sorted(items(req("GET", f"/api/issues/{i['id']}/comments")), key=lambda c: c.get("createdAt") or "")
        if cs: print("  ", cs[-1].get("createdAt", "")[:16], (cs[-1].get("body") or "").replace("\n", " ")[:600])

def state(a):
    s = req("GET", f"/api/issues/{a[0]}").get("status")
    print(s if s in ("done", "blocked", "cancelled") else "working")

def attachments(a):
    i = req("GET", f"/api/issues/{a[0]}"); os.makedirs(a[1], exist_ok=True)
    for x in items(req("GET", f"/api/issues/{i['id']}/attachments")):
        if "image" in (x.get("contentType") or ""):
            fn = os.path.join(a[1], x.get("originalFilename") or x["id"] + ".png")
            open(fn, "wb").write(req("GET", x["contentPath"], raw=True)); print(fn)

CMDS = dict(cookie=cookie, status=status, agents=agents, projects=projects, create=create, show=show, state=state, attachments=attachments)
if __name__ == "__main__":
    if len(sys.argv) < 2 or sys.argv[1] not in CMDS: sys.exit(__doc__)
    CMDS[sys.argv[1]](sys.argv[2:])
