#!/usr/bin/env bash
# git-cleanup.sh — update dev, then remove merged worktrees/branches in every project repo.
# Usage: git-cleanup.sh [--run] [--no-remote] [repo ...]
#   default: dry run (shows what would happen). --run applies. --no-remote keeps remote branches.
#   Repos: given as args, else discovered from Paperclip projects (needs PAPERCLIP_COMPANY_ID).
# Safe by design: only removes things fully contained in origin/$BASE; never dev/main/master or the
# remote default branch; never worktrees with uncommitted changes. "Merged" = ancestor of origin/$BASE,
# or squash/rebase-merged (all its changes already in base). Detached worktrees count too.
set -uo pipefail
BASE=${BASE:-dev}; RUN=; REMOTE=1; REPOS=()
for a in "$@"; do case $a in --run) RUN=1;; --no-remote) REMOTE=;; -h|--help) sed -n 2,8p "$0"; exit;; *) REPOS+=("$a");; esac; done
if [ ${#REPOS[@]} -eq 0 ]; then
  P=${PAPERCLIPAI:-$HOME/.local/bin/paperclipai}
  : "${PAPERCLIP_COMPANY_ID:?set PAPERCLIP_COMPANY_ID or pass repo paths}"
  while IFS= read -r d; do [ -n "$d" ] && REPOS+=("$d"); done < <("$P" project list -C "$PAPERCLIP_COMPANY_ID" --json |
    jq -r '.[] | (.primaryWorkspace.cwd // .workspaces[0].cwd // empty)' | sort -u)
fi
[ "$RUN" ] || echo "DRY RUN — add --run to apply"
do_() { if [ "$RUN" ]; then "$@"; fi; }
# merged <rev>: true if rev is in $B, or its changes landed there via squash/rebase/cherry-pick
merged() {
  git merge-base --is-ancestor "$1" "$B" && return 0
  local mb t; mb=$(git merge-base "$B" "$1" 2>/dev/null) || return 1
  [ -z "$(git cherry "$B" "$1" "$mb" 2>/dev/null | grep '^+')" ] && return 0
  t=$(git commit-tree "$1^{tree}" -p "$mb" -m squash-check 2>/dev/null) || return 1
  [ "$(git cherry "$B" "$t" "$mb" 2>/dev/null | cut -c1)" = "-" ]
}
for d in "${REPOS[@]}"; do
  [ -d "$d/.git" ] || [ -f "$d/.git" ] || { echo "$d | skipped: not a git repo"; continue; }
  cd "$d" || continue; n=$(basename "$d")
  git fetch -q origin --prune || { echo "$n | fetch failed"; continue; }
  git rev-parse -q --verify "origin/$BASE" >/dev/null || { echo "$n | no origin/$BASE"; continue; }
  B="origin/$BASE"; defb=$(git symbolic-ref -q --short refs/remotes/origin/HEAD | sed 's#^origin/##')
  # 1. update local base branch (fast-forward only)
  if [ "$(git branch --show-current)" = "$BASE" ]; then
    up=$( [ "$RUN" ] && { git merge -q --ff-only "$B" >/dev/null 2>&1 && echo ok || echo "ff failed"; } || echo "behind $(git rev-list --count HEAD.."$B")")
  else
    up=$( [ "$RUN" ] && { git fetch -q origin "$BASE:$BASE" 2>/dev/null && echo ok || echo "ff failed"; } || echo "behind $(git rev-list --count "$BASE".."$B" 2>/dev/null)")
  fi
  # 2. worktrees: remove clean ones whose HEAD is in base
  do_ git worktree prune; wr=0; wk=0; top=$(git rev-parse --show-toplevel)
  while IFS= read -r p; do
    [ "$p" = "$top" ] || [ ! -d "$p" ] && continue
    h=$(git -C "$p" rev-parse HEAD 2>/dev/null) || continue
    if [ -z "$(git -C "$p" status --porcelain 2>/dev/null)" ] && merged "$h"; then
      do_ git worktree remove "$p" && wr=$((wr+1))
    else wk=$((wk+1)); fi
  done < <(git worktree list --porcelain | sed -n 's/^worktree //p')
  # 3. local branches merged into base (skip ones still checked out)
  lb=0; while IFS= read -r b; do
    case $b in dev|main|master|"$BASE") continue;; esac
    merged "$b" || continue
    git worktree list --porcelain | grep -qx "branch refs/heads/$b" && [ "$RUN" ] && continue
    do_ git branch -qD "$b"; lb=$((lb+1))
  done < <(git for-each-ref --format='%(refname:short)' refs/heads)
  # 4. remote branches merged into base
  rb=0; if [ "$REMOTE" ]; then while IFS= read -r r; do
    case $r in dev|main|master|HEAD|"$BASE"|"$defb") continue;; esac
    merged "origin/$r" || continue
    do_ git push -q origin --delete "$r" 2>/dev/null; rb=$((rb+1))
  done < <(git for-each-ref --format='%(refname:lstrip=3)' refs/remotes/origin); fi
  echo "$n | $BASE: $up | worktrees -$wr (kept $wk) | local branches -$lb | remote branches -$rb"
done
