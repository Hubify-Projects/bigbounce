import hashlib
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import review_job as job


class Capture(unittest.TestCase):
    def test_authority(self):
        env = dict(SUPABASE_URL='https://example.invalid', BIGBOUNCE_REVIEW_WRITE_SOURCE='supabase',
                   BIGBOUNCE_REVIEW_GENERATION='3', SUPABASE_SERVICE_ROLE_KEY='private-canary')
        with tempfile.TemporaryDirectory(dir=Path.cwd()) as directory, patch.dict(os.environ, env, clear=True), patch.object(job, 'call_review_rpc') as rpc:
            for op in job.OPERATIONS:
                rpc.reset_mock()
                path = Path(directory)/op
                digest = job.prepare(op, {'fixture':1}, path)
                self.assertNotIn('private-canary',path.read_text())
                for change in [dict(SUPABASE_URL='https://different.invalid'),
                               dict(BIGBOUNCE_REVIEW_GENERATION='7'),
                               dict(BIGBOUNCE_REVIEW_WRITE_SOURCE='convex')]:
                    with patch.dict(os.environ, change), self.assertRaises(ValueError):
                        job.deliver(path, digest)
                rpc.assert_not_called()
                job.deliver(path,digest)
                rpc.assert_called_once_with(op,{'fixture':1},pinned=(env['SUPABASE_URL'],'3'))
                legacy = json.loads(path.read_bytes())
                del legacy['generation']
                path.write_text(json.dumps(legacy))
                with self.assertRaises(ValueError):
                    job.deliver(path, hashlib.sha256(path.read_bytes()).hexdigest())
                self.assertEqual(rpc.call_count,1)


if __name__ == '__main__':
    unittest.main()
