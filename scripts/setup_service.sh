#!/usr/bin/env bash
# ============================================================
# Digikala Scraper — Linux Service Setup (systemd)
# ============================================================
# Run this script ONCE on your Linux VPS to install the
# scraper as a systemd service that starts on boot.
#
# Usage:
#   sudo bash setup_service.sh
#
# What it does:
#   1. Installs Python dependencies (playwright, chromium)
#   2. Creates a systemd service unit file
#   3. Enables and starts the service
#
# To manage the service afterwards:
#   sudo systemctl status  digikala-scraper
#   sudo systemctl restart digikala-scraper
#   sudo systemctl stop    digikala-scraper
#   journalctl -u digikala-scraper -f   (view live logs)
# ============================================================

set -euo pipefail

# ── Configuration (edit these) ─────────────────────────────
SERVICE_NAME="digikala-scraper"
SCRIPT_DIR="$(cd "$(dirname "$0")/.." && pwd)"   # parent of scripts/
PYTHON_SCRIPT="${SCRIPT_DIR}/digikala_scraper.py"
INPUT_CSV="${SCRIPT_DIR}/products.csv"
OUTPUT_BASE="${SCRIPT_DIR}/output/result"         # .json/.csv added automatically
SCHEDULED_TIMES="8,14,20"                         # hours or HH.MM format
OUTPUT_FORMAT="both"                              # json, csv, or both
LOG_FILE="${SCRIPT_DIR}/output/scraper.log"
RUN_AS_USER="${SUDO_USER:-$USER}"                 # the user to run as
# ───────────────────────────────────────────────────────────

echo "=========================================="
echo "  Digikala Scraper — Linux Service Setup"
echo "=========================================="
echo ""

# Check if running as root (needed for systemctl)
if [ "$EUID" -ne 0 ]; then
    echo "⚠️  This script needs root to install systemd service."
    echo "   Please run: sudo bash setup_service.sh"
    exit 1
fi

# ── Step 1: Install Python dependencies ─────────────────────
echo "[1/4] Installing Python dependencies..."
if command -v pip3 &> /dev/null; then
    pip3 install playwright --quiet
    python3 -m playwright install chromium --quiet 2>/dev/null || true
    echo "       ✅ Dependencies installed"
else
    echo "       ❌ pip3 not found. Install Python3 first."
    exit 1
fi

# ── Step 2: Create the systemd service file ─────────────────
echo "[2/4] Creating systemd service file..."

PYTHON_BIN="$(which python3)"

cat > /etc/systemd/system/${SERVICE_NAME}.service << EOF
[Unit]
Description=Digikala Product Price Scraper
After=network-online.target
Wants=network-online.target

[Service]
Type=simple
User=${RUN_AS_USER}
WorkingDirectory=${SCRIPT_DIR}
ExecStart=${PYTHON_BIN} ${PYTHON_SCRIPT} --input ${INPUT_CSV} --output ${OUTPUT_BASE} --times ${SCHEDULED_TIMES} --format ${OUTPUT_FORMAT}
Restart=always
RestartSec=30
StandardOutput=append:${LOG_FILE}
StandardError=append:${LOG_FILE}

# Environment
Environment=PYTHONUNBUFFERED=1

[Install]
WantedBy=multi-user.target
EOF

echo "       ✅ Service file created: /etc/systemd/system/${SERVICE_NAME}.service"

# ── Step 3: Create empty log file ───────────────────────────
echo "[3/4] Setting up log file..."
touch "${LOG_FILE}"
chown "${RUN_AS_USER}" "${LOG_FILE}"
echo "       ✅ Log file: ${LOG_FILE}"

# ── Step 4: Enable and start ───────────────────────────────
echo "[4/4] Enabling and starting service..."
systemctl daemon-reload
systemctl enable "${SERVICE_NAME}" 2>/dev/null
systemctl restart "${SERVICE_NAME}"

sleep 2
if systemctl is-active --quiet "${SERVICE_NAME}"; then
    echo "       ✅ Service is running!"
else
    echo "       ⚠️  Service started but may need a moment. Check status:"
    echo "          sudo systemctl status ${SERVICE_NAME}"
fi

# ── Done ────────────────────────────────────────────────────
echo ""
echo "=========================================="
echo "  ✅ Setup Complete!"
echo "=========================================="
echo ""
echo "  Service:   ${SERVICE_NAME}"
echo "  Input:     ${INPUT_CSV}"
echo "  Output:    ${OUTPUT_BASE} (+.${OUTPUT_FORMAT})"
echo "  Schedule:  ${SCHEDULED_TIMES}"
echo "  Logs:      ${LOG_FILE}"
echo ""
echo "  Commands:"
echo "    sudo systemctl status  ${SERVICE_NAME}"
echo "    sudo systemctl restart ${SERVICE_NAME}"
echo "    sudo systemctl stop    ${SERVICE_NAME}"
echo "    journalctl -u ${SERVICE_NAME} -f"
echo "    tail -f ${LOG_FILE}"
echo ""
echo "  To change schedule, edit the service file:"
echo "    sudo nano /etc/systemd/system/${SERVICE_NAME}.service"
echo "    sudo systemctl daemon-reload && sudo systemctl restart ${SERVICE_NAME}"
echo ""
