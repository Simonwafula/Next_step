#!/usr/bin/env bash
# Install the repo-managed NextStep systemd units so live units match
# deploy/systemd/. Run as root on the production host after owner approval.
#
# Environment overrides (all optional):
#   APP_USER, APP_GROUP, DEPLOY_HOME, REPO_ROOT, ENV_FILE, VENV_DIR,
#   SYSTEMD_DIR, SYSTEMCTL, SKIP_SYSTEMCTL=1, DRY_RUN=1
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="${REPO_ROOT:-$(cd "$SCRIPT_DIR/.." && pwd)}"
APP_USER="${APP_USER:-nexts6451}"
APP_GROUP="${APP_GROUP:-$APP_USER}"
DEPLOY_HOME="${DEPLOY_HOME:-/home/nextstep.co.ke}"
ENV_FILE="${ENV_FILE:-$DEPLOY_HOME/.env}"
VENV_DIR="${VENV_DIR:-$DEPLOY_HOME/.venv}"
SYSTEMD_DIR="${SYSTEMD_DIR:-/etc/systemd/system}"
SYSTEMCTL="${SYSTEMCTL:-systemctl}"
SKIP_SYSTEMCTL="${SKIP_SYSTEMCTL:-0}"
DRY_RUN="${DRY_RUN:-0}"

TIMERS=(
    nextstep-pipeline.timer
    nextstep-ingestion.timer
    nextstep-embeddings.timer
    nextstep-analytics.timer
    nextstep-drift.timer
    nextstep-ranking-train.timer
)

if [[ "$SYSTEMD_DIR" == "/etc/systemd/system" && "$(id -u)" -ne 0 ]]; then
    echo "Error: run as root to install units into /etc/systemd/system." >&2
    exit 1
fi

if [[ ! -d "$REPO_ROOT/deploy/systemd" ]]; then
    echo "Error: missing $REPO_ROOT/deploy/systemd" >&2
    exit 1
fi

render_unit() {
    local src="$1"
    local dest="$2"
    sed \
        -e "s#/home/nextstep.co.ke/public_html#${REPO_ROOT}#g" \
        -e "s#/home/nextstep.co.ke/.venv#${VENV_DIR}#g" \
        -e "s#/home/nextstep.co.ke/.env#${ENV_FILE}#g" \
        -e "s#/home/nextstep.co.ke#${DEPLOY_HOME}#g" \
        -e "s/^User=.*/User=${APP_USER}/" \
        -e "s/^Group=.*/Group=${APP_GROUP}/" \
        "$src" >"$dest"
}

timestamp="$(date +%Y%m%d%H%M%S)"
if [[ "$DRY_RUN" == "1" ]]; then
    echo "DRY_RUN: would install units from $REPO_ROOT/deploy/systemd into $SYSTEMD_DIR"
else
    mkdir -p "$SYSTEMD_DIR"
fi

shopt -s nullglob
for src in "$REPO_ROOT"/deploy/systemd/*.service "$REPO_ROOT"/deploy/systemd/*.timer; do
    name="$(basename "$src")"
    dest="$SYSTEMD_DIR/$name"
    if [[ "$DRY_RUN" == "1" ]]; then
        echo "DRY_RUN: $src -> $dest"
        continue
    fi
    if [[ -f "$dest" ]]; then
        cp -a "$dest" "${dest}.bak.${timestamp}"
    fi
    render_unit "$src" "$dest"
    echo "Installed $dest"
done
shopt -u nullglob

if [[ ! -f "$REPO_ROOT/scripts/run_scheduled_job.sh" ]]; then
    echo "Warning: $REPO_ROOT/scripts/run_scheduled_job.sh is missing" >&2
fi

if [[ "$SYSTEMD_DIR" == "/etc/systemd/system" && "$DRY_RUN" != "1" ]]; then
    # Existing lock files created by another user (for example during tests run
    # as root) would block the unprivileged scheduler user from opening them.
    # Fix ownership/permissions only when installing into the live unit dir, and
    # without disrupting any currently held flock.
    for lock_file in /tmp/nextstep-*.lock; do
        [[ -e "$lock_file" ]] || continue
        chown "${APP_USER}:${APP_GROUP}" "$lock_file" 2>/dev/null || true
        chmod u+rw "$lock_file" 2>/dev/null || true
    done
fi

if [[ "$SKIP_SYSTEMCTL" == "1" || "$DRY_RUN" == "1" ]]; then
    echo "Skipping systemctl calls (SKIP_SYSTEMCTL=$SKIP_SYSTEMCTL DRY_RUN=$DRY_RUN)."
    exit 0
fi

"$SYSTEMCTL" daemon-reload
"$SYSTEMCTL" enable --now "${TIMERS[@]}"
"$SYSTEMCTL" list-timers --all --no-pager "${TIMERS[@]}" || true
