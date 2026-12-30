#!/bin/bash
# Prints a markdown snapshot of the live stack. Usage: make inventory
set -u
[ -f config/stack.env ] && set -a && . config/stack.env && set +a
export PATH="/opt/homebrew/bin:$HOME/.local/bin:$PATH"
v(){ "$@" 2>/dev/null | grep -m1 -iE "[0-9]+\.[0-9]+" ; }
echo "# Inventory snapshot — $(date '+%F %H:%M %Z')"
echo; echo "## Host"
echo "- macOS $(sw_vers -productVersion 2>/dev/null), $(( $(sysctl -n hw.memsize 2>/dev/null || echo 0) / 1073741824 )) GB RAM, $(uname -m)"
echo; echo "## Tool versions"
for t in "node -v" "python3 --version" "repowise --version" "graphify --version" "likec4 --version" "uipro --version" "agy --version" "claude --version" "codex --version" "paperclipai --version" "gh --version" "gitleaks version" "trivy --version"; do
  echo "- \`${t%% *}\`: $(v $t | cut -c1-90)"; done
echo; echo "## launchd user agents"
ls ~/Library/LaunchAgents 2>/dev/null | sed 's/^/- /'
echo; echo "## Repowise workspace"
grep -E "^- path:|alias:" "${REPOWISE_WORKSPACE:-$HOME/repowise-workspace}/.repowise-workspace.yaml" 2>/dev/null | paste - - | awk '{print "- "$5" → "$3}'
echo; echo "## Paperclip agents"
paperclipai agent list -C "${PAPERCLIP_COMPANY_ID:-}" --json 2>/dev/null | python3 -c 'import json,sys;[print(f"- {a[\"name\"]} ({a[\"role\"]}, {a.get(\"adapterType\",\"\")})") for a in json.load(sys.stdin)]' || echo "- (not reachable; run paperclipai connect)"
echo; echo "## Antigravity MCP servers"
ls ~/.gemini/antigravity-cli/mcp 2>/dev/null | sed 's/^/- /'
