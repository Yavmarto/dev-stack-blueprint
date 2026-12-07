#!/bin/bash
set -eu
U=$(id -u); SRC="$HOME/dev-automation/launchd"; DST="$HOME/Library/LaunchAgents"
for f in "$SRC"/com.example.devauto.*.plist; do
  l=$(basename "$f" .plist)
  launchctl bootout "gui/$U/$l" 2>/dev/null || true
  rm -f "$DST/$l.plist"
  if [ "${1:-}" != "--uninstall" ]; then cp "$f" "$DST/"; launchctl bootstrap "gui/$U" "$DST/$l.plist"; echo "loaded $l"; else echo "removed $l"; fi
done
