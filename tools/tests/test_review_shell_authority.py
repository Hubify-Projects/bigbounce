"""Offline checks for shell writer selection, independent of hosted state."""
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

TOOLS = Path(__file__).resolve().parents[1]
REVIEW = "BIGBOUNCE_REVIEW_WRITE_SOURCE"
VERSION = "PAPER_VERSION_WRITE_SOURCE"
ARGS = {
    "post_verdict": ["P4", "test", "accept", "0", "0", "absent"],
    "record_wave": ["P4", "test", "2026-12-01", "0", "0", "0", "0", "a:EXT:accept"],
    "directive_g": ["P4", "fixture", "test"],
    "insert_arxiv_ids": ["--dry-run"],
}


class Authority(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name) / "tools"
        self.root.mkdir()
        for name in ARGS:
            shutil.copy(TOOLS / (name + ".sh"), self.root)
        for name in ["curl", "post_review_verdict.py", "post_review_wave.py",
                     "convex_review_reader.py", "paper_registry.py"]:
            path = self.root / name
            if name == "curl":
                path.write_text('#!/bin/sh\necho curl >> "$LOG"\nexit 91\n')
                path.chmod(0o755)
            else:
                path.write_text('import os\nwith open(os.environ["LOG"],"a") as f: print('
                                + repr(name) + ', file=f)\nraise SystemExit(91)\n')

    def invoke(self, name, review=None, version=None, verify=False):
        log = self.root / "calls"
        log.write_text("")
        env = {"PATH": str(self.root) + ":" + os.environ["PATH"],
               "HOME": str(self.root), "LOG": str(log)}
        for key, value in [(REVIEW, review), (VERSION, version)]:
            if value is not None:
                env[key] = value
        flags = ["--verify-only"] if verify else []
        result = subprocess.run(["bash", name + ".sh", *flags, *ARGS[name]],
                                cwd=self.root, env=env, text=True, capture_output=True)
        self.assertNotEqual(result.returncode, 0, result)
        return log.read_text().splitlines(), result.stderr

    def test_review_routes(self):
        for name, target in [("post_verdict", "post_review_verdict.py"),
                             ("record_wave", "post_review_wave.py")]:
            for setting in [None, "", "unknown"]:
                calls, error = self.invoke(name, setting)
                self.assertEqual(calls, [])
                self.assertIn(REVIEW, error)
            for review, version in [("convex", "supabase"), ("supabase", "convex")]:
                calls, error = self.invoke(name, review, version)
                self.assertEqual(calls, [])
                self.assertIn("conflicting", error)
            self.assertEqual(self.invoke(name, "supabase")[0], [target])
            legacy = "curl" if name == "record_wave" else "convex_review_reader.py"
            self.assertEqual(self.invoke(name, "convex")[0], [legacy])

    def test_publication(self):
        for verify in [True, False]:
            for version in [None, "", "unknown", "supabase"]:
                calls, error = self.invoke("directive_g", version=version, verify=verify)
                self.assertEqual(calls, [])
                self.assertIn(VERSION, error)
            self.assertEqual(self.invoke("directive_g", "supabase", "convex", verify)[0], [])
            self.assertEqual(self.invoke("directive_g", version="convex", verify=verify)[0],
                             ["paper_registry.py"])
        calls, error = self.invoke("insert_arxiv_ids")
        self.assertEqual(calls, [])
        self.assertIn("Retired", error)
        self.assertNotIn("curl", error)


if __name__ == "__main__":
    unittest.main()
