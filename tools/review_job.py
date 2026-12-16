"""Prepare a review RPC once, then deliver its exact bytes from a trusted queue."""
import hashlib
import json
import os
import sys
from pathlib import Path

from supabase_review_client import call_review_rpc, review_origin, review_generation

OPERATIONS = ('post_review_verdict', 'record_review_wave', 'record_rigor_event',
              'seed_external_reviews')


def context():
    if (os.environ.get('BIGBOUNCE_REVIEW_WRITE_SOURCE') != 'supabase'
            or os.environ.get('PAPER_VERSION_WRITE_SOURCE', 'supabase') != 'supabase'):
        raise ValueError('Supabase review authority required')
    return review_origin(), review_generation()


def prepare(operation, body, path):
    origin, generation = context()
    if operation not in OPERATIONS or not isinstance(body, dict):
        raise ValueError('Expected a review operation and RPC object')
    data = json.dumps(dict(version=1, operation=operation, body=body, origin=origin,
                           generation=generation), sort_keys=True, allow_nan=False).encode()
    with os.fdopen(os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), 'wb') as stream:
        stream.write(data)
        stream.flush()
        os.fsync(stream.fileno())
    return hashlib.sha256(data).hexdigest()


def deliver(path, expected):
    data = Path(path).read_bytes()
    if hashlib.sha256(data).hexdigest() != expected:
        raise ValueError('Quarantine changed review job')
    job = json.loads(data)
    if not isinstance(job, dict) or job.get('version') != 1 or job.get('operation') not in OPERATIONS:
        raise ValueError('Quarantine unknown review job')
    if (job.get('origin'), job.get('generation')) != context() or not isinstance(job.get('body'), dict):
        raise ValueError('Quarantine review job with missing or changed authority')
    return call_review_rpc(job['operation'], job['body'], pinned=(job['origin'], job['generation']))


if __name__ == '__main__':
    try:
        if len(sys.argv) == 4 and sys.argv[1] == 'prepare':
            print(prepare(sys.argv[2], json.load(sys.stdin), sys.argv[3]))
        elif len(sys.argv) == 4 and sys.argv[1] == 'deliver':
            print(json.dumps(deliver(sys.argv[2], sys.argv[3])))
        else:
            sys.exit('Use prepare RPC FILE or deliver FILE SHA256')
    except (ValueError, OSError) as error:
        sys.exit(str(error))
