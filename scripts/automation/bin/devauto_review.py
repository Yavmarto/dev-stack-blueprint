"""Repowise PR review + extra security scans (0 tokens). Python 3.9 compatible.

review_prs(ps): for every open non-draft PR -> dev whose head changed since the last pass, run
  repowise risk / security check / impacted-tests, upsert one marked PR comment, and upsert one
  Paperclip review issue (CTO, or QA when small + low risk + security clean).
security_extra(ps): repowise security scan --history, gitleaks (git history) and trivy fs;
  returns only NEW high/critical findings (fingerprints kept in state/secscan-seen.json).
"""
from __future__ import annotations
import hashlib, json, os, tempfile
import devauto_lib as L

MARK = "<!-- devauto-repowise-review -->"
STATE_F = "pr-review.json"
SEEN_F = "secscan-seen.json"
REVIEW_PRIO = {"high": "high", "medium": "medium", "low": "low"}


def _rw(cwd, *args, timeout=300):
    r = L.sh(["repowise", *args], cwd=cwd, timeout=timeout)
    return r.returncode, r.stdout, r.stderr


def _jload(s):
    try:
        return json.loads(s)
    except Exception:
        return None


# --- scope / YAGNI check (2026-12-05) ---
SCOPE_LINES = int(os.environ.get("DEVAUTO_SCOPE_LINES", "400"))
SCOPE_FILES = int(os.environ.get("DEVAUTO_SCOPE_NEW_FILES", "10"))
GENERATED = (".lock", "-lock.json", ".g.dart", ".freezed.dart", ".pb.go", ".min.js", ".snap", ".svg", ".png", ".jpg",
             "Podfile.lock", "pubspec.lock", "package-lock.json", "pnpm-lock.yaml", "yarn.lock", "go.sum", "Cargo.lock",
             "poetry.lock", "uv.lock", "Gemfile.lock", ".pbxproj")
GEN_DIRS = ("/generated/", "/dist/", "/build/", "/export/", "/node_modules/", "/vendor/", "/.dart_tool/")
MANIFESTS = ("package.json", "pubspec.yaml", "pyproject.toml", "go.mod", "Cargo.toml", "Gemfile", "Package.swift",
             "Podfile", "build.gradle", "build.gradle.kts", "composer.json")


def scope(cwd, spec):
    added = deleted = 0
    for ln in L.git(cwd, "diff", "--numstat", spec).splitlines():
        parts = ln.split("\t")
        if len(parts) != 3 or parts[0] == "-" or parts[2].endswith(GENERATED) or any(x in "/" + parts[2] for x in GEN_DIRS):
            continue
        added += int(parts[0]); deleted += int(parts[1])
    new_files = [f for f in L.git(cwd, "diff", "--name-only", "--diff-filter=A", spec).splitlines()
                 if f and not f.endswith(GENERATED) and not any(x in "/" + f for x in GEN_DIRS)]
    deps = []
    for f in L.git(cwd, "diff", "--name-only", spec).splitlines():
        if f.rsplit("/", 1)[-1] in MANIFESTS or f.rsplit("/", 1)[-1].startswith("requirements"):
            for d in L.git(cwd, "diff", "-U0", spec, "--", f).splitlines():
                if d.startswith("+") and not d.startswith("+++") and d[1:].strip() and not d[1:].strip().startswith(("#", "//", "version", '"version"')):
                    deps.append("%s: %s" % (f, d[1:].strip()[:80]))
    flags = []
    if added - deleted > SCOPE_LINES:
        flags.append("net +%d lines (> %d)" % (added - deleted, SCOPE_LINES))
    if len(new_files) > SCOPE_FILES:
        flags.append("%d new files (> %d)" % (len(new_files), SCOPE_FILES))
    if deps:
        flags.append("dependency/manifest changes (%d line(s))" % len(deps))
    return {"added": added, "deleted": deleted, "newFiles": len(new_files), "deps": deps[:10], "scopeFlags": flags}


def analyze(p, num):
    cwd = p["cwd"]
    ref = "refs/devauto/pr/%d" % num
    L.git(cwd, "fetch", "--quiet", "origin", "+refs/pull/%d/head:%s" % (num, ref))
    spec = "origin/dev...%s" % ref
    _, risk_md, _ = _rw(cwd, "risk", spec, "--format", "markdown")
    _, rj, _ = _rw(cwd, "risk", spec, "--format", "json")
    risk = _jload(rj) or {}
    src, sj, _ = _rw(cwd, "security", "check", spec, "--format", "json")
    sec = _jload(sj) or {}
    _, tj, _ = _rw(cwd, "impacted-tests", spec, "--format", "json")
    tests = _jload(tj) or {}
    sc = scope(cwd, spec)
    L.sh(["git", "update-ref", "-d", ref], cwd=cwd)
    gate = sec.get("gate") or {}
    findings = sec.get("findings") or []
    tfiles = sorted({t.get("test_file") for t in (tests.get("impacted_tests") or []) + (tests.get("inferred_tests") or [])
                     if isinstance(t, dict) and t.get("test_file")})
    feats = risk.get("features") or {}
    return {**sc,
        "riskMd": (risk_md or "").strip()[:6000] or "_repowise risk produced no output_",
        "percentile": risk.get("risk_percentile"), "priority": risk.get("review_priority"),
        "classification": risk.get("classification"),
        "secPassed": bool(gate.get("passed", src == 0)) and sec != {}, "secFailing": gate.get("failing_count", 0),
        "secFindings": findings[:15], "tests": tfiles[:25], "testsAll": len(tfiles),
        "lines": (feats.get("lines_added", 0) or 0) + (feats.get("lines_deleted", 0) or 0) if isinstance(feats, dict) else None,
    }


def comment_body(pr, sha, a):
    sec = "passed (no high findings on changed lines)" if a["secPassed"] else "**FAILED: %s finding(s)**" % a["secFailing"]
    lines = [MARK, "### Repowise review (automated, head `%s`)" % sha[:8], "",
             "**Risk:** %s, review priority %s, percentile %s" % (a["classification"], a["priority"], a["percentile"]), "",
             a["riskMd"], "", "**Security check:** " + sec]
    for f in a["secFindings"]:
        lines.append("- `%s:%s` %s (%s)" % (f.get("file") or f.get("path"), f.get("line"), f.get("kind"), f.get("severity")))
    sf = a.get("scopeFlags") or []
    lines += ["", "**Scope (YAGNI):** +%d / -%d lines (excl. generated/lock), %d new file(s)%s" % (
        a.get("added", 0), a.get("deleted", 0), a.get("newFiles", 0), "" if sf else " — OK")]
    if sf:
        lines += ["> ⚠️ " + "; ".join(sf) + ". Is all of this required by the issue? Remove speculative code, "
                  "unused helpers/abstractions and unjustified dependencies, or split the PR."]
        lines += ["- `%s`" % d for d in a.get("deps", [])]
    lines += ["", "**Impacted tests (%d):** " % a["testsAll"] + (", ".join("`%s`" % t for t in a["tests"]) or "none mapped")]
    return "\n".join(lines)


def upsert_comment(slug, num, body):
    try:
        cs = L.gh_json("api", "--paginate", "repos/%s/issues/%d/comments" % (slug, num), "--jq", "[.[] | {id, body}]")
    except Exception:
        cs = []
    mine = [c for c in (cs or []) if (c.get("body") or "").startswith(MARK)]
    with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False) as fh:
        json.dump({"body": body}, fh)
        path = fh.name
    try:
        if mine:
            return L.mutate("update repowise comment on %s#%d" % (slug, num),
                            ["gh", "api", "-X", "PATCH", "repos/%s/issues/comments/%s" % (slug, mine[-1]["id"]), "--input", path])
        return L.mutate("post repowise comment on %s#%d" % (slug, num),
                        ["gh", "api", "-X", "POST", "repos/%s/issues/%d/comments" % (slug, num), "--input", path])
    finally:
        os.unlink(path)


def reviewer(a):
    small = (a["percentile"] is not None and a["percentile"] < 60 and a["priority"] in ("low", "medium")
             and (a["lines"] is None or a["lines"] < 300))
    return "QA" if (small and a["secPassed"] and not a.get("scopeFlags")) else "CTO"


def upsert_issue(p, pr, a, st_entry, agents):
    who = reviewer(a)
    sec = "passed" if a["secPassed"] else "FAILED (%s high)" % a["secFailing"]
    desc = ("Review %s (%s -> dev, head `%s`).\n\nRepowise: %s risk, priority %s, percentile %s; security check %s; "
            "%d impacted tests. Full report is the `Repowise review` comment on the PR.\n\n"
            "Steps: read that comment, run the impacted tests, review the diff (`repowise context` / `repowise risk` "
            "before opening files), check scope (YAGNI): request removal of anything the linked issue does not require "
            "(speculative abstractions, unused code, unjustified dependencies) and a split if it is too big; then approve or request changes on GitHub. Approved + green PRs are auto-merged into "
            "dev by the devauto sweep; do not merge to main.") % (
        pr["url"], pr["headRefName"], pr["headRefOid"][:8], a["classification"], a["priority"], a["percentile"], sec, a["testsAll"])
    if a.get("scopeFlags"):
        desc += "\n\nScope flags: " + "; ".join(a["scopeFlags"]) + "."
    title = "Review PR %s#%d: %s" % (p["key"], pr["number"], pr["title"][:80])
    prio = "high" if (not a["secPassed"] or a["priority"] == "high") else "medium"
    if L.DRY:
        L.log("DRY-RUN would %s Paperclip review issue for %s -> %s (%s)" % (
            "update" if st_entry.get("issueId") else "create", pr["url"], who, prio))
        return st_entry.get("issueId") or "dry"
    if st_entry.get("issueId"):
        iss = L.api("GET", "/api/issues/" + st_entry["issueId"])
        body = {"description": desc, "comment": "PR head updated to `%s`; repowise re-run (security %s). Please re-review."
                % (pr["headRefOid"][:8], sec)}
        if iss.get("status") in ("done", "cancelled", "in_review"):
            body["status"] = "todo"
        L.api("PATCH", "/api/issues/" + st_entry["issueId"], body)
        L.log("updated review issue %s for %s" % (iss.get("identifier"), pr["url"]))
        return st_entry["issueId"]
    iss = L.api("POST", "/api/companies/%s/issues" % L.COMPANY, {
        "title": title, "description": desc, "projectId": p["id"], "status": "todo", "priority": prio,
        "assigneeAgentId": agents[who]["id"]})
    L.log("created review issue %s -> %s for %s" % (iss.get("identifier"), who, pr["url"]))
    return iss["id"]


def close_stale(state, open_urls):
    for url, e in list(state.items()):
        if url in open_urls:
            continue
        if e.get("issueId") and not L.DRY:
            try:
                iss = L.api("GET", "/api/issues/" + e["issueId"])
                if iss.get("status") not in ("done", "cancelled"):
                    L.api("PATCH", "/api/issues/" + e["issueId"],
                          {"status": "done", "comment": "PR %s is merged or closed; review issue closed by devauto." % url})
            except Exception as ex:
                L.log("close review issue failed: %s" % ex)
        if not L.DRY:
            state.pop(url, None)


def review_prs(ps):
    """Returns the set of PR urls that have an up-to-date review issue (sweep drops them from CTO findings)."""
    state = L.load(STATE_F, {})
    agents = None
    handled, open_urls, scanned_repos = set(), set(), []
    for p in ps:
        if not p.get("slug") or not L.responsive(p["cwd"]):
            continue
        try:
            prs = L.gh_json("pr", "list", "-R", p["slug"], "--state", "open", "--base", "dev", "--limit", "50",
                            "--json", "number,title,url,headRefName,headRefOid,isDraft")
        except Exception as e:
            L.log("%s: pr list failed: %s" % (p["key"], e))
            open_urls.update(state.keys())  # don't close anything on API errors
            continue
        scanned_repos.append(p["key"])
        for pr in prs:
            open_urls.add(pr["url"])
            if pr["isDraft"]:
                continue
            e = state.get(pr["url"], {})
            if e.get("head") == pr["headRefOid"] and e.get("issueId"):
                handled.add(pr["url"])
                continue
            try:
                a = analyze(p, pr["number"])
                upsert_comment(p["slug"], pr["number"], comment_body(pr, pr["headRefOid"], a))
                agents = agents or L.agents_by_name()
                iid = upsert_issue(p, pr, a, e, agents)
                if not L.DRY:
                    state[pr["url"]] = {"head": pr["headRefOid"], "issueId": iid, "reviewer": reviewer(a), "at": L.iso()}
                handled.add(pr["url"])
            except Exception as ex:
                L.log("%s#%s review failed: %s" % (p["key"], pr["number"], ex))
    close_stale(state, open_urls)
    if not L.DRY:
        L.save(STATE_F, {u: e for u, e in state.items() if u in open_urls})
    L.log("pr-review: %d PR(s) with current review issues across %s" % (len(handled), ", ".join(scanned_repos)))
    return handled


# ------------------------------------------------------------------ security extras
def _fp(*parts):
    return hashlib.sha256("|".join(str(x) for x in parts).encode()).hexdigest()[:16]


def security_extra(ps):
    seen = L.load(SEEN_F, {})
    first = not seen.get("_seeded")
    new = []
    for p in ps:
        cwd = p["cwd"]
        if not L.responsive(cwd):
            continue
        found = []
        # repowise: history + working tree; it persists findings itself, so 'findings_inserted' is the delta
        rc, out, err = _rw(cwd, "security", "scan", "--history", "--format", "json", timeout=900)
        d = _jload(out) or {}
        sev = d.get("by_severity") or {}
        hi = sum(v for k, v in sev.items() if str(k).lower() in ("high", "critical"))
        if d.get("findings_inserted") and hi:
            found.append({"tool": "repowise", "id": _fp(p["key"], "rw", json.dumps(d.get("by_kind"), sort_keys=True)),
                          "summary": "%s new high/critical history findings: %s" % (hi, d.get("by_kind"))})
        # gitleaks: full git history of local refs (secrets are high by definition)
        rep = os.path.join(L.STATE, "gitleaks-%s.json" % p["key"])
        L.sh(["gitleaks", "git", ".", "--report-format", "json", "--report-path", rep, "--no-banner", "-l", "error"],
             cwd=cwd, timeout=900)
        try:
            for f in json.load(open(rep)):
                found.append({"tool": "gitleaks", "id": _fp(p["key"], f.get("Fingerprint") or (f.get("File"), f.get("RuleID"), f.get("Secret"))),
                              "summary": "%s %s:%s (%s)" % (f.get("RuleID"), f.get("File"), f.get("StartLine"), (f.get("Commit") or "")[:8])})
        except Exception:
            pass
        # trivy fs on a clean export of the checkout's tracked files (skips 5 GB of local agent/build caches)
        rep = os.path.join(L.STATE, "trivy-%s.json" % p["key"])
        tmp = tempfile.mkdtemp(prefix="devauto-trivy-%s-" % p["key"])
        L.sh(["bash", "-c", 'git archive HEAD | tar -x -C "%s"' % tmp], cwd=cwd, timeout=300)
        L.sh(["trivy", "fs", "--quiet", "--severity", "HIGH,CRITICAL", "--scanners", "vuln,secret,misconfig",
              "--format", "json", "--output", rep, tmp], timeout=900)
        L.sh(["rm", "-rf", tmp])
        try:
            for r in json.load(open(rep)).get("Results") or []:
                for kind in ("Vulnerabilities", "Secrets", "Misconfigurations"):
                    for v in r.get(kind) or []:
                        vid = v.get("VulnerabilityID") or v.get("RuleID") or v.get("ID")
                        found.append({"tool": "trivy", "id": _fp(p["key"], r.get("Target"), vid, v.get("PkgName")),
                                      "summary": "%s %s %s in %s" % (v.get("Severity"), vid, v.get("PkgName") or "", r.get("Target"))})
        except Exception:
            pass
        fresh = [f for f in found if f["id"] not in seen]
        L.log("%s: security extras -> %d high/critical (%d new)" % (p["key"], len(found), len(fresh)))
        for f in fresh:
            if not L.DRY:
                seen[f["id"]] = L.iso()
        if fresh and not first:
            new.append({"project": p["key"], "new": [{"tool": f["tool"], "finding": f["summary"]} for f in fresh[:10]],
                        "count": len(fresh)})
    if not L.DRY:
        seen["_seeded"] = seen.get("_seeded") or L.iso()
        L.save(SEEN_F, seen)
    if first:
        L.log("security extras: first run seeded the baseline (no wake); existing findings recorded in state/")
    return new
