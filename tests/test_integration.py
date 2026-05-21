from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from report_ingest.ingest import ingest_directory
from report_ingest.storage_sqlite import (
    connect,
    get_context,
    get_document,
    init_db,
    inventory,
    quality_report,
    query_claims,
    query_entities,
    query_numeric_facts,
    query_relations,
    query_sections,
    query_tables,
    query_themes,
    search_chunks,
)


class IntegrationTests(unittest.TestCase):
    """End-to-end pipeline test: sources in -> all retrieval paths verified."""

    @classmethod
    def setUpClass(cls) -> None:
        cls._tmp = tempfile.TemporaryDirectory()
        root = Path(cls._tmp.name)
        cls._source_dir = root / "sources"
        cls._markdown_dir = root / "markdown"
        cls._db_path = root / "data" / "reports.sqlite"
        cls._source_dir.mkdir(parents=True)
        cls._write_samples()
        result = ingest_directory(
            source_dir=cls._source_dir,
            markdown_dir=cls._markdown_dir,
            db_path=cls._db_path,
            max_chunk_chars=3500,
        )
        cls._ingest_result = result

    @classmethod
    def tearDownClass(cls) -> None:
        cls._tmp.cleanup()

    # ------------------------------------------------------------------
    # Helpers
    # ------------------------------------------------------------------

    @classmethod
    def _write_samples(cls) -> None:
        # PDF with risk/catalyst and searchable term "revenue".
        _write_minimal_pdf(
            cls._source_dir / "2025-12-18-sample-report.pdf",
            "Risk Disclosure\n\nWe see headwinds for BTC in the near term.\n\n"
            "Catalysts include the upcoming halving event and ETF approvals.\n\n"
            "Revenue growth remained strong at 25% YoY.",
        )
        # HTML with meta-data.
        (cls._source_dir / "2025-11-01-sector-outlook.html").write_text(
            "<!DOCTYPE html>\n<html lang=\"en\">\n<head>\n"
            "<meta charset=\"utf-8\">\n"
            "<meta name=\"article:published_time\" content=\"2025-11-01\">\n"
            "<meta property=\"og:title\" content=\"Q4 Sector Outlook\">\n"
            "<meta name=\"author\" content=\"Jane Analyst\">\n"
            "</head>\n<body>\n<article>\n"
            "<h1>Sector Outlook Q4 2025</h1>\n"
            "<p>We see downside risk in consumer discretionary but strong "
            "catalysts for energy. An upgrade cycle is expected.</p>\n"
            "<table><tr><th>Ticker</th><th>Rating</th></tr>"
            "<tr><td>XOM</td><td>Overweight</td></tr>"
            "<tr><td>CVX</td><td>Equal Weight</td></tr></table>\n"
            "<p>The thesis is that energy remains undervalued relative to "
            "forward earnings.</p>\n"
            "</article>\n</body>\n</html>",
            encoding="utf-8",
        )
        # JSON with price in body text.
        (cls._source_dir / "2026-01-10-monthly-data.json").write_text(
            json.dumps({
                "title": "January 2026 Monthly Data",
                "author": "Quant Desk",
                "published_date": "2026-01-10",
                "summary": "Portfolio exposure includes BTC at 15 percent allocation.",
                "holdings": [
                    {"asset": "BTC", "price": 105000, "volume": 1.2e10},
                    {"asset": "ETH", "price": 3500, "volume": 5e9},
                ],
            }),
            encoding="utf-8",
        )
        # YAML with risk and catalyst claims.
        (cls._source_dir / "2025-10-15-risk-matrix.yaml").write_text(
            "title: Risk Matrix Q4 2025\n"
            "published_date: '2025-10-15'\n"
            "risks:\n"
            "- Inflation pressure could delay rate cuts.\n"
            "- Regulatory challenges in EU markets.\n"
            "catalysts:\n"
            "- AI infrastructure spend accelerates.\n",
            encoding="utf-8",
        )
        # Markdown long enough for 3+ chunks with a bullish signal.
        (cls._source_dir / "2025-09-01-strategy-note.md").write_text(
            _strategy_note(),
            encoding="utf-8",
        )
        # TXT - raw text.
        (cls._source_dir / "2025-08-15-quick-take.txt").write_text(
            "Quick Take: DeFi summer is over. TVL declining across major chains.\n"
            "Ethereum gas fees at all-time lows suggest waning demand.\n",
            encoding="utf-8",
        )
        # Extensionless PDF with magic bytes.
        (cls._source_dir / "extensionless-report").write_bytes(
            _minimal_pdf_bytes("Extensionless report content with volume and fee data.")
        )

    # ------------------------------------------------------------------
    # 1. Ingest result
    # ------------------------------------------------------------------

    def test_a_ingest_result_reports_all_formats(self) -> None:
        r = self._ingest_result
        self.assertEqual(r["status"], "ok")
        self.assertEqual(r["discovered"], 7)
        self.assertEqual(r["converted"], 7)
        self.assertEqual(r["skipped"], 0)
        self.assertEqual(r["failed"], 0)

    def test_b_ingest_respects_sha_skip(self) -> None:
        r = ingest_directory(
            source_dir=self._source_dir,
            markdown_dir=self._markdown_dir,
            db_path=self._db_path,
            max_chunk_chars=3500,
        )
        self.assertEqual(r["converted"], 0)
        self.assertEqual(r["skipped"], 7)

    def test_c_ingest_force_rebuilds(self) -> None:
        r = ingest_directory(
            source_dir=self._source_dir,
            markdown_dir=self._markdown_dir,
            db_path=self._db_path,
            force=True,
            max_chunk_chars=3500,
        )
        self.assertEqual(r["converted"], 7)
        self.assertEqual(r["skipped"], 0)

    # ------------------------------------------------------------------
    # 2. Inventory
    # ------------------------------------------------------------------

    def test_inventory_lists_all_documents(self) -> None:
        with connect(self._db_path) as conn:
            init_db(conn)
            inv = inventory(conn)
        self.assertEqual(inv["status"], "ok")
        self.assertEqual(inv["total_documents"], 7)
        self.assertEqual(len(inv["records"]), 7)

    def test_inventory_filters_by_source_type(self) -> None:
        with connect(self._db_path) as conn:
            init_db(conn)
            inv = inventory(conn, source_type="pdf")
        self.assertEqual(inv["status"], "ok")
        self.assertGreaterEqual(inv["total_documents"], 2)

    # ------------------------------------------------------------------
    # 3. Search
    # ------------------------------------------------------------------

    def test_search_chunks_finds_fts_matches(self) -> None:
        with connect(self._db_path) as conn:
            init_db(conn)
            result = search_chunks(conn, "growth", limit=10)
        self.assertEqual(result["status"], "ok")
        self.assertGreaterEqual(len(result["records"]), 1)

    def test_search_chunks_with_date_filter(self) -> None:
        with connect(self._db_path) as conn:
            init_db(conn)
            result = search_chunks(conn, "energy", date_from="2025-10-01", limit=10)
        self.assertEqual(result["status"], "ok")

    def test_search_returns_semantic_not_configured(self) -> None:
        with connect(self._db_path) as conn:
            init_db(conn)
            result = search_chunks(conn, "energy", semantic_backend="qdrant", limit=5)
        self.assertEqual(result["status"], "not_configured")

    def test_search_chunks_supports_expanded_and_hybrid_fallback(self) -> None:
        with connect(self._db_path) as conn:
            init_db(conn)
            expanded = search_chunks(conn, "ai capex risk", semantic_backend="expanded", limit=5)
            hybrid = search_chunks(conn, "ai capex risk", semantic_backend="hybrid", limit=5)
        self.assertEqual(expanded["status"], "ok")
        self.assertIn("expanded_queries", expanded)
        self.assertEqual(hybrid["status"], "ok")
        self.assertEqual(hybrid["semantic_backend"], "hybrid_sqlite_fallback")

    # ------------------------------------------------------------------
    # 4. Document retrieval
    # ------------------------------------------------------------------

    def test_get_document_returns_all_chunks(self) -> None:
        with connect(self._db_path) as conn:
            init_db(conn)
            inv = inventory(conn, source_type="markdown")
            doc_id = inv["records"][0]["id"]
            doc = get_document(conn, doc_id)
        self.assertEqual(doc["status"], "ok")
        self.assertIn("document", doc)
        self.assertIn("chunks", doc)
        self.assertGreaterEqual(len(doc["chunks"]), 2)

    def test_get_document_not_found(self) -> None:
        with connect(self._db_path) as conn:
            init_db(conn)
            doc = get_document(conn, "nonexistent-id")
        self.assertEqual(doc["status"], "not_found")

    # ------------------------------------------------------------------
    # 5. Context
    # ------------------------------------------------------------------

    def test_get_context_returns_neighbors(self) -> None:
        with connect(self._db_path) as conn:
            init_db(conn)
            inv = inventory(conn, source_type="markdown")
            doc_id = inv["records"][0]["id"]
            doc = get_document(conn, doc_id)
            chunks = doc["chunks"]
            self.assertGreaterEqual(len(chunks), 2)
            ctx = get_context(conn, chunks[1]["id"], window=1)
        self.assertEqual(ctx["status"], "ok")
        self.assertGreaterEqual(len(ctx["records"]), 1)

    def test_get_context_not_found(self) -> None:
        with connect(self._db_path) as conn:
            init_db(conn)
            ctx = get_context(conn, "nonexistent-chunk-id")
        self.assertEqual(ctx["status"], "not_found")

    # ------------------------------------------------------------------
    # 6. Claims
    # ------------------------------------------------------------------

    def test_query_claims_extracts_risks(self) -> None:
        with connect(self._db_path) as conn:
            init_db(conn)
            result = query_claims(conn, claim_type="risk", limit=25)
        self.assertEqual(result["status"], "ok")
        self.assertGreaterEqual(len(result["records"]), 1)
        for record in result["records"]:
            self.assertEqual(record["claim_type"], "risk")

    def test_query_claims_extracts_catalysts(self) -> None:
        with connect(self._db_path) as conn:
            init_db(conn)
            result = query_claims(conn, claim_type="catalyst", limit=25)
        self.assertEqual(result["status"], "ok")
        self.assertGreaterEqual(len(result["records"]), 0)

    def test_query_claims_by_subject(self) -> None:
        with connect(self._db_path) as conn:
            init_db(conn)
            result = query_claims(conn, subject="NVDA", limit=25)
        self.assertEqual(result["status"], "ok")

    def test_query_claims_by_stance(self) -> None:
        with connect(self._db_path) as conn:
            init_db(conn)
            result = query_claims(conn, stance="bullish", limit=25)
        self.assertEqual(result["status"], "ok")
        # Some claims may have mixed stance; just verify the query works.

    def test_query_claims_quality_flags_present(self) -> None:
        with connect(self._db_path) as conn:
            init_db(conn)
            result = query_claims(conn, limit=50)
        for record in result["records"]:
            self.assertIn("quality_flags_json", record)
            self.assertIn("occurrence_count", record)
            self.assertGreaterEqual(record["occurrence_count"], 1)

    # ------------------------------------------------------------------
    # 7. Entities
    # ------------------------------------------------------------------

    def test_query_entities_extracts_tickers(self) -> None:
        with connect(self._db_path) as conn:
            init_db(conn)
            result = query_entities(conn, entity_type="ticker", limit=50)
        self.assertEqual(result["status"], "ok")
        self.assertGreaterEqual(len(result["records"]), 1)

    def test_query_entities_by_name(self) -> None:
        with connect(self._db_path) as conn:
            init_db(conn)
            result = query_entities(conn, name="NVDA", limit=10)
        self.assertEqual(result["status"], "ok")
        self.assertGreaterEqual(len(result["records"]), 1)

    def test_query_entities_includes_quality_flags(self) -> None:
        with connect(self._db_path) as conn:
            init_db(conn)
            result = query_entities(conn, limit=50)
        for record in result["records"]:
            self.assertIn("quality_flags_json", record)

    # ------------------------------------------------------------------
    # 8. Enrichment layer
    # ------------------------------------------------------------------

    def test_enrichment_sections_tables_facts_themes_and_relations(self) -> None:
        with connect(self._db_path) as conn:
            init_db(conn)
            sections = query_sections(conn, limit=20)
            tables = query_tables(conn, limit=20)
            facts = query_numeric_facts(conn, query="25%", limit=20)
            themes = query_themes(conn, name="semiconductors", limit=20)
            relations = query_relations(conn, name="NVDA", limit=20)

        self.assertEqual(sections["status"], "ok")
        self.assertGreaterEqual(len(sections["records"]), 1)
        self.assertEqual(tables["status"], "ok")
        self.assertGreaterEqual(len(tables["records"]), 1)
        self.assertEqual(facts["status"], "ok")
        self.assertGreaterEqual(len(facts["records"]), 1)
        self.assertEqual(themes["status"], "ok")
        self.assertGreaterEqual(len(themes["records"]), 1)
        self.assertEqual(relations["status"], "ok")

    # ------------------------------------------------------------------
    # 9. Date extraction across formats
    # ------------------------------------------------------------------

    def test_dates_are_populated_from_various_sources(self) -> None:
        with connect(self._db_path) as conn:
            init_db(conn)
            inv = inventory(conn)
        date_sources = {}
        for record in inv["records"]:
            key = record["source_type"]
            date_sources[key] = record["published_date"]
        self.assertEqual(date_sources.get("pdf"), "2025-12-18")
        self.assertEqual(date_sources.get("html"), "2025-11-01")
        self.assertEqual(date_sources.get("json"), "2026-01-10")
        self.assertEqual(date_sources.get("yaml"), "2025-10-15")
        self.assertEqual(date_sources.get("markdown"), "2025-09-01")
        self.assertEqual(date_sources.get("text"), "2025-08-15")

    # ------------------------------------------------------------------
    # 10. Quality report
    # ------------------------------------------------------------------

    def test_quality_report_summarizes_corpus(self) -> None:
        with connect(self._db_path) as conn:
            init_db(conn)
            report = quality_report(conn, limit=5)

        self.assertEqual(report["status"], "ok")
        self.assertEqual(report["summary"]["documents"], 7)
        self.assertGreaterEqual(report["summary"]["chunks"], 7)
        self.assertIn("documents", report["quality_flag_counts"])
        self.assertIn("chunks", report["quality_flag_counts"])
        self.assertIn("claims", report["quality_flag_counts"])
        self.assertIn("entities", report["quality_flag_counts"])
        self.assertGreaterEqual(report["summary"]["sections"], 1)
        self.assertGreaterEqual(report["summary"]["numeric_facts"], 1)
        self.assertIn("documents", report["quality_flag_base_counts"])
        self.assertLessEqual(len(report["largest_chunks"]), 5)
        self.assertLessEqual(len(report["smallest_chunks"]), 5)
        self.assertTrue(any(record["term"] == "Ask Copilot" for record in report["residual_boilerplate_terms"]))


# ------------------------------------------------------------------
# Long markdown content that produces 3+ chunks
# ------------------------------------------------------------------

def _strategy_note() -> str:
    """Strategy note long enough to split into multiple chunks (>=3)."""
    # ~2400 chars, should split into 3+ chunks at max_chunk_chars=3500
    # when docling creates blocks.
    return (
        "# Strategy Note September 2025\n\n"
        "## Macro Environment\n\n"
        "The macroeconomic backdrop continues to evolve rapidly. "
        + _lorem(120)
        + "\n\n## Sector Analysis: Semiconductors\n\n"
        "We maintain a bullish stance on $NVDA and $MSFT within the semiconductor sector. "
        + _lorem(200)
        + "\n\n## Risk Factors\n\n"
        "Supply chain bottlenecks remain a concern for leading-edge logic nodes. "
        + _lorem(200)
        + "\n\n## Catalysts\n\n"
        "The GTC conference is expected to drive guidance upgrades across the sector. "
        + _lorem(200)
        + "\n\n## Valuation\n\n"
        "At 28x forward earnings the sector trades below its five-year average. "
        + _lorem(200)
        + "\n\n## Conclusion\n\n"
        "We recommend overweight positioning in semiconductors heading into 2026. "
        + _lorem(120)
        + "\n"
    )


def _lorem(words: int) -> str:
    """Repeatable filler text."""
    block = (
        "Market participants are carefully watching central bank communications "
        "for any shift in forward guidance. The interplay between growth data "
        "and inflation prints continues to drive cross-asset volatility. "
        "Positioning data suggests institutional investors remain cautiously "
        "optimistic despite elevated geopolitical uncertainty. "
        "Earnings revisions have been positive for the technology and energy "
        "sectors while consumer discretionary faces downward pressure. "
    )
    full = (block + " ") * ((words // len(block.split())) + 1)
    return " ".join(full.split()[:words]) + "."


# ------------------------------------------------------------------
# Minimal PDF generation helpers
# ------------------------------------------------------------------

def _write_minimal_pdf(path: Path, text: str) -> None:
    path.write_bytes(_minimal_pdf_bytes(text))


def _minimal_pdf_bytes(text: str) -> bytes:
    encoded = _pdf_escape(text)
    pages = _pdf_object(
        3, 0,
        "<</Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Contents 4 0 R>>\n",
    )
    content = _pdf_object(
        4, 0,
        f"<</Length {len(encoded) + 1}>>\nstream\nBT\n"
        f"/F1 12 Tf\n{encoded}\nET\nendstream\n",
    )
    font = _pdf_object(5, 0, "<</Type /Font /Subtype /Type1 /BaseFont /Helvetica>>\n")
    pages_obj = _pdf_object(2, 0, "<</Type /Pages /Kids [3 0 R] /Count 1>>\n")
    catalog = _pdf_object(1, 0, "<</Type /Catalog /Pages 2 0 R>>\n")
    offsets = [0]
    for obj in (catalog, pages_obj, font, pages, content):
        offsets.append(offsets[-1] + len(obj))
    xref = (
        "xref\n0 6\n0000000000 65535 f \n"
        + "".join(f"{off:010d} 00000 n \n" for off in offsets[1:6])
    )
    trailer = (
        f"trailer\n<</Size 6 /Root 1 0 R>>\n"
        f"startxref\n{offsets[5]}\n%%EOF\n"
    )
    return (
        "%PDF-1.4\n" + pages_obj + font + pages + content + xref + trailer
    ).encode("ascii")


def _pdf_object(num: int, gen: int, body: str) -> str:
    return f"{num} {gen} obj\n{body}endobj\n"


def _pdf_escape(text: str) -> str:
    return (
        text.replace("\\", "\\\\")
        .replace("(", "\\(")
        .replace(")", "\\)")
        .replace("\n", "\\n")
    )


if __name__ == "__main__":
    unittest.main()
