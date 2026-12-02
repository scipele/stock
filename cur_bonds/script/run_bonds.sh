#!/usr/bin/env bash
set -euo pipefail

BASE_DIR="/home/dev/stock/cur_bonds"
PYTHON="/home/dev/py/.venv/bin/python"
PROGRAM="$BASE_DIR/py/extract_bonds.py"

if [[ ! -x "$PYTHON" ]]; then
  echo "ERROR: Python interpreter not found or not executable: $PYTHON" >&2
  exit 1
fi

if [[ ! -f "$PROGRAM" ]]; then
  echo "ERROR: Python program not found: $PROGRAM" >&2
  exit 1
fi

"$PYTHON" "$PROGRAM" "$@"
