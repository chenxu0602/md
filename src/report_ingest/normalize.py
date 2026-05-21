from __future__ import annotations

import re

LLM_ARTIFACT_PATTERNS = [
    re.compile(r"^\s*There are no visible tables or graphs.*$", re.IGNORECASE),
    re.compile(r"^\s*Below is the extracted raw information.*$", re.IGNORECASE),
    re.compile(r"^\s*Here is the extracted text in markdown format:?\s*$", re.IGNORECASE),
]
LEGAL_PATTERNS = [
    re.compile(r".*for informational purposes only.*", re.IGNORECASE),
    re.compile(r".*should not be considered investment advice.*", re.IGNORECASE),
    re.compile(r".*recommendation to buy, sell, or hold.*", re.IGNORECASE),
    re.compile(r".*past performance is not indicative of future results.*", re.IGNORECASE),
    re.compile(r".*forecasts are inherently limited.*", re.IGNORECASE),
    re.compile(r".*does not necessarily reflect the opinions of messari.*", re.IGNORECASE),
    re.compile(r".*you should conduct your own research.*", re.IGNORECASE),
    re.compile(r".*nothing contained in this report is a recommendation.*", re.IGNORECASE),
    re.compile(r".*hold any investment, loan, commodity.*", re.IGNORECASE),
    re.compile(r".*this report should not be construed as an offer.*", re.IGNORECASE),
    re.compile(r".*messari does not guarantee.*", re.IGNORECASE),
    re.compile(r".*please see our terms of service.*", re.IGNORECASE),
    re.compile(r".*no part of this report may be.*", re.IGNORECASE),
    re.compile(r".*consent of messari.*", re.IGNORECASE),
    re.compile(r".*all rights reserved.*", re.IGNORECASE),
    re.compile(r".*no part of this material may be reproduced.*", re.IGNORECASE),
]
HEADER_FOOTER_PATTERNS = [
    re.compile(r"^\s*©.*$", re.IGNORECASE),
    re.compile(r"^\s*ARK Big Ideas 2026(?::.*)?\s*$", re.IGNORECASE),
    re.compile(r"^\s*2026 Global Data Center Outlook\s*$", re.IGNORECASE),
    re.compile(r"^\s*jll\.com\s*$", re.IGNORECASE),
    re.compile(r"^\s*FOR INFORMATIONAL PURPOSES ONLY\s*$", re.IGNORECASE),
]
BOILERPLATE_PATTERNS = [
    re.compile(r"^\s*https://messari\.io/report/.*$", re.IGNORECASE),
    re.compile(r"^\s*\d{1,2}/\d{1,2}/\d{4},\s*\d{1,2}:\d{2}\s*$"),
    re.compile(r"^\s*\d+\s*/\s*\d+\s*$"),
    re.compile(r"^\s*(Home|Research|Datasets|Copilot|Signals|News|Intel|Fundraising|Watchlists|Screener|API)\s*$", re.IGNORECASE),
    re.compile(r"^\s*(Upgrade|Ask Copilot|NEW|More|Manage AlertsShare|Share|Search)\s*$", re.IGNORECASE),
    re.compile(r"^\s*Search \.\.\.Search or jump to \.\.\./?\s*$", re.IGNORECASE),
    re.compile(r"^\s*Listen\s+\d+\s+mins?\s*$", re.IGNORECASE),
    re.compile(r"^\s*(Read more|Mentioned in this report|LEARN MORE)\s*$", re.IGNORECASE),
    re.compile(r"^\s*Access enterprise-grade research reports.*$", re.IGNORECASE),
    re.compile(r"^\s*Let us know what you loved about the report.*$", re.IGNORECASE),
    re.compile(r"^\s*All responses are subject to our Privacy Policy.*$", re.IGNORECASE),
]
SOURCE_NOTE_RE = re.compile(r"^\s*(Source|Note):\s+.*$", re.IGNORECASE)


def clean_markdown(markdown: str) -> tuple[str, list[str]]:
    flags: list[str] = []
    cleaned_lines: list[str] = []
    removed_llm_lines = 0
    removed_legal_lines = 0
    removed_source_note_lines = 0
    removed_boilerplate_lines = 0
    removed_fragment_lines = 0
    empty_table_rows = 0
    previous_removed_boilerplate = False

    for line in markdown.replace("\r\n", "\n").replace("\r", "\n").split("\n"):
        stripped = line.strip()
        if previous_removed_boilerplate and _is_markdown_table_separator(line):
            removed_boilerplate_lines += 1
            previous_removed_boilerplate = False
            continue
        previous_removed_boilerplate = False
        if any(pattern.match(line) for pattern in LLM_ARTIFACT_PATTERNS):
            removed_llm_lines += 1
            continue
        if any(pattern.match(line) for pattern in LEGAL_PATTERNS):
            removed_legal_lines += 1
            continue
        if any(pattern.match(line) for pattern in HEADER_FOOTER_PATTERNS):
            removed_legal_lines += 1
            continue
        if any(pattern.match(line) for pattern in BOILERPLATE_PATTERNS):
            removed_boilerplate_lines += 1
            previous_removed_boilerplate = True
            continue
        if _is_boilerplate_table_row(line):
            removed_boilerplate_lines += 1
            previous_removed_boilerplate = True
            continue
        if SOURCE_NOTE_RE.match(line):
            removed_source_note_lines += 1
            continue
        if _is_chart_fragment(stripped):
            removed_fragment_lines += 1
            continue
        if _is_empty_markdown_table_row(line):
            empty_table_rows += 1
            continue
        cleaned_lines.append(line.rstrip())

    cleaned = "\n".join(cleaned_lines)
    cleaned = re.sub(r"\n{4,}", "\n\n\n", cleaned).strip() + "\n"

    if removed_llm_lines:
        flags.append(f"removed_llm_artifact_lines:{removed_llm_lines}")
    if removed_legal_lines:
        flags.append(f"removed_legal_footer_lines:{removed_legal_lines}")
    if removed_source_note_lines:
        flags.append(f"removed_source_note_lines:{removed_source_note_lines}")
    if removed_boilerplate_lines:
        flags.append(f"removed_boilerplate_lines:{removed_boilerplate_lines}")
    if removed_fragment_lines:
        flags.append(f"removed_chart_fragment_lines:{removed_fragment_lines}")
    if empty_table_rows:
        flags.append(f"removed_empty_table_rows:{empty_table_rows}")
    if len(cleaned.strip()) < 200:
        flags.append("low_text_volume")
    return cleaned, flags


def _is_empty_markdown_table_row(line: str) -> bool:
    stripped = line.strip()
    if not stripped.startswith("|") or not stripped.endswith("|"):
        return False
    cells = [cell.strip() for cell in stripped.strip("|").split("|")]
    if len(cells) < 2:
        return False
    if all(set(cell) <= {"-", ":"} and cell for cell in cells):
        return False
    return all(cell == "" for cell in cells)


def _is_markdown_table_separator(line: str) -> bool:
    stripped = line.strip()
    if not stripped.startswith("|") or not stripped.endswith("|"):
        return False
    cells = [cell.strip() for cell in stripped.strip("|").split("|")]
    return len(cells) >= 2 and all(set(cell) <= {"-", ":"} and cell for cell in cells)


def _is_boilerplate_table_row(line: str) -> bool:
    stripped = line.strip()
    if not stripped.startswith("|") or not stripped.endswith("|"):
        return False
    normalized = re.sub(r"\s+", " ", stripped).lower()
    return any(
        phrase in normalized
        for phrase in (
            "ask copilot",
            "contact sales",
            "home research",
            "back to research reports",
            "datasets copilot signals news",
            "fundraising watchlists screener api",
        )
    )


def _is_chart_fragment(stripped: str) -> bool:
    if not stripped:
        return False
    if stripped.startswith("#"):
        return False
    if re.fullmatch(r"\d{1,3}", stripped):
        return True
    if re.fullmatch(r"[$€£¥]?\d+(?:\.\d+)?%?", stripped):
        return True
    if re.fullmatch(r"\d{4}[A-Z]?", stripped):
        return False
    if len(stripped) <= 3 and not stripped.isalpha():
        return True
    return False
