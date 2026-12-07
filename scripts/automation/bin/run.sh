#!/bin/bash
# launchd entry point: run.sh <devauto subcommand> [args...]
# Sets PATH, prevents overlapping runs of the same job, appends to a per-job log.
set -u
JOB="$1"; shift
ROOT="${DEVAUTO_ROOT:-$HOME/dev-automation}"
[ -f "$ROOT/config/stack.env" ] && set -a && . "$ROOT/config/stack.env" && set +a
export PATH="/usr/bin:/bin:/usr/sbin:/sbin:${MOBILE_PORTFOLIO:-$HOME/mobile-portfolio}/toolchains/flutter/bin:$HOME/.local/bin:/opt/homebrew/bin:/usr/local/bin"
export ANDROID_SDK_ROOT="${ANDROID_SDK_ROOT:-$HOME/Library/Android/sdk}"
export LANG=en_US.UTF-8
LOG="$ROOT/logs/$JOB.log"
LOCK="$ROOT/state/.lock-$JOB"
if ! mkdir "$LOCK" 2>/dev/null; then
  # stale lock older than 6h is cleared, otherwise skip this tick
  if [ -n "$(find "$LOCK" -maxdepth 0 -mmin +360 2>/dev/null)" ]; then rmdir "$LOCK"; mkdir "$LOCK"; else
    echo "$(date '+%F %T') $JOB already running; skip" >> "$LOG"; exit 0; fi
fi
trap 'rmdir "$LOCK" 2>/dev/null' EXIT
# keep logs bounded
[ -f "$LOG" ] && [ "$(stat -f%z "$LOG")" -gt 5000000 ] && mv "$LOG" "$LOG.1"
{
  echo "===== $(date '+%F %T') $JOB $*"
  if [ "$JOB" = "probe" ]; then ls "${DEVAUTO_PROBE_DIR:-$HOME}" | head -3; echo "probe rc=$?"; exit 0; fi
  /usr/bin/python3 "$ROOT/bin/devauto.py" "$JOB" "$@"
  echo "===== exit $?"
} >> "$LOG" 2>&1
