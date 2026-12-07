"""Repo inventory + safe hygiene (PR auto-merge, merged-branch and worktree pruning)."""
from __future__ import annotations
import datetime as dt, json, os, time
from pathlib import Path
import devauto_lib as L

GREEN = {"SUCCESS", "SKIPPED", "NEUTRAL"}
PR_FIELDS = "number,title,url,isDraft,mergeable,reviewDecision,headRefName,headRefOid,baseRefName,statusCheckRollup,updatedAt,author"


def checks_state(pr) -> str:
    roll = pr.get("statusCheckRollup") or []
    if not roll:
        return "none"
    states = [(c.get("conclusion") or c.get("state") or c.get("status") or "").upper() for c in roll]
    if any(s in ("FAILURE", "ERROR", "TIMED_OUT", "CANCELLED", "ACTION_REQUIRED", "STARTUP_FAILURE") for s in states):
        return "failing"
    if all(s in GREEN for s in states):
        return "green"
    return "pending"


def merge_method(slug: str) -> str:
    cache = L.load("merge-methods.json", {})
    if slug not in cache:
        r = L.gh_json("api", f"repos/{slug}")
        cache[slug] = ("--merge" if r.get("allow_merge_commit") else "--squash" if r.get("allow_squash_merge") else "--rebase")
        L.save("merge-methods.json", cache)
    return cache[slug]


def worktrees(cwd: str) -> list[dict]:
    out, cur = [], {}
    for line in L.git(cwd, "worktree", "list", "--porcelain").splitlines() + [""]:
        if not line:
            if cur:
                out.append(cur)
            cur = {}
            continue
        k, _, v = line.partition(" ")
        cur[k] = v or True
    return out


def live_run_cwds() -> set[str]:
    """Execution workspaces currently used by live Paperclip runs (never touch these)."""
    used = set()
    try:
        for r in L.api("GET", f"/api/companies/{L.COMPANY}/live-runs") or []:
            blob = json.dumps(r)
            for tok in blob.split('"'):
                if tok.startswith(str(Path.home())) and ("worktree" in tok or "mobile" in tok):
                    used.add(tok.rstrip("/"))
        for w in L.api("GET", f"/api/companies/{L.COMPANY}/execution-workspaces?status=active") or []:
            for k in ("cwd", "path", "worktreePath"):
                if isinstance(w, dict) and w.get(k):
                    used.add(str(w[k]).rstrip("/"))
    except Exception as e:  # unknown => be conservative
        L.log(f"live-run lookup failed ({e}); worktree pruning disabled this pass")
        return {"*"}
    return used


def idle_hours(path: str) -> float:
    newest = 0.0
    for name in (".git", "pubspec.yaml", "lib"):
        p = Path(path) / name
        if p.exists():
            newest = max(newest, p.stat().st_mtime)
    try:
        gitdir = L.git(path, "rev-parse", "--git-dir")
        idx = Path(path, gitdir, "index") if not os.path.isabs(gitdir) else Path(gitdir, "index")
        if idx.exists():
            newest = max(newest, idx.stat().st_mtime)
    except Exception:
        pass
    return (time.time() - newest) / 3600 if newest else 999


def inventory_repo(proj: dict, prune: bool, merge_prs: bool, used: set[str]) -> dict:
    cwd, slug, base = proj["cwd"], proj["slug"], "dev"
    rep = {"project": proj["key"], "slug": slug, "merged": [], "conflicts": [], "needsReview": [],
           "failingPRs": [], "deletedLocal": [], "deletedRemote": [], "removedWorktrees": [],
           "localOnly": [], "skipped": [], "errors": []}
    try:
        L.git(cwd, "fetch", "--prune", "--quiet", "origin")
    except Exception as e:
        rep["errors"].append(f"fetch: {e}")
        return rep
    if not L.git_ok(cwd, "rev-parse", "--verify", "--quiet", f"origin/{base}"):
        rep["errors"].append("origin/dev missing")
        return rep
    # ---- PRs
    prs = []
    try:
        prs = L.gh_json("pr", "list", "-R", slug, "--state", "open", "--limit", "100", "--json", PR_FIELDS)
    except Exception as e:
        rep["errors"].append(f"pr list: {e}")
    open_heads = {p["headRefName"] for p in prs}
    for pr in prs:
        ref = {"pr": pr["number"], "title": pr["title"][:90], "url": pr["url"]}
        if pr["baseRefName"] != base:
            if pr["baseRefName"] == "main" and pr["headRefName"] != "dev":
                rep["needsReview"].append({**ref, "why": "targets main instead of dev"})
            continue
        if pr["isDraft"]:
            continue
        cs = checks_state(pr)
        if pr["mergeable"] == "CONFLICTING":
            rep["conflicts"].append(ref)
        elif cs == "failing":
            age = (L.now() - L.parse_ts(pr["updatedAt"])).total_seconds() / 3600
            if age >= 2:
                rep["failingPRs"].append({**ref, "head": pr["headRefName"], "idleH": round(age, 1)})
        elif pr["reviewDecision"] == "APPROVED" and pr["mergeable"] == "MERGEABLE" and cs == "green":
            if merge_prs and L.mutate(f"merge {slug}#{pr['number']} into dev",
                                      ["gh", "pr", "merge", str(pr["number"]), "-R", slug, merge_method(slug),
                                       "--match-head-commit", pr["headRefOid"]]):
                rep["merged"].append(ref)
        elif cs in ("green", "none") and pr["mergeable"] == "MERGEABLE":
            rep["needsReview"].append(ref)
    # ---- merged-PR proof table (head branch -> exact merged tip)
    merged_tips = {}
    try:
        for p in L.gh_json("pr", "list", "-R", slug, "--state", "merged", "--base", base, "--limit", "100",
                           "--json", "number,headRefName,headRefOid,url"):
            merged_tips.setdefault(p["headRefName"], {})[p["headRefOid"]] = p["url"]
    except Exception as e:
        rep["errors"].append(f"merged pr list: {e}")

    def proof(branch: str, tip: str) -> str | None:
        if L.git_ok(cwd, "merge-base", "--is-ancestor", tip, f"origin/{base}"):
            return f"ancestor of origin/{base}"
        url = merged_tips.get(branch, {}).get(tip)
        return f"merged PR {url} (unchanged tip)" if url else None

    wts = worktrees(cwd)
    checked_out = {w.get("branch", "").removeprefix("refs/heads/") for w in wts}
    primary = os.path.realpath(wts[0]["worktree"]) if wts else os.path.realpath(cwd)
    # ---- worktrees (clean + merged + idle + not used by live runs)
    for w in wts[1:]:
        path = w["worktree"]
        br = (w.get("branch") or "").removeprefix("refs/heads/")
        if w.get("locked") or w.get("prunable"):
            continue
        if not L.responsive(path) or not Path(path).exists():
            rep["skipped"].append(f"worktree {path}: volume unresponsive or missing")
            continue
        if "*" in used or any(path.rstrip("/") == u or u.startswith(path.rstrip("/") + "/") for u in used):
            rep["skipped"].append(f"worktree {path}: in use by a live run")
            continue
        try:
            dirty = L.git(path, "status", "--porcelain", "--untracked-files=normal")
        except Exception as e:
            rep["skipped"].append(f"worktree {path}: {e}")
            continue
        if dirty:
            continue
        tip = w.get("HEAD")
        pf = proof(br, tip) if tip else None
        min_idle = 24 if (pf and "ancestor" in pf) else 6  # no-unique-commit worktrees may be freshly created
        if not pf or idle_hours(path) < min_idle or (br and PROTECTED_BRANCH(br)):
            continue
        # recheck immediately before removal
        if prune and L.git(path, "rev-parse", "HEAD") == tip and not L.git(path, "status", "--porcelain"):
            if L.mutate(f"remove clean merged worktree {path} ({pf})", ["git", "worktree", "remove", path], cwd=cwd):
                rep["removedWorktrees"].append(path)
                checked_out.discard(br)
    if prune and not L.DRY and all(L.responsive(w["worktree"]) for w in wts):
        L.sh(["git", "worktree", "prune"], cwd=cwd)
    # ---- local branches
    for line in L.git(cwd, "for-each-ref", "--format=%(refname:short) %(objectname) %(committerdate:unix) %(upstream:short)",
                      "refs/heads").splitlines():
        br, tip, ts, up = (line.split(" ") + [""])[:4]
        if PROTECTED_BRANCH(br) or br in checked_out:
            continue
        pf = proof(br, tip)
        if pf and "ancestor" in pf and ref_idle_hours(cwd, br) < 24:
            continue  # may be a freshly created branch with no commits yet
        if pf:
            flag = "-d" if "ancestor" in pf else "-D"  # -D only with exact merged-PR tip proof
            if prune and L.git(cwd, "rev-parse", f"refs/heads/{br}") == tip and \
                    L.mutate(f"delete merged local branch {br} ({pf})", ["git", "branch", flag, br], cwd=cwd):
                rep["deletedLocal"].append(br)
            continue
        on_remote = L.git_ok(cwd, "rev-parse", "--verify", "--quiet", f"origin/{br}")
        unpushed = L.git(cwd, "rev-list", "--count", tip, "--not", "--remotes=origin")
        age_h = (time.time() - int(ts or 0)) / 3600
        if int(unpushed or 0) > 0 and br not in open_heads and age_h > 24:
            rep["localOnly"].append({"branch": br, "unpushedCommits": int(unpushed), "ageDays": round(age_h / 24, 1),
                                     "onRemote": on_remote})
    # ---- remote branches with merged-PR proof
    for br, tips in merged_tips.items():
        if PROTECTED_BRANCH(br) or br in open_heads:
            continue
        r = L.sh(["git", "rev-parse", "--verify", "--quiet", f"refs/remotes/origin/{br}"], cwd=cwd)
        if r.returncode != 0:
            continue
        tip = r.stdout.strip()
        if tip in tips or L.git_ok(cwd, "merge-base", "--is-ancestor", tip, f"origin/{base}"):
            if prune and L.mutate(f"delete merged remote branch {slug}:{br}", ["git", "push", "origin", "--delete", br], cwd=cwd):
                rep["deletedRemote"].append(br)
    rep["localOnly"] = rep["localOnly"][:10]
    return rep


def PROTECTED_BRANCH(b: str) -> bool:
    return bool(L.PROTECTED.match(b or ""))


def sync_primary(proj: dict) -> dict:
    """Fast-forward a clean primary checkout / local dev ref to origin/dev. Never touches dirty trees."""
    cwd = proj["cwd"]
    res = {"project": proj["key"]}
    try:
        L.git(cwd, "fetch", "--quiet", "origin")
        cur = L.git(cwd, "branch", "--show-current")
        dirty = bool(L.git(cwd, "status", "--porcelain", "--untracked-files=no"))
        res.update(branch=cur, dirty=dirty)
        if cur == "dev":
            if dirty:
                res["action"] = "reported: primary checkout on dev has uncommitted changes"
            elif L.mutate(f"{proj['key']}: ff primary dev", ["git", "merge", "--ff-only", "--quiet", "origin/dev"], cwd=cwd):
                res["action"] = "fast-forwarded"
            else:
                res["action"] = "reported: dev diverged from origin/dev"
        else:
            in_wt = any(w.get("branch") == "refs/heads/dev" for w in worktrees(cwd))
            if in_wt:
                res["action"] = "reported: dev checked out in another worktree; left as is"
            elif not L.git_ok(cwd, "rev-parse", "--verify", "--quiet", "refs/heads/dev"):
                res["action"] = "no local dev ref"
            elif L.mutate(f"{proj['key']}: ff local dev ref", ["git", "fetch", "--quiet", "origin", "dev:dev"], cwd=cwd):
                res["action"] = "dev ref fast-forwarded"
            else:
                res["action"] = "reported: local dev not fast-forwardable"
            if cur != "dev":
                res["note"] = f"primary checkout is on '{cur}'" + (" with uncommitted changes" if dirty else "")
        res["devSha"] = L.git(cwd, "rev-parse", "origin/dev")
    except Exception as e:
        res["error"] = str(e)[:300]
    return res


def ref_idle_hours(cwd: str, br: str) -> float:
    """Hours since the branch ref last moved (reflog), falling back to commit date."""
    r = L.sh(["git", "reflog", "show", "-1", "--format=%gd", "--date=unix", f"refs/heads/{br}"], cwd=cwd)
    m = __import__("re").search(r"@\{(\d+)\}", r.stdout)
    ts = int(m.group(1)) if m else int(L.sh(["git", "log", "-1", "--format=%ct", br], cwd=cwd).stdout.strip() or 0)
    return (time.time() - ts) / 3600
