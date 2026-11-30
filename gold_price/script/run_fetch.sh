#!/usr/bin/env bash
# Launcher for the gold price fetcher
# Prefers the user's virtualenv at /home/dev/py/.venv when present
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_ROOT="$(cd "${SCRIPT_DIR}/.." && pwd)"
PY_SCRIPT="${PROJECT_ROOT}/py/fetch_gold_prices.py"

# Preferred virtual environment
VENV_PYTHON="/home/dev/py/.venv/bin/python"

# Ensure output directory exists
mkdir -p "${PROJECT_ROOT}/output"

# Choose Python interpreter
if [[ -x "${VENV_PYTHON}" ]]; then
    PYTHON="${VENV_PYTHON}"
    echo "Using venv: ${VENV_PYTHON}"
else
    PYTHON="python3"
    echo "Warning: /home/dev/py/.venv not found – falling back to system python3"
fi

# Run the Python script (pass through any extra args)
exec "${PYTHON}" "${PY_SCRIPT}" "$@"