
#!/bin/bash

# Master runner: Bond scoring, portfolio construction, and duration analysis

set -Eeuo pipefail

# Resolve project paths
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_DIR="$(cd "$SCRIPT_DIR/.." && pwd)"

PYTHON="/home/dev/py/.venv/bin/python"
PYTHON_DIR="$PROJECT_DIR/py"

# Python programs, in execution order
PROGRAMS=(
    "score_bonds.py"
    "build_portfolio.py"
    "analyze_duration.py"
)

echo "=============================================================="
echo " Bond Portfolio Analysis"
echo "=============================================================="
echo
echo "Project: $PROJECT_DIR"
echo "Python:  $PYTHON"
echo "Started: $(date)"
echo

# Verify Python environment
if [[ ! -x "$PYTHON" ]]; then
    echo "ERROR: Python environment not found:"
    echo "$PYTHON"
    exit 1
fi

# Verify all programs exist before starting
for program in "${PROGRAMS[@]}"; do
    if [[ ! -f "$PYTHON_DIR/$program" ]]; then
        echo "ERROR: Required program not found:"
        echo "$PYTHON_DIR/$program"
        exit 1
    fi
done

cd "$PROJECT_DIR"

# Run each program in sequence
run_step() {
    local program="$1"

    echo
    echo "=============================================================="
    echo " Running: $program"
    echo " Started: $(date)"
    echo "=============================================================="

    "$PYTHON" "$PYTHON_DIR/$program"

    echo
    echo "Completed: $program"
}

run_step "score_bonds.py"
run_step "build_portfolio.py"
run_step "analyze_duration.py"

echo
echo "=============================================================="
echo " ALL PROGRAMS COMPLETED SUCCESSFULLY"
echo " Finished: $(date)"
echo "=============================================================="
echo
echo "Output directory:"
echo "$PROJECT_DIR/output"
echo
