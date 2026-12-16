#!/usr/bin/env python3
"""Call BigBounce's service-only Supabase review operations."""
import json
import os
import re
from urllib.error import URLError
from urllib.parse import urlsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def review_origin():
    host = os.environ.get("SUPABASE_URL", "").rstrip("/")
    origin = urlsplit(host)
    if (origin.username is not None or origin.password is not None or origin.path or origin.query or origin.fragment
            or not origin.hostname or (origin.scheme != "https"
            and not (origin.scheme == "http" and origin.hostname in {"127.0.0.1", "::1"}))):
        raise ValueError("Configure the intended Supabase URL and server-side service key.")
    return host


def review_generation():
    # A worker keeps its original activation throughout its lifetime, including retries.
    generation = os.environ.get("BIGBOUNCE_REVIEW_GENERATION", "")
    if not re.fullmatch(r"[1-9][0-9]{0,18}", generation) or int(generation) > 2**63-1:
        raise ValueError("Set BIGBOUNCE_REVIEW_GENERATION from the original review activation.")
    return generation


def call_review_rpc(name, body, *, pinned=None):
    host, generation = review_origin(), review_generation()
    if pinned is not None and pinned != (host, generation):
        raise ValueError("Review authority changed before dispatch")
    key = os.environ.get("SUPABASE_SERVICE_ROLE_KEY", "")
    if not key:
        raise ValueError("Missing Supabase service key")
    if pinned is not None:
        generation += ":queued"
    headers = {"X-Review-Generation": generation, "Content-Type": "application/json", "apikey": key}
    if not key.startswith("sb_secret_"):
        headers["Authorization"] = "Bearer " + key
    request = Request(host + "/rest/v1/rpc/" + name,
                      data=json.dumps(body, allow_nan=False).encode(), headers=headers)
    try:
        with build_opener(NoRedirect()).open(request, timeout=25) as response:
            receipt = json.load(response)
    except URLError as error:
        status = getattr(error, "code", None)
        raise ValueError(f"Supabase review request failed{' (HTTP ' + str(status) + ')' if status else ''}.") from None
    return receipt
