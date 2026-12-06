#!/usr/bin/env python3
"""Read operator-only BigBounce review metadata or save a private raw archive."""
import argparse
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import re
import stat
import sys
import tempfile
from urllib.error import URLError
from urllib.request import HTTPRedirectHandler, Request, build_opener

DEPLOYMENT = "brilliant-panther-471"
ENDPOINT = f"https://{DEPLOYMENT}.convex.cloud/api/function"
SCHEMA = "bigbounce/reviews-archive/v1"
MAX_BYTES = 16 * 1024 * 1024


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def call(path, args):
    key = os.environ.get("BIGBOUNCE_REVIEW_OPERATOR_KEY")
    if not key:
        raise ValueError("Set BIGBOUNCE_REVIEW_OPERATOR_KEY for the site-serving deployment.")
    req = Request(ENDPOINT, data=json.dumps({"path": path, "args": args, "format": "json"}).encode(),
                  headers={"Content-Type": "application/json", "Authorization": "Convex " + key})
    try:
        with build_opener(NoRedirect()).open(req, timeout=20) as response:
            body = response.read(MAX_BYTES + 1)
        if len(body) > MAX_BYTES:
            raise ValueError("Operator response exceeded the archive limit.")
        value = json.loads(body)
    except (URLError, json.JSONDecodeError, OSError):
        raise ValueError("The authorized Convex request failed.") from None
    if not isinstance(value, dict) or value.get("status") != "success":
        raise ValueError("Convex did not accept the operator read.")
    return value.get("value")


def archive(filename):
    # The production writer is independent. This file cannot enter the public
    # site snapshot or silently replace an earlier archive.
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._-]*\.json", filename):
        raise ValueError("Supply a JSON archive filename, without a directory.")
    root = Path.home() / "Code/.bigbounce-private"
    if root.parent.resolve() != root.parent:
        raise ValueError("The archive directory must be physically under Code.")
    root.mkdir(mode=0o700, exist_ok=True)
    info = root.lstat()
    if (not stat.S_ISDIR(info.st_mode) or info.st_uid != os.getuid()
            or info.st_mode & (stat.S_IRWXG | stat.S_IRWXO)):
        raise ValueError("The private archive root must be an owner-only directory.")
    target = root / filename
    if os.path.lexists(target):
        raise ValueError("Choose a new archive filename.")
    value = call("externalReviews:operatorArchive", {})
    if not isinstance(value, dict) or value.get("schema") != SCHEMA or not isinstance(value.get("rows"), list):
        raise ValueError("The operator archive was incomplete.")
    ids = [row.get("_id") for row in value["rows"] if isinstance(row, dict)]
    if (len(ids) != len(value["rows"]) or any(not isinstance(row_id, str) or not row_id for row_id in ids)
            or len(set(ids)) != len(ids)):
        raise ValueError("The operator archive did not contain unique Convex identities.")
    value.update(deployment=DEPLOYMENT, exportedAt=datetime.now(timezone.utc).isoformat())
    with tempfile.NamedTemporaryFile("w", encoding="utf-8", dir=root, prefix=".writing-", delete=False) as staged:
        temporary = Path(staged.name)
        try:
            json.dump(value, staged)
            staged.write("\n")
            staged.flush()
            os.fsync(staged.fileno())
            os.link(temporary, target)
        finally:
            temporary.unlink(missing_ok=True)
    print(json.dumps({"deployment": DEPLOYMENT, "rows": len(ids), "archive": str(target)}))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    cmd = parser.add_subparsers(dest="command", required=True)
    score = cmd.add_parser("score")
    score.add_argument("paper")
    score.add_argument("--require-registered", action="store_true", help="reject an unknown paper before posting a verdict")
    backup = cmd.add_parser("archive")
    backup.add_argument("filename")
    args = parser.parse_args()
    if args.command == "archive":
        archive(args.filename)
        return
    if not re.fullmatch(r"paper-[a-z0-9]+", args.paper):
        parser.error("Supply a canonical paper slug.")
    if args.require_registered:
        paper = call("papers:getBySlug", {"slug": args.paper})
        if not isinstance(paper, dict) or paper.get("slug") != args.paper:
            raise ValueError("The paper is not registered on the site-serving deployment.")
    rows = call("externalReviews:operatorScoreRows", {"paperSlug": args.paper})
    fields = {"reviewerLabel", "recommendation", "_creationTime"}
    if not isinstance(rows, list) or any(not isinstance(row, dict) or row.keys() != fields for row in rows):
        raise ValueError("The operator score response had unexpected fields.")
    print(json.dumps(rows))


if __name__ == "__main__":
    try:
        main()
    except (ValueError, OSError) as error:
        sys.exit(str(error))
