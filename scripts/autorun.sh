#!/usr/bin/env bash
# Keeps the Codespace app in step with main: installs requirements, runs the
# app on port 8503, and every 20 seconds pulls main; when main has moved it
# reinstalls requirements if they changed and restarts the app.
# Started automatically by .devcontainer/devcontainer.json; to start it by
# hand:  bash scripts/autorun.sh
set -u
cd "$(dirname "$0")/.."
PORT="${NEXUS_PORT:-8503}"
LOG=/tmp/nexus-app.log

# Only one copy of this loop at a time.
exec 9>/tmp/nexus-autorun.lock
if ! flock -n 9; then
  echo "NEXUS autorun is already running (log: $LOG)."
  exit 0
fi

start_app() {
  pkill -f "streamlit run app.py" 2>/dev/null
  sleep 1
  nohup python -m streamlit run app.py --server.port "$PORT" --server.address 0.0.0.0 \
    --server.headless true --server.runOnSave true >>"$LOG" 2>&1 9>&- &
  echo "$(date -u +%H:%M:%S) app started on port $PORT at $(git rev-parse --short HEAD)" | tee -a "$LOG"
}

update_code() {
  git fetch -q origin main || return 1
  [ "$(git rev-parse HEAD)" = "$(git rev-parse origin/main)" ] && [ "$(git branch --show-current)" = main ] && return 1
  # Keep any local edits aside instead of losing them.
  git diff --quiet && git diff --cached --quiet || git stash push -q -m "autorun $(date -u +%F_%T)"
  git checkout -q main && git merge -q --ff-only origin/main || git reset -q --hard origin/main
  return 0
}

update_code
python -m pip install -q -r requirements.txt >>"$LOG" 2>&1
start_app

while true; do
  sleep 20
  before=$(git rev-parse HEAD)
  if update_code; then
    git diff --quiet "$before" HEAD -- requirements.txt || python -m pip install -q -r requirements.txt >>"$LOG" 2>&1
    start_app
  elif ! pgrep -f "streamlit run app.py" >/dev/null; then
    start_app
  fi
done
