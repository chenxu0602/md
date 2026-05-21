from __future__ import annotations

import unittest

from report_ingest.chunking import chunk_markdown


class ChunkMarkdownTests(unittest.TestCase):
    def test_preserves_lists_and_tables_as_boundaries(self) -> None:
        markdown = """# Report

## Page 1

Intro paragraph.

- first item has context
- second item stays with the first item

| A | B |
| --- | --- |
| 1 | 2 |
| 3 | 4 |

Final paragraph.
"""

        chunks = chunk_markdown(markdown, max_chars=90, overlap_chars=0)
        chunk_texts = [chunk.text for chunk in chunks]

        self.assertTrue(any("- first item" in text and "- second item" in text for text in chunk_texts))
        self.assertTrue(any("| A | B |" in text and "| 3 | 4 |" in text for text in chunk_texts))
        self.assertFalse(any("| A | B |" in text and "| 3 | 4 |" not in text for text in chunk_texts))

    def test_splits_oversized_table_on_rows_with_header(self) -> None:
        markdown = """# Report

| A | B |
| --- | --- |
| 1111111111 | 2222222222 |
| 3333333333 | 4444444444 |
| 5555555555 | 6666666666 |
"""

        chunks = chunk_markdown(markdown, max_chars=55, overlap_chars=0)

        self.assertGreater(len(chunks), 1)
        for chunk in chunks:
            self.assertIn("| A | B |", chunk.text)
            self.assertIn("| --- | --- |", chunk.text)
            self.assertEqual(chunk.content_type, "table")
            self.assertIn("oversized_semantic_block_split", chunk.quality_flags)


if __name__ == "__main__":
    unittest.main()
