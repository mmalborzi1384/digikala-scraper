#!/usr/bin/env bash
# ============================================================
# Digikala Scraper — Quick Kill Script
# ============================================================
# Stops the running daemon process.
#
# Usage:
#   bash scripts/kill.sh
#   bash scripts/kill.sh /path/to/output/dir
# ============================================================

set -e

# Find PID file
PID_DIR="${1:-output}"
PID_FILE="${PID_DIR}/daemon.pid"

# Also check common fallback locations
if [ ! -f "$PID_FILE" ]; then
    for candidate in "./output/daemon.pid" "./daemon.pid" "../output/daemon.pid"; do
        if [ -f "$candidate" ]; then
            PID_FILE="$candidate"
            break
        fi
    done
fi

if [ ! -f "$PID_FILE" ]; then
    echo "❌ No daemon.pid found. Is the scraper running?"
    echo ""
    echo "Try one of:"
    echo "  python3 digikala_scraper.py --stop"
    echo "  bash scripts/kill.sh /path/to/output/dir"
    exit 1
fi

PID=$(cat "$PID_FILE")

if [ -z "$PID" ]; then
    echo "❌ PID file is empty. Removing stale file."
    rm -f "$PID_FILE"
    exit 1
fi

# Check if process is running
if kill -0 "$PID" 2>/dev/null; then
    echo "🛑 Stopping scraper daemon (PID $PID)..."
    kill -TERM "$PID"

    # Wait up to 10 seconds for graceful shutdown
    for i in $(seq 1 20); do
        if ! kill -0 "$PID" 2>/dev/null; then
            echo "✅ Daemon stopped successfully."
            rm -f "$PID_FILE"
            exit 0
        fi
        sleep 0.5
    done

    echo "⚠️  Process still running after 10s. Sending SIGKILL..."
    kill -9 "$PID" 2>/dev/null
    rm -f "$PID_FILE"
    echo "✅ Force-killed daemon (PID $PID)."
else
    echo "⚠️  Process $PID is not running. Removing stale PID file."
    rm -f "$PID_FILE"
fi
