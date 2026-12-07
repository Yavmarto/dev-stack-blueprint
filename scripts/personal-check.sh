#!/bin/bash
# Fails if tracked files contain machine/owner-specific values: your config/stack.env values,
# your home path, private IPs, tailnet hosts, or UUIDs. Keeps the blueprint reusable. Usage: make personal
set -u
cd "$(dirname "$0")/.."
pats=("/Users/[a-z]" "/home/[a-z]+/" "100\.(6[4-9]|[7-9][0-9]|1[01][0-9]|12[0-7])\.[0-9]+\.[0-9]+" "[a-z0-9-]+\.ts\.net"
      "[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}")
if [ -f config/stack.env ]; then
  while IFS='=' read -r k v; do
    v="${v%%#*}"; v="$(echo "$v" | xargs 2>/dev/null)"
    case "$k" in ''|\#*) continue;; esac
    case "$v" in ''|*'<'*|\$*|UTC|*/*) continue;; esac
    [ ${#v} -ge 3 ] && pats+=("$(printf '%s' "$v" | sed 's/[.[\*^$/]/\\&/g')")
  done < config/stack.env
fi
pats+=("$(id -un)")
fail=0
for p in "${pats[@]}"; do
  hits=$(git grep -n -I -E -i -e "$p" -- . ':!architecture/export' ':!scripts/personal-check.sh' 2>/dev/null | grep -v '<host>.<tailnet>.ts.net' | grep -v 'example.ts.net' | grep -v 'YOUR_USER')
  [ -n "$hits" ] && { echo "personal value /$p/:"; echo "$hits" | head -5; fail=1; }
done
[ $fail = 0 ] && echo "personal ok" || { echo "Replace these with config/stack.env values or placeholders."; exit 1; }
