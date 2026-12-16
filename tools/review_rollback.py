"""Offline inventory only. Never issues writes or authorizes a writer."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import struct

from verify_review_cutover import FIELDS, UNIQUE_KEYS, index_rows, publication_digest


def inspect_snapshot(snapshot, allow_native):
    generation = snapshot["generation"]
    if (snapshot["schema"] != "bigbounce/review-cutover-target/v3"
            or snapshot["authority"] != "convex"
            or not re.fullmatch(r"0|[1-9][0-9]*", generation) or int(generation) % 2):
        raise ValueError("Expected a closed Supabase writer at an even generation")
    publication_digest(snapshot["publication_sha256"])
    scope = json.loads(snapshot["scope"])
    if not isinstance(scope, list):
        raise ValueError("Expected table array")
    tables = {}
    for (table, columns), rows in zip(FIELDS.items(), scope, strict=True):
        tagged = []
        if not isinstance(rows, list):
            raise ValueError("Expected row array")
        for i, row in enumerate(rows):
            identity = row["convex_id"]
            if identity is None and allow_native:
                # Temporary labels only for the shared uniqueness and encoding checks.
                row = dict(row, convex_id=f"@native/{i}")
            elif not isinstance(identity, str) or identity.startswith("@"):
                raise ValueError("Invalid identity")
            tagged.append(row)
        indexed = index_rows(tagged, columns, UNIQUE_KEYS[table], source=False)
        projected = [
            {field: struct.unpack(">d", bytes.fromhex(row[key]))[0] if kind else row[key]
             for key, field, kind in columns if row[key] is not None}
            for row in tagged
        ]
        if index_rows(projected, columns, UNIQUE_KEYS[table], source=True) != indexed:
            raise ValueError("Field projection loses information")
        tables[table] = indexed
    return tables


def reconcile(before, after):
    original = inspect_snapshot(before, False)
    current = inspect_snapshot(after, True)
    if int(after["generation"]) != int(before["generation"]) + 2:
        raise ValueError("Expected exactly one activation and rollback")
    counts = {}
    for table, rows in original.items():
        latest = current[table]
        if {key for key in latest if not key.startswith("@")} != rows.keys():
            raise ValueError("Imported identity set changed")
        if any(row[key] != latest[identity][key] for identity, row in rows.items()
               for key in UNIQUE_KEYS[table]):
            raise ValueError("Logical identity changed")
        changed = sum(row != latest[identity] for identity, row in rows.items())
        counts[table] = dict(changed=changed, unchanged=len(rows)-changed,
                             unmapped=len(latest)-len(rows))
    return dict(reopen_authorized=False, counts=counts,
                publication_changed=before["publication_sha256"] != after["publication_sha256"],
                scope_sha256=[hashlib.sha256(s["scope"].encode()).hexdigest()
                              for s in (before, after)])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("snapshots", nargs=2, type=Path)
    try:
        print(json.dumps(reconcile(*(json.loads(p.read_text()) for p in parser.parse_args().snapshots))))
    except (ValueError, KeyError, TypeError, OSError):
        raise SystemExit("Invalid rollback evidence. Keep both writers closed.") from None
