from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from report_ingest.extraction import extract_claims, extract_entities
from report_ingest.models import Chunk, ConvertedDocument
from report_ingest.storage_sqlite import connect, init_db, query_claims, upsert_document


class ExtractionQualityFlagTests(unittest.TestCase):
    def test_disclosure_claim_is_flagged_not_silently_dropped(self) -> None:
        document = _document(Path("/tmp/report.md"))
        chunk = Chunk(
            chunk_index=0,
            section_path=["Disclosures"],
            text=(
                "Risk disclosure: This material is for informational purposes only and "
                "forecasts are inherently limited by market risk and uncertainty."
            ),
        )

        claims = extract_claims(document, chunk)

        self.assertEqual(len(claims), 1)
        self.assertIn("disclosure_or_legal_context", claims[0].quality_flags)
        self.assertIn("disclosure_section", claims[0].quality_flags)
        self.assertLess(claims[0].confidence, 0.55)

    def test_entity_quality_flags_mark_low_confidence_organization(self) -> None:
        entities = extract_entities("Acme Corp faces execution risk while NASDAQ: NVDA grows.")
        acme = next(entity for entity in entities if entity.name == "Acme Corp")

        self.assertIn("low_confidence_rule_match", acme.quality_flags)
        self.assertIn("short_organization_name", acme.quality_flags)

    def test_citation_like_claim_is_flagged(self) -> None:
        document = _document(Path("/tmp/report.md"))
        chunk = Chunk(
            chunk_index=0,
            section_path=["References"],
            text=(
                "InferenceMax. 2025. LLM inference performance is a major concern "
                "in providing AI services, but accurate measurement remains difficult."
            ),
        )

        claims = extract_claims(document, chunk)

        self.assertEqual(len(claims), 1)
        self.assertIn("bibliographic_or_citation_context", claims[0].quality_flags)
        self.assertLess(claims[0].confidence, 0.55)

    def test_duplicate_claim_occurrence_is_recorded(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            conn = connect(Path(tmpdir) / "reports.sqlite")
            init_db(conn)
            document = _document(Path(tmpdir) / "report.md")
            claim_text = (
                "Power constraints will create execution risk for data center deployment "
                "and may delay expected capacity growth."
            )
            chunks = [
                Chunk(chunk_index=0, section_path=["Risks"], text=claim_text),
                Chunk(chunk_index=1, section_path=["Risks"], text=claim_text),
            ]

            upsert_document(conn, document, chunks, None)
            result = query_claims(conn, claim_type="risk", limit=10)

        self.assertEqual(len(result["records"]), 1)
        record = result["records"][0]
        self.assertEqual(record["occurrence_count"], 2)
        self.assertIn("duplicate_claim_text", record["quality_flags_json"])


def _document(path: Path) -> ConvertedDocument:
    return ConvertedDocument(
        source_path=path,
        source_type="markdown",
        source_sha256="quality-flags-sha",
        markdown="# Report",
        title="Report",
        published_date="2026-01-01",
    )


if __name__ == "__main__":
    unittest.main()
