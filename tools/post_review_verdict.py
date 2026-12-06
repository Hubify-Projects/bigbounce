#!/usr/bin/env python3
"""Post an external verdict through BigBounce's authorized Supabase writer."""
import json
import os
import sys
from urllib.error import URLError
from urllib.parse import urlsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def main():
    slug, label, received, date, recommendation, major, minor, notes, pdf = sys.argv[1:]
    host = os.environ.get("SUPABASE_URL", "").rstrip("/")
    key = os.environ.get("SUPABASE_SERVICE_ROLE_KEY", "")
    origin = urlsplit(host)
    if (not key or origin.username or origin.password or origin.path or origin.query or origin.fragment
            or not origin.hostname or (origin.scheme != "https"
            and not (origin.scheme == "http" and origin.hostname in {"127.0.0.1", "::1"}))):
        raise ValueError("Configure the intended Supabase URL and server-side service key.")
    body = {"p_paper_slug": slug, "p_reviewer_label": label, "p_received_at": received,
            "p_review_date": date, "p_recommendation": recommendation, "p_major_count": float(major),
            "p_minor_count": float(minor), "p_notes": notes, "p_pdf_url": pdf}
    headers = {"Content-Type": "application/json", "apikey": key}
    if not key.startswith("sb_secret_"):
        headers["Authorization"] = "Bearer " + key
    request = Request(host + "/rest/v1/rpc/post_review_verdict",
                      data=json.dumps(body, allow_nan=False).encode(), headers=headers)
    try:
        with build_opener(NoRedirect()).open(request, timeout=25) as response:
            receipt = json.load(response)
    except URLError as error:
        status = getattr(error, "code", None)
        raise ValueError(f"Supabase verdict request failed{' (HTTP ' + str(status) + ')' if status else ''}.") from None
    if (not isinstance(receipt, dict) or type(receipt.get("review_id")) is not int
            or type(receipt.get("readiness_cap")) is not int
            or type(receipt.get("wave_changed")) is not bool):
        raise ValueError("Invalid Supabase verdict receipt. Verify the existing review before retrying.")
    print(json.dumps(receipt))


if __name__ == "__main__":
    try:
        main()
    except (ValueError, OSError) as error:
        sys.exit(str(error))
