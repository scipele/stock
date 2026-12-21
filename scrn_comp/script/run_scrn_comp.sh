#!/usr/bin/env bash
set -euo pipefail

# ============================================================
#  CONFIGURE THESE PATHS
# ============================================================

# compiled C++ program
CPP_BIN="/home/dev/stock/scrn_comp/cpp/bin/parse_screener_data"

# Directory where everything happens (CSV + HTML)
WORK_DIR="/home/dev/stock/scrn_comp"

# Name of the CSV your C++ program writes
CSV_NAME="output/clean_screener_data.csv"

# Final HTML file name
HTML_NAME="output/screener_results.html"

# Python virtualenv
VENV="/home/dev/py/.venv"

# Location of the Python generator script
PY_SCRIPT="/home/dev/stock/scrn_comp/py/create_report.py"

# ============================================================
#  SCRIPT
# ============================================================

echo "=== Stock Screener Runner ==="

# Make sure work directory exists
mkdir -p "$WORK_DIR"
cd "$WORK_DIR"

# 1. Run the C++ binary
echo "[1/3] Running C++ binary..."
"$CPP_BIN"

# Check that the CSV was actually created
if [[ ! -f "$CSV_NAME" ]]; then
    echo "ERROR: Expected CSV not found → $WORK_DIR/$CSV_NAME"
    exit 1
fi
echo "      CSV ready: $CSV_NAME"

# 2. Generate the HTML using the virtualenv
echo "[2/3] Generating HTML..."
"$VENV/bin/python" "$PY_SCRIPT" "$CSV_NAME" "$HTML_NAME"

# 3. Open the HTML
echo "[3/3] Opening results..."
xdg-open "$HTML_NAME" &

echo "Done."