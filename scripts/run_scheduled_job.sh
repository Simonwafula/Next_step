#!/usr/bin/env bash
# Serialize DB-writing scheduled jobs behind one shared advisory lock.
#
# Usage: scripts/run_scheduled_job.sh <command> [args...]
#
# The shared lock path defaults to /tmp/nextstep-write.lock (or
# $NEXTSTEP_LOCK_DIR/nextstep-write.lock) and can be overridden with
# NEXTSTEP_WRITE_LOCK_PATH. A conflicting invocation exits 0 with a clear
# skipped_lock_held message so systemd timers do not report spurious failures.
set -uo pipefail

if [[ $# -lt 1 ]]; then
    echo "Usage: $0 <command> [args...]" >&2
    exit 2
fi

lock_path="${NEXTSTEP_WRITE_LOCK_PATH:-${NEXTSTEP_LOCK_DIR:-/tmp}/nextstep-write.lock}"

if ! exec 9>>"$lock_path"; then
    echo "Failed to open lock file: $lock_path" >&2
    exit 1
fi

if ! flock -n 9; then
    echo "skipped_lock_held: $lock_path"
    exit 0
fi

# Tell the Python CLI that the shared write lock is already held by this
# process; it will still acquire its own per-job lock for overlap protection.
export NEXTSTEP_WRITE_LOCK_HELD=1
export NEXTSTEP_WRITE_LOCK_PATH="$lock_path"
exec "$@"
