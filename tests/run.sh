#!/usr/bin/env bash
# Run the offline DEFAULT battery:
#   1. import preflight - the suite must exercise the INSTALLED package;
#   2. the 215-assertion behavioral regression battery (tests/regression/);
#   3. harness self-tests: loopback HTTP origin, vendor-shaped fixtures and their fakes.
# No network, no browser, no vendor credentials, no real Docker container, no external client.
#
# The browser-wrapper contract suite (tests/browse_task_test.py) is opt-in and stays out of the
# default CI path:  bash tests/run.sh --contract
#
# COVERAGE=1 wraps the regression battery in coverage and writes coverage.xml beside the repo root.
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
    "$PYTHON" -m coverage run --branch --source=web_access tests/regression/web_access_test.py
    "$PYTHON" -m coverage xml -o coverage.xml
    "$PYTHON" -m coverage report
else
    "$PYTHON" tests/regression/web_access_test.py
fi

# Equipment self-tests. Importing tests.harness installs the loopback-only netguard, so these
# run with outbound network blocked at the socket layer.
"$PYTHON" -m unittest discover -s tests -t . -p "test_*.py"

if [ "$CONTRACT" = "1" ]; then
    "$PYTHON" tests/browse_task_test.py
fi
