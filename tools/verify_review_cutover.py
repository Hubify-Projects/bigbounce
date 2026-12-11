#!/usr/bin/env python3
"""Compare private BigBounce snapshots and emit a redacted, read-only receipt."""
import argparse
from collections import Counter
from datetime import datetime, timezone
import hashlib
import json
import math
from pathlib import Path
import re
import struct

from backfill_review_source_time import COLUMNS as REVIEW_COLUMNS

WAVE_FIELDS = (
    ("paper_slug", "paperSlug", None),
    ("paper_id", "paperId", None),
    ("wave_label", "waveLabel", None),
    ("date_iso", "dateISO", None),
    ("seq", "seq", "double precision"),
    ("genuinely_new_count", "genuinelyNewCount", "double precision"),
    ("clean_wave_streak", "cleanWaveStreak", "double precision"),
    ("open_compute_count", "openComputeCount", "double precision"),
    ("open_venue_count", "openVenueCount", "double precision"),
    ("verdicts", "verdicts", None),
    ("note", "note", None),
    ("created_at", "createdAt", "double precision"),
)
EVENT_FIELDS = (
    ("label", "label", None),
    ("date_iso", "dateISO", None),
    ("description", "description", None),
    ("source", "source", None),
    ("created_at", "createdAt", "double precision"),
)
ID = (("convex_id", "_id", None),)
FIELDS = {
    "reviews": REVIEW_COLUMNS,
    "waves": ID + WAVE_FIELDS,
    "events": ID + EVENT_FIELDS,
    "caps": ID + (("slug", "slug", None), ("readiness_cap", "readinessCap", "double precision")),
}
UNIQUE_KEYS = {
    "reviews": ("source_created_at_ms",),
    "waves": ("paper_slug", "wave_label"),
    "events": ("date_iso", "label"),
    "caps": ("slug",),
}


def float_bytes(value):
    if value is None:
        return None
    if type(value) not in (float, int) or not math.isfinite(value):
        raise ValueError("Invalid source number in the mirrored scope.")
    return struct.pack(">d", value).hex()


def index_rows(rows, columns, unique_key, *, source):
    if not isinstance(rows, list):
        raise ValueError("A snapshot table is missing or malformed.")
    indexed = {}
    seen_keys = set()
    expected = {column for column, _, _ in columns}
    for row in rows:
        if not isinstance(row, dict) or (not source and set(row) != expected):
            raise ValueError("A snapshot row has an unexpected projection.")
        if source:
            row = {column: float_bytes(row.get(field)) if kind else row.get(field)
                   for column, field, kind in columns}
        else:
            for column, _, kind in columns:
                value = row[column]
                if kind and value is not None and (
                    not isinstance(value, str) or not re.fullmatch("[0-9a-f]{16}", value)
                ):
                    raise ValueError("Target numeric values must use the exact-byte SQL projection.")
        identity = row.get("convex_id")
        if not isinstance(identity, str) or not identity or identity in indexed:
            raise ValueError("A snapshot has missing or duplicate Convex identities.")
        logical_key = tuple(row[field] for field in unique_key)
        if any(not isinstance(value, str) or not value for value in logical_key) or logical_key in seen_keys:
            raise ValueError("A snapshot has a missing or duplicate review clock or entity key.")
        seen_keys.add(logical_key)
        indexed[identity] = row
    return indexed


def compare(source, target, expected_epoch):
    expected_source_schema = "bigbounce/review-cutover/v1" if expected_epoch is not None else "bigbounce/review-cutover-preflight/v1"
    if not isinstance(source, dict) or source.get("schema") != expected_source_schema:
        raise ValueError("The source snapshot has the wrong mode or schema.")
    if expected_epoch is not None:
        fence = source.get("fence")
        if (not isinstance(fence, dict) or type(fence.get("epoch")) is not int
                or fence != {"state": "fenced", "epoch": expected_epoch}):
            raise ValueError("The source snapshot does not match the expected closed epoch.")
    if not isinstance(target, dict) or target.get("schema") != "bigbounce/review-cutover-target/v1":
        raise ValueError("Use the exact-byte Supabase snapshot query.")
    if target.get("authority") != "convex":
        raise ValueError("The Supabase writer must be closed during reconciliation.")
    observed = target.get("observed_at")
    if not isinstance(observed, str) or len(observed) > 40:
        raise ValueError("Supabase snapshot time is missing or invalid.")
    observed = datetime.fromisoformat(observed)
    if observed.tzinfo is None:
        raise ValueError("The Supabase snapshot time must include its time zone.")

    summary = {}
    for table, columns in FIELDS.items():
        before = index_rows(source.get(table), columns, UNIQUE_KEYS[table], source=True)
        after = index_rows(target.get(table), columns, UNIQUE_KEYS[table], source=False)
        missing, extra = before.keys() - after.keys(), after.keys() - before.keys()
        mismatched = Counter()
        for identity in before.keys() & after.keys():
            mismatched.update(key for key in before[identity] if before[identity][key] != after[identity][key])
        summary[table] = {
            "convex_rows": len(before),
            "supabase_rows": len(after),
            "missing": len(missing),
            "extra": len(extra),
            "mismatched_fields": dict(sorted(mismatched.items())),
        }
    if not summary["caps"]["convex_rows"] or not summary["reviews"]["convex_rows"]:
        raise ValueError("The site-serving review and paper snapshots must be populated.")
    equal = all(not (r["missing"] or r["extra"] or r["mismatched_fields"]) for r in summary.values())
    return {
        "mode": "fenced" if expected_epoch is not None else "preflight",
        "convex_epoch": expected_epoch,
        "supabase_authority": target["authority"],
        "supabase_observed_at": observed.astimezone(timezone.utc).isoformat(),
        "equal": equal,
        "tables": summary,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("convex", type=Path)
    parser.add_argument("supabase", type=Path)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--expected-epoch", type=int)
    mode.add_argument("--preflight", action="store_true")
    args = parser.parse_args()
    try:
        if args.expected_epoch is not None and args.expected_epoch < 1:
            raise ValueError("A closed Convex fence has a positive epoch.")
        convex, supabase = args.convex.read_bytes(), args.supabase.read_bytes()
        target = json.loads(supabase)
        if not isinstance(target, list) or len(target) != 1:
            raise ValueError("The Supabase query must return exactly one snapshot row.")
        receipt = compare(json.loads(convex), target[0], args.expected_epoch)
    except (ValueError, OSError):
        # JSON parser and file-system failures may include private values or paths.
        parser.exit(2, "Could not verify the review snapshots. Check schema, authority, epoch and inputs.\n")
    receipt["convex_sha256"] = hashlib.sha256(convex).hexdigest()
    receipt["supabase_sha256"] = hashlib.sha256(supabase).hexdigest()
    print(json.dumps(receipt, sort_keys=True))
    return 0 if receipt["equal"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
