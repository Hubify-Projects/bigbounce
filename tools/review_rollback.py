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
    bindings = {}
    ids = json.loads(snapshot["rollback_ids"])
    if not isinstance(ids, list):
        raise ValueError("Expected private identity arrays")
    for (table, columns), rows, pairs in zip(FIELDS.items(), scope, ids, strict=True):
        bindings[table] = {}
        seen = set()
        last_native = 0
        tagged = []
        if not isinstance(rows, list) or not isinstance(pairs, list):
            raise ValueError("Expected row array")
        for pair, row in zip(pairs, rows, strict=True):
            if not isinstance(pair, list) or len(pair) != 2:
                raise ValueError("Malformed binding")
            pk, imported = pair
            if (not re.fullmatch("[1-9][0-9]{0,18}", pk) or int(pk) >= 2**63
                    or pk in seen or imported != row["convex_id"]):
                raise ValueError("Invalid database identity")
            seen.add(pk)
            identity = row["convex_id"]
            if identity is None and allow_native:
                if int(pk) <= last_native:
                    raise ValueError("Unordered native identities")
                last_native = int(pk)
                row = dict(row, convex_id=f"@native/{table}/{pk}")
            elif not isinstance(identity, str) or identity.startswith("@"):
                raise ValueError("Invalid identity")
            bindings[table][row["convex_id"]] = pk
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
    return tables, bindings


def bind_review_readback(snapshot, documents, *, rounds=(), prior=None):
    """Return a private SQL-key to Convex-ID map. Never log these values."""
    tables, bindings = inspect_snapshot(snapshot, True)
    columns = FIELDS["reviews"]
    fields = {field for _, field, _ in columns}
    actual = index_rows(documents, columns, UNIQUE_KEYS["reviews"], source=True)
    if any(set(doc) - fields or any(value is None for value in doc.values())
           for doc in documents):
        raise ValueError("Unexpected review field or explicit null")
    round_index = {}
    for record in rounds:
        key = record.get("_id")
        if not isinstance(key, str) or not key or key in round_index:
            raise ValueError("Missing or ambiguous round identity")
        round_index[key] = record
    for doc in documents:
        if "rRoundId" in doc:
            record = round_index.get(doc["rRoundId"])
            if (not record or record.get("paperSlug") != doc["paperSlug"]
                    or not doc.get("paperVersionReviewed")
                    or record.get("paperVersionReviewed") != doc["paperVersionReviewed"]):
                raise ValueError("Unverified round, paper or manuscript version")
    by_clock = {row["source_created_at_ms"]: row for row in actual.values()}
    expected = tables["reviews"]
    if len(expected) != len(actual):
        raise ValueError("Incomplete or extra review readback")
    result = {}
    for identity, row in expected.items():
        found = by_clock.get(row["source_created_at_ms"])
        if found is None or found["convex_id"].startswith("@"):
            raise ValueError("Missing review or invalid destination ID")
        destination = found["convex_id"]
        if not identity.startswith("@") and identity != destination:
            raise ValueError("Imported review ID changed")
        if dict(row, convex_id=destination) != found:
            raise ValueError("Destination review content changed")
        result[bindings["reviews"][identity]] = destination
    if prior is not None and result != prior:
        raise ValueError("Review binding changed on retry")
    return result


def reconcile(before, after):
    original, old_ids = inspect_snapshot(before, False)
    current, new_ids = inspect_snapshot(after, True)
    if int(after["generation"]) != int(before["generation"]) + 2:
        raise ValueError("Expected exactly one activation and rollback")
    counts = {}
    for table, rows in original.items():
        latest = current[table]
        if {key for key in latest if not key.startswith("@")} != rows.keys():
            raise ValueError("Imported identity set changed")
        if any(old_ids[table][key] != new_ids[table][key] for key in rows):
            raise ValueError("Imported database identity changed")
        if any(row[key] != latest[identity][key] for identity, row in rows.items()
               for key in UNIQUE_KEYS[table]):
            raise ValueError("Logical identity changed")
        changed = sum(row != latest[identity] for identity, row in rows.items())
        counts[table] = dict(changed=changed, unchanged=len(rows)-changed,
                             unmapped=len(latest)-len(rows))
    return dict(reopen_authorized=False, counts=counts,
                binding_sha256=[hashlib.sha256(s["rollback_ids"].encode()).hexdigest()
                                for s in (before, after)],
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
