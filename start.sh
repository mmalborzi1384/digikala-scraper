#!/usr/bin/env bash
# ============================================================
# Digikala Scraper — One-Click Start (Linux)
# ============================================================
# Run this once to install and start the scraper as a service.
# It will:
#   1. Install Python dependencies
#   2. Create a systemd service (runs on boot)
#   3. Start the scraper daemon
#
# Usage:
#   sudo bash start.sh
# ============================================================

set -e

SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"

echo ""
echo "=========================================="
echo "  Digikala Scraper — One-Click Start"
echo "=========================================="
echo ""

# Check if running as root
if [ "$EUID" -ne 0 ]; then
    echo "❌ This needs root privileges."
    echo ""
    echo "Run: sudo bash start.sh"
    echo ""
    exit 1
fi

# Check Python
if ! command -v python3 &> /dev/null; then
    echo "❌ Python3 not found."
    echo ""
    echo "Install it: sudo apt install python3 python3-pip"
    echo ""
    exit 1
fi

# Install dependencies
echo "[1/3] Installing Python dependencies..."
pip3 install -r "${SCRIPT_DIR}/requirements.txt" --quiet 2>/dev/null || \
    pip3 install playwright --quiet
python3 -m playwright install chromium --quiet 2>/dev/null || true
echo "       ✅ Dependencies installed"

# Run the service setup
echo ""
bash "${SCRIPT_DIR}/scripts/setup_service.sh"

echo ""
echo "=========================================="
echo "  Done! The scraper is now running."
echo "=========================================="
echo ""
echo "  To edit products:  nano products.csv"
echo "  To stop:           bash scripts/kill.sh"
echo "  To check status:   sudo systemctl status digikala-scraper"
echo "  To view logs:      journalctl -u digikala-scraper -f"
echo ""
