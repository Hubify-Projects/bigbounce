#!/usr/bin/env python3
"""Restore authenticated Convex review creation times with a guarded PostgreSQL transaction."""
import argparse
import csv
import hashlib
import io
import json
import os
from pathlib import Path
import re
import stat
import subprocess
import sys

ARCHIVE_ROOT = Path.home() / "Code/.bigbounce-private"
ARCHIVE_LIMIT = 16 * 1024 * 1024
DEPLOYMENT = "brilliant-panther-471"
ARCHIVE_SCHEMA = "bigbounce/reviews-archive/v1"
COLUMNS = (
    ("convex_id", "_id", None),
    ("paper_slug", "paperSlug", None),
    ("source", "source", None),
    ("reviewer_label", "reviewerLabel", None),
    ("received_at", "receivedAt", None),
    ("blocker_count", "blockerCount", "double precision"),
    ("major_count", "majorCount", "double precision"),
    ("minor_count", "minorCount", "double precision"),
    ("recommendation", "recommendation", None),
    ("r_round_id", "rRoundId", None),
    ("pdf_url", "pdfUrl", None),
    ("notes", "notes", None),
    ("paper_version_reviewed", "paperVersionReviewed", None),
    ("source_created_at_ms", "_creationTime", "double precision"),
)


def load_archive(filename, expected_sha256):
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._-]*\.json", filename):
        raise ValueError("Use a JSON filename under the private archive directory.")
    root = ARCHIVE_ROOT.lstat()
    if (not stat.S_ISDIR(root.st_mode) or root.st_uid != os.getuid()
            or root.st_mode & 0o077 or ARCHIVE_ROOT.resolve() != ARCHIVE_ROOT):
        raise ValueError("The archive directory must be owner-only and under Code.")
    descriptor = os.open(ARCHIVE_ROOT / filename, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    with os.fdopen(descriptor, "rb") as handle:
        info = os.fstat(handle.fileno())
        if not stat.S_ISREG(info.st_mode) or info.st_uid != os.getuid() or info.st_mode & 0o077:
            raise ValueError("The archive file must be owner-only.")
        data = handle.read(ARCHIVE_LIMIT + 1)
    if len(data) > ARCHIVE_LIMIT or hashlib.sha256(data).hexdigest() != expected_sha256:
        raise ValueError("Archive size or SHA-256 does not match the approved input.")
    content = json.loads(data)
    if (not isinstance(content, dict) or content.get("deployment") != DEPLOYMENT
            or content.get("schema") != ARCHIVE_SCHEMA):
        raise ValueError("Expected a review archive from the named site-serving deployment.")
    rows = content.get("rows")
    if not isinstance(rows, list) or not rows:
        raise ValueError("The authenticated archive is empty or invalid.")
    return rows


def sql_input(rows, apply):
    columns = ", ".join(column for column, _, _ in COLUMNS)
    definitions = ",\n  ".join(f"{column} {kind or 'text'}" for column, _, kind in COLUMNS)
    expressions = []
    for _, key, kind in COLUMNS:
        expression = f"row->>'{key}'"
        expressions.append(f"({expression})::{kind}" if kind else expression)
    projection = ", ".join(expressions)
    data = io.StringIO()
    writer = csv.writer(data, lineterminator="\n")
    for row in rows:
        writer.writerow([json.dumps(row, ensure_ascii=False, separators=(",", ":"), allow_nan=False)])
    backfill = Path(__file__).with_suffix(".sql").read_text()
    return f"""begin;
set local lock_timeout = '5s';
set local statement_timeout = '60s';
create temp table raw_archive (row jsonb) on commit drop;
copy raw_archive from stdin with (format csv);
{data.getvalue()}\\.
create temp table review_archive (
  {definitions}
) on commit drop;
alter table review_archive alter column source_created_at_ms set not null;
alter table review_archive add constraint valid_review_source_time
  check (source_created_at_ms >= 0 and source_created_at_ms < 'Infinity'::double precision);
alter table review_archive add primary key (convex_id);
insert into review_archive ({columns}) select {projection} from raw_archive;
{backfill}
{"commit" if apply else "rollback"};
"""


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive")
    parser.add_argument("--expect-sha256", required=True)
    parser.add_argument("--apply", action="store_true", help="commit after the guarded comparison")
    args = parser.parse_args()
    if not os.environ.get("PGHOST") or not os.environ.get("PGDATABASE"):
        parser.error("Set PGHOST and PGDATABASE for the intended private PostgreSQL connection.")
    rows = load_archive(args.archive, args.expect_sha256)
    output = subprocess.run(
        ["psql", "--no-psqlrc", "--no-password", "--quiet", "--no-align", "--tuples-only",
         "--set", "ON_ERROR_STOP=1"],
        input=sql_input(rows, args.apply), encoding="utf-8", capture_output=True, timeout=90,
    )
    if output.returncode:
        for safe in (
            "Public roles can access the review source timestamp",
            "Review identities, stored content, or previously verified timestamps differ",
        ):
            if safe in output.stderr:
                raise ValueError(safe)
        raise ValueError("PostgreSQL rejected the backfill. Check the target, schema, and lock availability.")
    updates = int(output.stdout.strip())
    print(json.dumps({"archive_rows": len(rows), "rows_to_update": updates, "committed": args.apply}))


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, subprocess.TimeoutExpired) as error:
        sys.exit(str(error))
