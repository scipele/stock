#!/usr/bin/env bash
set -euo pipefail

# ============================================================
#  CONFIGURE THESE PATHS
# ============================================================

# compiled C++ program
CPP_BIN="/home/dev/stock/scrn_comp/cpp/bin/parse_screener_data"
CPP_SRC="/home/dev/stock/scrn_comp/cpp/src/parse_screener_data.cpp"

# Directory where everything happens (CSV + HTML)
WORK_DIR="/home/dev/stock/scrn_comp"

# Name of the CSV your C++ program writes
CSV_NAME="output/clean_screener_data.csv"

# Final HTML file name
HTML_NAME="output/screener_results.html"
COMPANY_PAGES_DIR="output/company_pages"

# Python virtualenv
VENV="/home/dev/py/.venv"

# Location of the Python generator script
PY_SCRIPT="/home/dev/stock/scrn_comp/py/create_report.py"

# ============================================================
#  SCRIPT
# ============================================================

echo "=== Stock Screener Runner ==="

pause_before_exit() {
    local exit_code=$1
    if [[ -t 0 ]]; then
        if [[ "$exit_code" -ne 0 ]]; then
            echo
            echo "Script failed with exit code $exit_code."
        fi
        echo
        read -r -p "Press Enter to close this window..." _
    fi
}

trap 'pause_before_exit $?' EXIT

# Make sure work directory exists
mkdir -p "$WORK_DIR"
cd "$WORK_DIR"

# 1. Run the C++ binary
echo "[1/4] Building C++ binary..."
mkdir -p "$(dirname "$CPP_BIN")"
g++ -std=c++17 -Wall -Wextra -pedantic -o "$CPP_BIN" "$CPP_SRC"

echo "[2/4] Running C++ binary..."
"$CPP_BIN"

# Check that the CSV was actually created
if [[ ! -f "$CSV_NAME" ]]; then
    echo "ERROR: Expected CSV not found → $WORK_DIR/$CSV_NAME"
    exit 1
fi
echo "      CSV ready: $CSV_NAME"

CSV_ROWS="$(wc -l < "$CSV_NAME")"
if [[ "$CSV_ROWS" -le 1 ]]; then
    echo "ERROR: CSV has no company rows (only header)."
    echo "       Check input formatting and parser output."
    exit 1
fi
echo "      Company rows detected: $((CSV_ROWS - 1))"

# Remove previously generated company detail pages so report output is fresh
echo "[3/4] Cleaning previous company HTML pages..."
mkdir -p "$COMPANY_PAGES_DIR"
find "$COMPANY_PAGES_DIR" -maxdepth 1 -type f -name "*.html" -delete

# 2. Generate the HTML using the virtualenv
echo "[4/4] Generating HTML..."
"$VENV/bin/python" "$PY_SCRIPT" "$CSV_NAME" "$HTML_NAME"

# Open the HTML
echo "Opening results..."
xdg-open "$HTML_NAME" &

echo "Done."