#!/usr/bin/env bash
# Run the offline DEFAULT battery: import preflight + the 215-test regression battery.
# No network, no browser, no vendor credentials, no real external client packages.
#
# The browser-wrapper contract suite (tests/browse_task_test.py) is opt-in and stays out of the
# default CI path:  bash tests/run.sh --contract
#
# COVERAGE=1 wraps the battery in coverage and writes coverage.xml beside the repo root.
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")/.."

PYTHON="${PYTHON:-python3}"
CONTRACT=0
if [ "${1:-}" = "--contract" ]; then
    CONTRACT=1
elif [ "$#" -ne 0 ]; then
    echo "usage: bash tests/run.sh [--contract]" >&2
    exit 2
fi

# Preflight: the suite must exercise the installed package, never a source checkout.
"$PYTHON" tests/check_install.py

if [ "${COVERAGE:-0}" = "1" ]; then
    "$PYTHON" -m coverage erase
    "$PYTHON" -m coverage run --branch --source=web_access tests/web_access_test.py
    "$PYTHON" -m coverage xml -o coverage.xml
    "$PYTHON" -m coverage report
else
    "$PYTHON" tests/web_access_test.py
fi

if [ "$CONTRACT" = "1" ]; then
    "$PYTHON" tests/browse_task_test.py
fi
