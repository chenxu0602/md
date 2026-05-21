from __future__ import annotations

import sqlite3
import tempfile
import unittest
from pathlib import Path

from report_ingest.models import Chunk, ConvertedDocument
from report_ingest.storage_sqlite import connect, document_exists, init_db, upsert_document


class StorageSqliteTests(unittest.TestCase):
    def test_documents_are_deduplicated_by_sha_even_when_path_changes(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            db_path = Path(tmpdir) / "reports.sqlite"
            first_path = Path(tmpdir) / "a" / "report.pdf"
            second_path = Path(tmpdir) / "b" / "report.pdf"
            first_path.parent.mkdir()
            second_path.parent.mkdir()
            first_path.write_text("same content", encoding="utf-8")
            second_path.write_text("same content", encoding="utf-8")

            conn = connect(db_path)
            init_db(conn)
            first_doc = _document(first_path)
            second_doc = _document(second_path)

            first_id = upsert_document(conn, first_doc, _chunks("first"), None)
            second_id = upsert_document(conn, second_doc, _chunks("second"), None)
            count = conn.execute("SELECT COUNT(*) AS count FROM documents").fetchone()["count"]
            source_path = conn.execute("SELECT source_path FROM documents WHERE id = ?", (first_id,)).fetchone()[
                "source_path"
            ]

            self.assertEqual(first_id, second_id)
            self.assertEqual(count, 1)
            self.assertEqual(source_path, str(first_path.resolve()))
            self.assertTrue(document_exists(conn, second_path, second_doc.source_sha256))
            conn.close()

    def test_unique_sha_index_prevents_manual_duplicates(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            conn = connect(Path(tmpdir) / "reports.sqlite")
            init_db(conn)
            doc = _document(Path(tmpdir) / "report.pdf")
            upsert_document(conn, doc, _chunks("first"), None)

            with self.assertRaises(sqlite3.IntegrityError):
                conn.execute(
                    """
                    INSERT INTO documents (
                        id, source_path, source_sha256, source_type,
                        metadata_json, quality_flags_json
                    ) VALUES (?, ?, ?, ?, ?, ?)
                    """,
                    ("duplicate-id", "/tmp/other.pdf", doc.source_sha256, "pdf", "{}", "[]"),
                )
            conn.close()


def _document(path: Path) -> ConvertedDocument:
    return ConvertedDocument(
        source_path=path,
        source_type="pdf",
        source_sha256="same-sha",
        markdown="# Report\n",
        title="Report",
    )


def _chunks(text: str) -> list[Chunk]:
    return [Chunk(chunk_index=0, section_path=["Report"], text=text)]


if __name__ == "__main__":
    unittest.main()
