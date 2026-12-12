#!/usr/bin/env python3
"""Record a BigBounce rigor event through the fenced Supabase writer."""
import json
import sys

from supabase_review_client import call_review_rpc


def record_rigor_event(args, *, insert_only=False, expected_clock=None):
    receipt = call_review_rpc("record_rigor_event", {
        "p_event": args,
        "p_insert_only": insert_only,
        "p_expected_clock": expected_clock,
    })
    if not isinstance(receipt, dict) or type(receipt.get("event_id")) is not int or type(receipt.get("changed")) is not bool or type(receipt.get("clock_ms")) not in (int, float):
        raise ValueError("Invalid Supabase rigor event receipt. Verify the event before retrying.")
    return receipt


if __name__ == "__main__":
    try:
        envelope = json.load(sys.stdin)
        print(json.dumps(record_rigor_event(envelope["args"], expected_clock=envelope.get("expectedClockMs"))))
    except (TypeError, KeyError, OSError, ValueError) as error:
        sys.exit(str(error))
