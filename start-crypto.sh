#!/usr/bin/env bash
# start-crypto.sh — entrypoint for the CPU-only crypto autoresearch Akash deployment.
#
# Starts the generic monitor server on port 8080 (Akash needs an exposed port)
# and then runs the crypto agent loop in domains/crypto.

set -euo pipefail

: "${APP_HOME:=/app/autoresearch}"
: "${DATA_DIR:=/data}"
: "${LOG_DIR:=/data/logs}"
: "${OUTPUT_DIR:=/data/output}"
: "${MONITOR_PORT:=8080}"

export APP_HOME DATA_DIR LOG_DIR OUTPUT_DIR MONITOR_PORT

mkdir -p "$DATA_DIR" "$LOG_DIR" "$OUTPUT_DIR"

cd "$APP_HOME"

# The agent loop refuses to run on main/master. Make sure we are on a feature branch.
current_branch=$(git rev-parse --abbrev-ref HEAD)
if [[ "$current_branch" == "main" || "$current_branch" == "master" ]]; then
    echo "Switching from $current_branch to a feature branch for safety."
    git checkout -B autoresearch/deploy
fi

# Start the monitor server so the deployment has a globally exposed service.
python /app/autoresearch/monitor_server.py "$MONITOR_PORT" > "$LOG_DIR/monitor.log" 2>&1 &
monitor_pid=$!
sleep 2
if kill -0 "$monitor_pid" 2>/dev/null; then
    echo "Monitor server started on port $MONITOR_PORT"
else
    echo "WARNING: Monitor server failed to start" >&2
fi

# Run the crypto autoresearch loop.
cd "$APP_HOME/domains/crypto"
exec python agent_loop.py
