"""Public BigBounce archive inputs for site_freshness_check.sh (Python 3.9+)."""
import hashlib
import json
import os
import re
from pathlib import Path
from datetime import datetime, timezone, timedelta
from urllib.request import build_opener, HTTPRedirectHandler, Request

ORIGIN = "https://bbpgclrvllykqlhasayv.supabase.co"
SLUGS = {"paper-" + s for s in "1a 1b 1n 2 2l 3 4 4p 5 a3m af su".split()}


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args):
        return None


def public_reader():
    key = os.environ.get("NEXT_PUBLIC_SUPABASE_ANON_KEY", "")
    if not key:
        key = (Path.home() / "Code/bigbounce-runtime/publishable-key").read_text().strip()
    if not re.fullmatch(r"sb_publishable_[A-Za-z0-9_-]+", key):
        raise ValueError("expected a Supabase publishable key")
    if os.environ.get("NEXT_PUBLIC_SUPABASE_URL", ORIGIN).rstrip("/") != ORIGIN:
        raise ValueError("unexpected project")
    client = build_opener(NoRedirect())

    def fetch(query):
        request = Request(ORIGIN + "/rest/v1/" + query,
                          headers={"apikey": key, "Prefer": "count=exact"})
        with client.open(request, timeout=12) as response:
            return response.headers.get("Content-Range", ""), json.load(response)
    return fetch


def complete(fetch, table, fields):
    rows = []
    total = None
    seen = set()
    while total is None or len(rows) < total:
        offset = len(rows)
        header, page = fetch(f"{table}?select=id,{fields}&order=id.asc&limit=250&offset={offset}")
        match = re.fullmatch(r"(\d+)-(\d+)/(\d+)", header)
        if not match or not isinstance(page, list) or not 0 < len(page) <= 250:
            raise ValueError("missing archive page")
        start, last, count = map(int, match.groups())
        if (start != offset or last != offset + len(page) - 1 or last >= count
                or total not in (None, count) or count > 100000):
            raise ValueError("inconsistent archive range")
        total = count
        for row in page:
            ident = row["id"]
            if not ident or ident in seen:
                raise ValueError("missing or repeated row identity")
            seen.add(ident)
        rows.extend(page)
    return rows


def stamp(value):
    if re.fullmatch(r"[A-Za-z]+ \d{1,2}, \d{4}", value):
        return datetime.strptime(value, "%B %d, %Y").replace(tzinfo=timezone.utc)
    if re.fullmatch(r"\d{4}-\d{2}-\d{2}( PDT)?", value):
        zone = timezone(timedelta(hours=-7)) if value.endswith(" PDT") else timezone.utc
        return datetime.fromisoformat(value[:10]).replace(tzinfo=zone)
    if re.fullmatch(r"\d{4}-\d{2}-\d{2}T\d\d:\d\d:\d\d(\.\d+)?Z", value):
        return datetime.fromisoformat(value[:-1] + "+00:00")
    raise ValueError("unknown date format")


def current(rows):
    histories = {}
    for r in rows:
        if type(r["created_at"]) is not int or not re.fullmatch(r"v?[A-Za-z0-9][A-Za-z0-9_.+-]+", r["version"]):
            raise ValueError("invalid version record")
        histories.setdefault(r["paper_slug"], []).append(
            (stamp(r["datestamp"]), r["created_at"], r))
    if set(histories) != SLUGS:
        raise ValueError("paper inventory changed")
    winners = {}
    for slug, history in histories.items():
        history.sort(key=lambda entry: entry[:2], reverse=True)
        if len(history) > 1 and history[0][:2] == history[1][:2]:
            raise ValueError("ambiguous current version")
        winners[slug] = history[0][2]
    return winners


def read_archive(fetch):
    versions = complete(fetch, "paper_versions", "paper_slug,version,created_at,datestamp,pdf_md5")
    waves = complete(fetch, "readiness_metrics", "date_iso")
    winners = current(versions)
    if not all(re.fullmatch("[0-9a-f]{32}", r["pdf_md5"]) for r in winners.values()):
        raise ValueError("missing archive checksum")
    return winners, max(stamp(w["date_iso"]) for w in waves)


def matches_pdf(repo, href, expected):
    # MD5 is the archive's historical consistency field, not a signature.
    if not re.fullmatch(r"/papers/[A-Za-z0-9._+-]+[.]pdf", href):
        return False
    for base in ("site/public", "public"):
        path = Path(repo) / base / href[1:]
        if path.is_file():
            if path.resolve() != path.absolute():
                return False
            with path.open("rb") as src:
                digest = hashlib.md5(usedforsecurity=False)
                for chunk in iter(lambda: src.read(65536), b""):
                    digest.update(chunk)
                return digest.hexdigest() == expected
    return False


def site_versions(text):
    entries = re.findall(r'^\s*slug:\s*"([^"]+)",(.*?)(?=^\s*},)', text, re.M | re.S)
    result = {}
    for slug, body in entries:
        values = re.findall(r'^\s*version:\s*"([^"]+)",', body, re.M)
        if slug in result or len(values) != 1:
            raise ValueError("ambiguous site version")
        result[slug] = values[0]
    return result


def last_review(directory):
    """Use completed review receipts only. A checkout's mtime is not a review."""
    latest, source = None, ""
    for path in sorted(Path(directory).rglob("manifest.jsonl")):
        date = re.search(r"\d{4}-\d\d-\d\d", str(path.parent.relative_to(directory)))
        for line in path.read_text().splitlines():
            if not line.strip():
                continue
            row = json.loads(line)
            status = str(row.get("status") or "").strip().lower()
            verdict = str(row.get("verdict") or "").strip().lower()
            if status not in {"harvested", "harvested-legacy", "harvested-recovered", "complete"}:
                if status or not verdict.startswith(("accept", "major", "minor", "reject")):
                    continue
            event = None
            for key in ("harvested_at", "harvested", "ts", "timestamp", "date"):
                value = row.get(key)
                if not isinstance(value, str) or not re.match(r"^\d{4}-", value):
                    continue
                event = datetime.fromisoformat(value.replace("Z", "+00:00"))
                if event.tzinfo is None:
                    if len(value) != 10:
                        raise ValueError("unqualified review time")
                    event = event.replace(tzinfo=timezone.utc)
                event = event.astimezone(timezone.utc)
                break
            if event is None:
                if not date:
                    raise ValueError("undated review")
                event = stamp(date.group())
            if event > datetime.now(timezone.utc):
                raise ValueError("future review")
            if latest is None or event > latest:
                latest, source = event, str(path)
    return latest, source
