"""Exercise the staged queue CLI in fresh processes against a loopback receiver."""
from http.server import BaseHTTPRequestHandler, HTTPServer
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import threading
import unittest

TOOLS = Path(__file__).resolve().parents[1]


class WorkerCLI(unittest.TestCase):
    def test_delivery(self):
        observed = []

        class Receiver(BaseHTTPRequestHandler):
            def log_message(self, *args):
                pass

            def do_POST(self):
                observed.append((self.path, self.headers.get("X-Review-Generation"),
                                 json.loads(self.rfile.read(int(self.headers["Content-Length"])))))
                self.send_response(200)
                self.end_headers()
                self.wfile.write(b'{"received":true}')

        with tempfile.TemporaryDirectory(dir=Path.cwd()) as folder, HTTPServer(("127.0.0.1", 0), Receiver) as server:
            thread = threading.Thread(target=server.serve_forever, daemon=True)
            thread.start()
            try:
                env = dict(PATH=os.environ["PATH"], HOME=folder, NO_PROXY="*",
                           SUPABASE_URL=f"http://127.0.0.1:{server.server_port}",
                           BIGBOUNCE_REVIEW_WRITE_SOURCE="supabase", BIGBOUNCE_REVIEW_GENERATION="3")

                def invoke(*args, payload=None, **overrides):
                    return subprocess.run([sys.executable, "-B", TOOLS/"review_job.py", *args],
                                          cwd=folder, env={**env, **overrides}, input=payload,
                                          text=True, capture_output=True, timeout=8)

                for op in ("post_review_verdict", "record_review_wave", "record_rigor_event", "seed_external_reviews"):
                    path = Path(folder)/op
                    body = {"fixture": op}
                    created = invoke("prepare", op, path, payload=json.dumps(body))
                    self.assertEqual(created.returncode, 0, created.stderr)
                    digest = created.stdout.strip()
                    self.assertEqual(path.stat().st_mode & 0o777, 0o600)
                    self.assertEqual(digest, hashlib.sha256(path.read_bytes()).hexdigest())
                    self.assertNotEqual(invoke("prepare", op, path, payload="{}").returncode, 0)
                    args = ("deliver", path, digest)
                    delivery = dict(SUPABASE_SERVICE_ROLE_KEY="local-fixture")
                    for change in (dict(BIGBOUNCE_REVIEW_GENERATION="5"),
                                   dict(BIGBOUNCE_REVIEW_WRITE_SOURCE="convex"),
                                   dict(PAPER_VERSION_WRITE_SOURCE="convex")):
                        self.assertNotEqual(invoke(*args, **delivery, **change).returncode, 0)
                    self.assertFalse(observed)
                    result = invoke(*args, **delivery)
                    self.assertEqual(result.returncode, 0, result.stderr)
                    self.assertEqual(json.loads(result.stdout), {"received": True})
                    self.assertEqual(observed, [("/rest/v1/rpc/"+op, "3:queued", body)])
                    observed.clear()
                    path.write_bytes(path.read_bytes()+b" ")
                    self.assertNotEqual(invoke(*args, **delivery).returncode, 0)
                    self.assertFalse(observed)
            finally:
                server.shutdown()
                thread.join(timeout=3)


if __name__ == "__main__":
    unittest.main()
