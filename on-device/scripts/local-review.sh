#!/bin/bash
# On-demand pre-PR review for the on-device (daily driver) stack.
# Replaces the always-on devauto pr-review + advisory jobs with a single local check.
# Usage: bash on-device/scripts/local-review.sh [--base <ref>]
set -euo pipefail

BASE=""
SCOPE_LINES="${DEVAUTO_SCOPE_LINES:-400}"
SCOPE_NEW_FILES="${DEVAUTO_SCOPE_NEW_FILES:-10}"

usage() {
  cat <<'EOF'
Usage: local-review.sh [--base <ref>]

Runs on-demand pre-PR checks in the current git repository:
  1. YAGNI scope check (net lines, new files, manifest/dependency changes)
  2. Repowise risk, security check, and impacted tests (if repowise is installed)
  3. Gitleaks secret scan on uncommitted + branch commits (if gitleaks is installed)

Environment overrides:
  DEVAUTO_SCOPE_LINES      Max net lines before flagging (default: 400)
  DEVAUTO_SCOPE_NEW_FILES  Max new files before flagging (default: 10)
EOF
}

while [ $# -gt 0 ]; do
  case "$1" in
    -h|--help) usage; exit 0 ;;
    --base) BASE="${2:-}"; shift 2 ;;
    *) echo "Unknown argument: $1" >&2; usage >&2; exit 2 ;;
  esac
done

if ! git rev-parse --is-inside-work-tree >/dev/null 2>&1; then
  echo "Error: run inside a git repository." >&2
  exit 1
fi

if [ -z "$BASE" ]; then
  for cand in origin/dev origin/main dev main; do
    if git rev-parse --verify --quiet "$cand" >/dev/null; then
      BASE="$cand"
      break
    fi
  done
fi

if [ -z "$BASE" ]; then
  echo "Error: could not detect base branch (pass --base <ref>)." >&2
  exit 1
fi

BRANCH="$(git rev-parse --abbrev-ref HEAD)"
echo "=== Local pre-PR review: $BRANCH vs $BASE ==="

echo
echo "## 1. Scope (YAGNI)"
ADDED=0
DELETED=0
while IFS=$'\t' read -r a d path; do
  [ -z "${path:-}" ] && continue
  case "$path" in
    *.lock|*-lock.json|*.lockb|*.min.js|*.min.css|dist/*|build/*|architecture/export/*) continue ;;
  esac
  [[ "$a" =~ ^[0-9]+$ ]] && ADDED=$((ADDED + a))
  [[ "$d" =~ ^[0-9]+$ ]] && DELETED=$((DELETED + d))
done < <(git diff --numstat "$BASE"...HEAD)

NET=$((ADDED - DELETED))
NEW_FILES="$({ git diff --name-only --diff-filter=A "$BASE"...HEAD | grep -Ev '(^dist/|^build/|^architecture/export/|\.lock$|-lock\.json$)' || true; } | wc -l | tr -d ' ')"
MANIFESTS="$(git diff --name-only "$BASE"...HEAD | grep -E '(^|/)(package\.json|pyproject\.toml|requirements.*\.txt|Cargo\.toml|go\.mod|pubspec\.yaml|Gemfile)$' || true)"

echo "- Lines: +$ADDED / -$DELETED (net $NET; threshold $SCOPE_LINES)"
echo "- New files: $NEW_FILES (threshold $SCOPE_NEW_FILES)"
[ -n "$MANIFESTS" ] && echo "- Manifest changes: $(echo "$MANIFESTS" | tr '\n' ' ')"

FLAGS=0
if [ "$NET" -gt "$SCOPE_LINES" ]; then
  echo "  [FLAG] Net lines ($NET) exceed $SCOPE_LINES — consider splitting this PR."
  FLAGS=$((FLAGS + 1))
fi
if [ "$NEW_FILES" -gt "$SCOPE_NEW_FILES" ]; then
  echo "  [FLAG] New files ($NEW_FILES) exceed $SCOPE_NEW_FILES — verify every file is needed."
  FLAGS=$((FLAGS + 1))
fi
if [ -n "$MANIFESTS" ]; then
  echo "  [FLAG] Dependency manifest changed — justify any new dependency."
  FLAGS=$((FLAGS + 1))
fi
[ "$FLAGS" -eq 0 ] && echo "- Scope looks lean."

echo
echo "## 2. Repowise"
if command -v repowise >/dev/null 2>&1; then
  echo "--- repowise risk ---"
  repowise risk "$BASE"...HEAD --format markdown || true
  echo "--- repowise security check ---"
  repowise security check || true
  echo "--- repowise impacted-tests ---"
  repowise impacted-tests || true
else
  echo "- repowise not installed (skipping)."
fi

echo
echo "## 3. Secrets (gitleaks)"
if command -v gitleaks >/dev/null 2>&1; then
  gitleaks git --log-opts="$BASE..HEAD" --no-banner || true
else
  echo "- gitleaks not installed (skipping)."
fi

echo
echo "=== Done ==="
