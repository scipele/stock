
#!/bin/bash

set -euo pipefail

ROOT_DIR="/home/dev/stock/bond_pick"
PYTHON="/home/dev/py/.venv/bin/python"

PROGRAM="$ROOT_DIR/py/bond_pick.py"

echo "=================================================="
echo " BOND PORTFOLIO SELECTION"
echo "=================================================="

"$PYTHON" "$PROGRAM"

echo
echo "Bond portfolio processing completed."
echo
