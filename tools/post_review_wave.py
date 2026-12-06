#!/usr/bin/env python3
"""Record an adjudicated BigBounce review wave through the Supabase writer."""
import json
import sys

from supabase_review_client import call_review_rpc


def record_wave(args, *, insert_only=False):
    receipt = call_review_rpc("record_review_wave", {"p_wave": args, "p_insert_only": insert_only})
    if (not isinstance(receipt, dict) or type(receipt.get("wave_id")) is not int
            or type(receipt.get("changed")) is not bool):
        raise ValueError("Invalid Supabase wave receipt. Verify the wave before retrying.")
    return receipt


if __name__ == "__main__":
    try:
        print(json.dumps(record_wave(json.load(sys.stdin)["args"])))
    except (TypeError, KeyError, OSError, ValueError) as error:
        sys.exit(str(error))
