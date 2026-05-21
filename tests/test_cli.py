from __future__ import annotations

import unittest
from unittest.mock import patch

from report_ingest.cli import build_parser, bulk_main


class CliTests(unittest.TestCase):
    def test_bulk_main_translates_legacy_folder_aliases_and_passthrough(self) -> None:
        with patch("report_ingest.cli.main") as main:
            bulk_main(
                [
                    "--input-folder-name",
                    "PDFs",
                    "--output-folder-name",
                    "MDs",
                    "--db",
                    "/tmp/reports.sqlite",
                    "--force",
                    "--max-chunk-chars",
                    "1200",
                ]
            )

        main.assert_called_once_with(
            [
                "ingest",
                "--source-dir",
                "PDFs",
                "--markdown-dir",
                "MDs",
                "--db",
                "/tmp/reports.sqlite",
                "--force",
                "--max-chunk-chars",
                "1200",
            ]
        )

    def test_parser_accepts_advanced_retrieval_and_enrichment_commands(self) -> None:
        parser = build_parser()

        search = parser.parse_args(
            [
                "search",
                "ai capex risk",
                "--semantic-backend",
                "hybrid",
                "--qdrant-path",
                "/tmp/qdrant",
            ]
        )
        self.assertEqual(search.semantic_backend, "hybrid")
        self.assertEqual(search.qdrant_path, "/tmp/qdrant")

        self.assertEqual(parser.parse_args(["enrich"]).command, "enrich")
        self.assertEqual(parser.parse_args(["sections", "--role", "risk"]).role, "risk")
        self.assertEqual(parser.parse_args(["tables", "--limit", "5"]).limit, 5)
        self.assertEqual(parser.parse_args(["facts", "--metric-hint", "eps"]).metric_hint, "eps")
        self.assertEqual(parser.parse_args(["relations", "--name", "NVDA"]).name, "NVDA")
        self.assertEqual(parser.parse_args(["themes", "--name", "semiconductors"]).name, "semiconductors")
        self.assertEqual(parser.parse_args(["index-vectors", "--limit", "10"]).limit, 10)


if __name__ == "__main__":
    unittest.main()
