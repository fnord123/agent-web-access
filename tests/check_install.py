#!/usr/bin/env python3
"""Preflight: the default suite must import the INSTALLED web_access package.

Running from a bare checkout is a configuration error, not something to paper over with a
sys.path insertion of src/web_access: the package CI ships is the one the tests must see.
"""

import os
import sys

import web_access
import web_access.rxfetch


def _is_src(path):
    return os.path.dirname(os.path.abspath(path)).rstrip(os.sep).endswith(
        os.path.join("src", "web_access"))


def main():
    pkg = os.path.abspath(web_access.__file__ or "")
    rx = os.path.abspath(web_access.rxfetch.__file__ or "")
    print("web_access      -> %s" % pkg)
    print("web_access.rxfetch -> %s" % rx)
    if _is_src(pkg) or _is_src(rx):
        print("FAIL: tests must import the installed package, not src/web_access.\n"
              "      install it first: python -m pip install .", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
