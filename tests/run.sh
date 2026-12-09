#!/usr/bin/env bash
# Run the offline regression battery. No network, no browser, no keys.
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")/.."
python3 tests/browse_task_test.py
python3 tests/web_access_test.py
