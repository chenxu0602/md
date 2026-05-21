from __future__ import annotations

import unittest

from report_ingest.frontmatter import render_frontmatter


class FrontmatterTests(unittest.TestCase):
    def test_lists_render_as_yaml_block_sequences(self) -> None:
        frontmatter = render_frontmatter(
            {
                "title": "Report",
                "quality_flags": ["pdf_structured_extraction", "pdf_figures_indexed:5"],
                "page_count": 3,
            }
        )

        self.assertIn('title: "Report"', frontmatter)
        self.assertIn("quality_flags:\n  - \"pdf_structured_extraction\"\n  - \"pdf_figures_indexed:5\"", frontmatter)
        self.assertIn("page_count: 3", frontmatter)


if __name__ == "__main__":
    unittest.main()
