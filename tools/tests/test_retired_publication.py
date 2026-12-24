"""Check the archived writers offline, without loading any original recipe."""
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

TOOLS = Path(__file__).resolve().parents[1]
STOPS = {"seed_convex_from_current_state.ts", "v3_bundled_paper_bump.mjs"}


class RetiredPublication(unittest.TestCase):
    def test_no_executable_copy(self):
        archived = {p.name.removesuffix(".md") for p in
                    (TOOLS / "historical-review-recipes").glob("*.md")}
        self.assertTrue(STOPS <= archived)
        for name in archived - STOPS:
            self.assertFalse((TOOLS / name).exists(), name)
        for path in TOOLS.iterdir():
            if path.suffix in {".ts", ".js", ".mjs", ".cjs"}:
                self.assertNotRegex(path.read_text(),
                                    r"\.mutation\s*\(\s*api\.paperVersions\.bump\b",
                                    path.name)

    def test_legacy_commands_stop(self):
        with tempfile.TemporaryDirectory() as folder:
            for name in STOPS:
                src = TOOLS / name
                self.assertNotRegex(src.read_text(), r"\b(import|require|fetch|process)\b")
                # Both notices are plain JavaScript, even the former TS seeder.
                dst = Path(folder) / "notice.mjs"
                shutil.copyfile(src, dst)
                r = subprocess.run(["node", dst.name], cwd=folder, capture_output=True,
                                   text=True, timeout=10)
                self.assertNotEqual(r.returncode, 0)
                self.assertIn("Error: Retired Convex publication command", r.stderr)
                self.assertEqual(list(Path(folder).iterdir()), [dst])


if __name__ == "__main__":
    unittest.main()
