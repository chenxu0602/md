from __future__ import annotations

import os
import tempfile
import unittest
from datetime import datetime
from pathlib import Path

from report_ingest.utils import date_from_metadata, date_from_name, date_from_source, discover_sources, normalize_date


class DateExtractionTests(unittest.TestCase):
    def test_date_from_name_supports_common_report_patterns(self) -> None:
        self.assertEqual(date_from_name(Path("2025-12-18_The-Crypto-Theses-2026.html")), "2025-12-18")
        self.assertEqual(date_from_name(Path("20251218-report.pdf")), "2025-12-18")
        self.assertEqual(date_from_name(Path("ARKInvest BigIdeas2026.pdf")), "2026-01-01")
        self.assertEqual(date_from_name(Path("26-research-global-data-center-outlook.pdf")), "2026-01-01")

    def test_metadata_and_mtime_fallbacks(self) -> None:
        self.assertEqual(normalize_date("D:20251223081933-05'00'"), "2025-12-23")
        self.assertEqual(date_from_metadata({"creationDate": "D:20260121073046Z"}), "2026-01-21")
        self.assertEqual(
            date_from_source(Path("ARKInvest BigIdeas2026.pdf"), {"creationDate": "D:20260121073046Z"}),
            "2026-01-21",
        )
        with tempfile.TemporaryDirectory() as tmpdir:
            path = Path(tmpdir) / "undated.txt"
            path.write_text("x", encoding="utf-8")
            timestamp = datetime(2024, 5, 6, 12, 0, 0).timestamp()
            os.utime(path, (timestamp, timestamp))
            self.assertEqual(date_from_source(path), "2024-05-06")

    def test_discovery_skips_browser_saved_asset_directories(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            root = Path(tmpdir)
            report = root / "2025-12-18_report.html"
            report.write_text("<html><body>report</body></html>", encoding="utf-8")
            assets = root / "2025-12-18_report_files"
            assets.mkdir()
            (assets / "saved_resource.html").write_text("<html><body>asset</body></html>", encoding="utf-8")

            sources = discover_sources(root)

        self.assertEqual([source.path.name for source in sources], ["2025-12-18_report.html"])


if __name__ == "__main__":
    unittest.main()
