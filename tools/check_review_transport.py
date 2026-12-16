"""Test review header forwarding without touching a writer or reading its state."""
import json
import os
import secrets
import sys
from supabase_review_client import call_review_rpc, review_origin


def check():
    origin = review_origin()
    if origin != 'https://bbpgclrvllykqlhasayv.supabase.co' and not origin.startswith(
            ('http://127.0.0.1:', 'http://localhost:')):
        raise ValueError('Use the BigBounce project or a local fixture')
    challenge = str(secrets.randbelow(10**17) + 1)
    old = os.environ.get('BIGBOUNCE_REVIEW_GENERATION')
    try:
        os.environ['BIGBOUNCE_REVIEW_GENERATION'] = challenge
        for queued in (False, True):
            pin = (origin, challenge) if queued else None
            for match in (True, False):
                expected = challenge + (':queued' if queued == match else '')
                result = call_review_rpc('check_review_transport', {'expected': expected}, pinned=pin)
                if result is not match:
                    raise ValueError('Review header missing or altered')
    finally:
        if old is None:
            del os.environ['BIGBOUNCE_REVIEW_GENERATION']
        else:
            os.environ['BIGBOUNCE_REVIEW_GENERATION'] = old
    print(json.dumps(dict(direct=True, queued=True, mismatch_rejected=True)))


if __name__ == '__main__':
    try:
        check()
    except (OSError, ValueError) as error:
        sys.exit(str(error))
