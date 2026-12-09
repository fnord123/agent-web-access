#!/usr/bin/env python3
"""QA approval gate: decide whether a pull request has the required Eric approval.

Usage:  qa_gate.py <pr-author> <eric-login> <reviews.jsonl>

`reviews.jsonl` is one JSON object per review: {"login", "state", "submitted_at", "id"}.
Exit 0 (pass) only when the governing review is APPROVED; exit 1 otherwise.

Normal PR: the LATEST review by Eric must be APPROVED.
Eric-authored PR: GitHub forbids approving your own pull request, so requiring an Eric review
would deadlock. The gate then reads the NEWEST review by anyone else and still requires APPROVED.
"""

import json
import sys

APPROVED = "APPROVED"


def newest(rs):
    return max(rs, key=lambda r: (r.get("submitted_at") or "", r.get("id") or 0))


def decide(author, eric, reviews):
    if author == eric:
        others = [r for r in reviews if r["login"] != author]
        latest = newest(others) if others else None
        if latest and latest["state"] == APPROVED:
            return 0, ("PASS: Eric-authored PR; newest non-author review is APPROVED by %s."
                       % latest["login"])
        return 1, ("BLOCKED: Eric-authored PR needs an APPROVED review from another reviewer; "
                   "GitHub does not allow Eric to approve his own PR. Newest non-author review: %r"
                   % (latest or "none"))

    mine = [r for r in reviews if r["login"] == eric]
    latest = newest(mine) if mine else None
    if latest and latest["state"] == APPROVED:
        return 0, "PASS: latest Eric review is APPROVED (%s)." % latest["submitted_at"]
    return 1, ("BLOCKED: latest Eric review state is %s (need APPROVED)."
               % (latest["state"] if latest else "none"))


def main(argv):
    if len(argv) != 3:
        print((__doc__ or "").strip(), file=sys.stderr)
        return 2
    author, eric, path = argv
    with open(path, encoding="utf-8") as fh:
        reviews = [json.loads(line) for line in fh if line.strip()]
    code, message = decide(author, eric, reviews)
    print(message)
    return code


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
