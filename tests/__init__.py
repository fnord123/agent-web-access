"""Test tree for agent-web-access.

This package exists so the harness self-tests can be discovered from the repo root:

    python -m unittest discover -s tests -t . -p "test_*.py"

The regression script in tests/regression/ is deliberately NOT a unittest module: it is the
original 215-assertion behavioral battery and is run directly by tests/run.sh.
"""
