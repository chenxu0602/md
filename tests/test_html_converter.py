from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from report_ingest.converters.html import convert_html
from report_ingest.models import SourceFile
from report_ingest.utils import sha256_file


class HtmlConverterTests(unittest.TestCase):
    def test_converts_nested_html_with_metadata_and_table(self) -> None:
        html = """<!doctype html>
<html>
  <head>
    <title>Fallback Title</title>
    <meta property="og:title" content="Structured Report">
    <meta name="author" content="Analyst">
    <meta property="article:published_time" content="2025-12-18T11:00:00.000Z">
  </head>
  <body>
    <script>ignored()</script>
    <article>
      <h1>Thesis</h1>
      <p>AI <strong>capex</strong> risk with <a href="https://example.com">source</a>.</p>
      <ul><li>First item</li><li>Second <em>item</em></li></ul>
      <table><tr><th>Ticker</th><th>Risk</th></tr><tr><td>NVDA</td><td>Power</td></tr></table>
    </article>
  </body>
</html>
"""
        with tempfile.TemporaryDirectory() as tmpdir:
            path = Path(tmpdir) / "report.html"
            path.write_text(html, encoding="utf-8")
            converted = convert_html(SourceFile(path, "html", sha256_file(path)))

        self.assertEqual(converted.title, "Structured Report")
        self.assertEqual(converted.author, "Analyst")
        self.assertEqual(converted.published_date, "2025-12-18")
        self.assertIn("# Thesis", converted.markdown)
        self.assertIn("**capex**", converted.markdown)
        self.assertIn("[source](https://example.com)", converted.markdown)
        self.assertIn("- First item", converted.markdown)
        self.assertIn("| Ticker | Risk |", converted.markdown)
        self.assertNotIn("ignored()", converted.markdown)


if __name__ == "__main__":
    unittest.main()
