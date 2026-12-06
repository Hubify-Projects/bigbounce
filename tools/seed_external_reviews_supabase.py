#!/usr/bin/env python3
"""Send a bounded external-review batch through the gated Supabase writer."""
import json
import sys

from supabase_review_client import call_review_rpc


def main():
    rows = json.load(sys.stdin)
    if not isinstance(rows, list):
        raise ValueError("Expected a list of review rows.")
    totals = call_review_rpc("seed_external_reviews", {
        "p_reviews": rows, "p_replace_existing": "--replace-existing" in sys.argv,
    })
    fields = ("inserted", "updated", "preserved")
    if (not isinstance(totals, dict) or any(type(totals.get(k)) is not int or totals[k] < 0 for k in fields)
            or sum(totals[k] for k in fields) != len(rows)):
        raise ValueError("Invalid bulk review receipt. Verify by identity before retrying.")
    print(json.dumps(totals))


if __name__ == "__main__":
    try:
        main()
    except (ValueError, OSError) as error:
        sys.exit(str(error))
