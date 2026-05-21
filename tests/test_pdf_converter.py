from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

import pymupdf

from report_ingest.converters.pdf import convert_pdf
from report_ingest.models import SourceFile
from report_ingest.utils import sha256_file


class PdfConverterTests(unittest.TestCase):
    def test_infers_headings_from_font_size(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            pdf_path = Path(tmpdir) / "sample-report.pdf"
            doc = pymupdf.open()
            page = doc.new_page(width=400, height=300)
            page.insert_text((50, 60), "Main Report Title", fontsize=24, fontname="helv")
            page.insert_text((50, 110), "Important Section", fontsize=16, fontname="helv")
            page.insert_text((50, 150), "This is normal body text for the report.", fontsize=10, fontname="helv")
            doc.save(pdf_path)
            doc.close()

            converted = convert_pdf(SourceFile(pdf_path, "pdf", sha256_file(pdf_path)))

        self.assertIn("### Main Report Title", converted.markdown)
        self.assertIn("#### Important Section", converted.markdown)
        self.assertIn("This is normal body text for the report.", converted.markdown)
        self.assertIn("pdf_structured_extraction", converted.quality_flags)
        self.assertEqual(converted.metadata["pdf_extraction"]["method"], "pymupdf_dict")


if __name__ == "__main__":
    unittest.main()
