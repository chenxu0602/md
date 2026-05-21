from __future__ import annotations

import unittest

from report_ingest.normalize import clean_markdown


class NormalizeTests(unittest.TestCase):
    def test_removes_messari_navigation_and_footer_boilerplate(self) -> None:
        markdown = """
Home
Research
Upgrade
Ask Copilot
Listen 16 mins
05/12/2025, 08:43
https://messari.io/report/hyperliquid-stablecoin-wars
2/11

Hyperliquid has one of the most dynamic stablecoin environments in all of crypto.
Throughout 2025, the HyperEVM stablecoin supply shifted across venues.

Read more
Mentioned in this report
Access enterprise-grade research reports and real-time updates on hundreds of assets and protocols.
All content was produced independently by the author(s) and does not necessarily reflect the opinions of Messari, Inc.
You should conduct your own research, and consult an independent advisor before making any investment decisions.
hold any investment, loan, commodity, or security, or to undertake any investment or trading strategy.
This report should not be construed as an offer to sell or the solicitation of an offer to buy.
this report. Please see our Terms of Service for more information.
consent of Messari®.

| Ask Copilot Upgrade | Column 2 |
| --- | --- |
| Home Research Datasets NEW Copilot Signals News Intel Fundraising Watchlists Screener API | Back to Research Reports |
"""

        cleaned, flags = clean_markdown(markdown)

        self.assertIn("Hyperliquid has one of the most dynamic stablecoin environments", cleaned)
        self.assertNotIn("Ask Copilot", cleaned)
        self.assertNotIn("messari.io/report", cleaned)
        self.assertNotIn("Read more", cleaned)
        self.assertNotIn("does not necessarily reflect", cleaned)
        self.assertNotIn("hold any investment", cleaned)
        self.assertNotIn("Terms of Service", cleaned)
        self.assertNotIn("consent of Messari", cleaned)
        self.assertNotIn("Ask Copilot", cleaned)
        self.assertNotIn("Back to Research Reports", cleaned)
        self.assertTrue(any(flag.startswith("removed_boilerplate_lines:") for flag in flags))
        self.assertTrue(any(flag.startswith("removed_legal_footer_lines:") for flag in flags))


if __name__ == "__main__":
    unittest.main()
