"""Offline fixtures. Run with python3 -B tools/tests/test_freshness_archive.py."""
from pathlib import Path
import os
import sys
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import freshness_archive as archive


class Archive(unittest.TestCase):
    def setUp(self):
        self.rows = [dict(id=i, paper_slug=s, datestamp="July 9, 2026",
                          version="v1.1", created_at=2)
                     for i, s in enumerate(sorted(archive.SLUGS), 1)]

    def test_date_then_creation(self):
        row = self.rows[0]
        history = self.rows + [dict(row, datestamp="July 10, 2026", created_at=1, version="1.2"),
                               dict(row, datestamp="2026-07-10", created_at=3, version="vAF.0.8")]
        self.assertEqual(archive.current(history)[row["paper_slug"]]["version"], "vAF.0.8")
        self.assertEqual(archive.stamp("2026-06-02 PDT"), archive.stamp("2026-06-02T07:00:00Z"))

    def test_ambiguous_or_missing(self):
        for rows in (self.rows[1:], self.rows + [dict(self.rows[0], version="v2")],
                     self.rows + [dict(self.rows[0], datestamp="yesterday")]):
            with self.assertRaises(ValueError):
                archive.current(rows)

    def test_same_label_new_bytes(self):
        original = self.rows[0]
        newer = dict(original, created_at=20, pdf_md5="a"*32)
        self.assertEqual(archive.current(self.rows+[newer])[original["paper_slug"]], newer)

    def test_pdf_consistency(self):
        from tempfile import TemporaryDirectory
        with TemporaryDirectory(dir=Path.home()/"Code") as directory:
            pdf = Path(directory)/"site/public/papers/sample.pdf"
            pdf.parent.mkdir(parents=True)
            pdf.write_bytes(b"abc")
            expected = "900150983cd24fb0d6963f7d28e17f72"
            self.assertTrue(archive.matches_pdf(directory, "/papers/sample.pdf", expected))
            pdf.write_bytes(b"different")
            self.assertFalse(archive.matches_pdf(directory, "/papers/sample.pdf", expected))
            self.assertFalse(archive.matches_pdf(directory, "/papers/../sample.pdf", expected))

    def test_review_receipts_ignore_checkout_time(self):
        from tempfile import TemporaryDirectory
        with TemporaryDirectory(dir=Path.home()/"Code") as directory:
            path = Path(directory)/"H17_2026-07-10/retest/manifest.jsonl"
            path.parent.mkdir(parents=True)
            path.write_text('{"status":"submitted-unharvested","verdict":"pending"}\n')
            self.assertEqual(archive.last_review(directory), (None, ""))
            path.write_text('{"status":"harvested","ts":"2026-07-16T06:41:11-07:00"}\n')
            os.utime(path, (0, 0))
            self.assertEqual(archive.last_review(directory)[0], archive.stamp("2026-07-16T13:41:11Z"))
            path.write_text('{"verdict":"MINOR REVISIONS"}\n')
            self.assertEqual(archive.last_review(directory)[0], archive.stamp("2026-07-10"))
            for invalid in ('{"status":"harvested","ts":"2999-01-01"}', '{'):
                path.write_text(invalid)
                with self.assertRaises(ValueError):
                    archive.last_review(directory)

    def test_scope(self):
        src = 'slug: "paper-1a",\nversion: "v1",\n},\nslug: "paper-2",\nversion: "v11",\n},'
        self.assertEqual(archive.site_versions(src), {"paper-1a":"v1", "paper-2":"v11"})
        with self.assertRaises(ValueError):
            archive.site_versions(src + "\n" + src)

    def test_partial_or_changing_page(self):
        for header, ids in [("0-0/2",[2]),("1-1/3",[2]),("1-1/2",[1]),
                            ("1-1/*",[2]),("1-1/2",[]),("1-1/2",[2,3])]:
            pages = iter([("0-0/2",[{"id":1}]),(header,[{"id":i} for i in ids])])
            with self.assertRaises(ValueError):
                archive.complete(lambda _: next(pages), "test", "date")

    def test_capped_pages(self):
        def read(query):
            n = int(query.split("offset=")[-1])
            return f"{n}-{n}/3", [{"id":n+1}]
        self.assertEqual(len(archive.complete(read, "test", "date")), 3)

    def test_reject_wrong_project_or_key(self):
        for key in ["sb_secret_fixture", "eyJ.invalid", "sb_publishable_fixture"]:
            with patch.dict(os.environ, NEXT_PUBLIC_SUPABASE_ANON_KEY=key,
                            NEXT_PUBLIC_SUPABASE_URL="https://example.invalid"):
                with self.assertRaises(ValueError):
                    archive.public_reader()


if __name__ == "__main__":
    unittest.main()
