from __future__ import annotations

import re
from contextlib import redirect_stderr, redirect_stdout
from dataclasses import dataclass
from io import StringIO
from typing import Any, Literal

import pymupdf

from report_ingest.models import ConvertedDocument, SourceFile
from report_ingest.utils import date_from_source

from .common import title_from_path

ElementKind = Literal["text", "table", "figure"]


@dataclass
class PageElement:
    kind: ElementKind
    text: str
    bbox: tuple[float, float, float, float]
    font_size: float = 0.0
    is_bold: bool = False
    order: float = 0.0


def convert_pdf(source: SourceFile) -> ConvertedDocument:
    pages: list[str] = []
    metadata: dict[str, str] = {}
    quality_flags: list[str] = ["pdf_structured_extraction"]
    extraction_stats = {
        "text_blocks": 0,
        "tables": 0,
        "figures": 0,
        "pages_with_tables": 0,
        "pages_with_figures": 0,
    }

    with pymupdf.open(source.path) as doc:
        page_count = doc.page_count
        metadata = {key: value for key, value in (doc.metadata or {}).items() if value}
        body_font_size = _infer_body_font_size(doc)

        for page_number, page in enumerate(doc, start=1):
            page_markdown, page_stats = _convert_page(page, page_number, body_font_size)
            if page_markdown.strip():
                pages.append(f"## Page {page_number}\n\n{page_markdown}")
            for key in extraction_stats:
                extraction_stats[key] += page_stats[key]

    if extraction_stats["tables"]:
        quality_flags.append(f"pdf_tables_extracted:{extraction_stats['tables']}")
    if extraction_stats["figures"]:
        quality_flags.append(f"pdf_figures_indexed:{extraction_stats['figures']}")

    title = metadata.get("title") or title_from_path(source.path)
    author = metadata.get("author")
    markdown = "\n\n".join(pages).strip()
    if not markdown:
        markdown = f"# {title}\n\n"
        quality_flags.append("pdf_no_extractable_text")

    return ConvertedDocument(
        source_path=source.path,
        source_type=source.source_type,
        source_sha256=source.sha256,
        markdown=markdown,
        title=title,
        author=author,
        published_date=date_from_source(source.path, metadata),
        page_count=page_count,
        metadata={
            "pdf_metadata": metadata,
            "pdf_extraction": {
                "method": "pymupdf_dict",
                "body_font_size": body_font_size,
                **extraction_stats,
            },
        },
        quality_flags=quality_flags,
    )


def _convert_page(page: pymupdf.Page, page_number: int, body_font_size: float) -> tuple[str, dict[str, int]]:
    tables = _extract_tables(page)
    table_bboxes = [element.bbox for element in tables]
    text_elements = _extract_text_elements(page, body_font_size, table_bboxes)
    figure_elements = _extract_figure_elements(page, page_number)
    elements = [*text_elements, *tables, *figure_elements]
    elements.sort(key=lambda element: element.order)

    parts: list[str] = []
    for element in elements:
        if element.kind == "text":
            parts.append(_format_text_element(element, body_font_size))
        else:
            parts.append(element.text)

    stats = {
        "text_blocks": len(text_elements),
        "tables": len(tables),
        "figures": len(figure_elements),
        "pages_with_tables": 1 if tables else 0,
        "pages_with_figures": 1 if figure_elements else 0,
    }
    return "\n\n".join(part for part in parts if part.strip()).strip(), stats


def _infer_body_font_size(doc: pymupdf.Document) -> float:
    weighted_sizes: list[tuple[float, int]] = []
    for page in doc:
        for block in _text_dict(page).get("blocks", []):
            if block.get("type") != 0:
                continue
            for line in block.get("lines", []):
                for span in line.get("spans", []):
                    text = span.get("text", "").strip()
                    if text:
                        weighted_sizes.append((round(float(span.get("size", 0.0)), 1), len(text)))
    return _weighted_median(weighted_sizes) if weighted_sizes else 10.0


def _extract_text_elements(
    page: pymupdf.Page,
    body_font_size: float,
    table_bboxes: list[tuple[float, float, float, float]],
) -> list[PageElement]:
    elements: list[PageElement] = []
    for block_index, block in enumerate(_text_dict(page).get("blocks", [])):
        if block.get("type") != 0:
            continue
        bbox = _as_bbox(block.get("bbox"))
        if any(_overlap_ratio(bbox, table_bbox) > 0.55 for table_bbox in table_bboxes):
            continue
        lines: list[str] = []
        spans_for_size: list[tuple[float, int]] = []
        is_bold = False
        for line in block.get("lines", []):
            line_text = "".join(span.get("text", "") for span in line.get("spans", [])).strip()
            if not line_text:
                continue
            lines.append(line_text)
            for span in line.get("spans", []):
                span_text = span.get("text", "").strip()
                if not span_text:
                    continue
                spans_for_size.append((float(span.get("size", body_font_size)), len(span_text)))
                is_bold = is_bold or _span_is_bold(span)
        text = "\n".join(lines).strip()
        if text:
            elements.append(
                PageElement(
                    kind="text",
                    text=text,
                    bbox=bbox,
                    font_size=_weighted_median(spans_for_size) if spans_for_size else body_font_size,
                    is_bold=is_bold,
                    order=float(block_index),
                )
            )
    return elements


def _extract_tables(page: pymupdf.Page) -> list[PageElement]:
    if not hasattr(page, "find_tables"):
        return []

    elements: list[PageElement] = []
    try:
        with redirect_stdout(StringIO()), redirect_stderr(StringIO()):
            tables = page.find_tables().tables
    except Exception:
        return []

    for table_index, table in enumerate(tables):
        rows = _normalize_table_rows(table.extract())
        if not _is_meaningful_table(rows):
            continue
        markdown = _table_to_markdown(rows)
        if markdown:
            elements.append(
                PageElement(
                    kind="table",
                    text=markdown,
                    bbox=_as_bbox(table.bbox),
                    order=10_000.0 + table_index,
                )
            )
    return elements


def _extract_figure_elements(page: pymupdf.Page, page_number: int) -> list[PageElement]:
    elements: list[PageElement] = []
    page_area = float(page.rect.width * page.rect.height) or 1.0
    figure_index = 0
    for block_index, block in enumerate(_text_dict(page).get("blocks", [])):
        if block.get("type") != 1:
            continue
        bbox = _as_bbox(block.get("bbox"))
        area = _bbox_area(bbox)
        if area / page_area < 0.01:
            continue
        figure_index += 1
        width = int(block.get("width") or max(0, bbox[2] - bbox[0]))
        height = int(block.get("height") or max(0, bbox[3] - bbox[1]))
        ext = block.get("ext") or "image"
        elements.append(
            PageElement(
                kind="figure",
                text=(
                    f"**Figure:** embedded {ext} image on page {page_number} "
                    f"(image {figure_index}, {width}x{height}px)."
                ),
                bbox=bbox,
                order=float(block_index),
            )
        )
    return elements


def _format_text_element(element: PageElement, body_font_size: float) -> str:
    if _is_heading(element, body_font_size):
        return f"{_heading_prefix(element, body_font_size)} {element.text}"
    return element.text


def _is_heading(element: PageElement, body_font_size: float) -> bool:
    text = " ".join(element.text.split())
    if not _looks_like_heading_text(text):
        return False
    if element.font_size >= body_font_size * 1.25:
        return True
    return element.is_bold and element.font_size >= body_font_size * 1.05


def _heading_prefix(element: PageElement, body_font_size: float) -> str:
    ratio = element.font_size / max(body_font_size, 1.0)
    if ratio >= 2.0:
        return "###"
    if ratio >= 1.5:
        return "####"
    return "#####"


def _looks_like_heading_text(text: str) -> bool:
    if len(text) < 3 or len(text) > 160:
        return False
    if text.startswith(("•", "-", "|")):
        return False
    alpha_count = sum(char.isalpha() for char in text)
    digit_count = sum(char.isdigit() for char in text)
    if alpha_count < 3:
        return False
    if digit_count > alpha_count:
        return False
    if text.count(".") > 2 and len(text.split()) > 8:
        return False
    if len(text.split()) > 18 and text.endswith((".", ":", ";")):
        return False
    return True


def _text_dict(page: pymupdf.Page) -> dict[str, Any]:
    try:
        return page.get_text("dict", sort=False)
    except TypeError:
        return page.get_text("dict")


def _span_is_bold(span: dict[str, Any]) -> bool:
    font = str(span.get("font") or "").lower()
    flags = int(span.get("flags") or 0)
    return "bold" in font or "semibold" in font or bool(flags & 16)


def _weighted_median(values: list[tuple[float, int]]) -> float:
    if not values:
        return 0.0
    total = sum(max(weight, 1) for _, weight in values)
    midpoint = total / 2
    cumulative = 0
    for value, weight in sorted(values, key=lambda item: item[0]):
        cumulative += max(weight, 1)
        if cumulative >= midpoint:
            return value
    return values[-1][0]


def _normalize_table_rows(rows: list[list[Any]]) -> list[list[str]]:
    normalized: list[list[str]] = []
    width = max((len(row) for row in rows), default=0)
    for row in rows:
        normalized.append([_clean_cell(row[index] if index < len(row) else "") for index in range(width)])
    return normalized


def _clean_cell(value: Any) -> str:
    text = "" if value is None else str(value)
    return re.sub(r"\s+", " ", text).strip()


def _is_meaningful_table(rows: list[list[str]]) -> bool:
    if not rows or len(rows) < 2:
        return False
    width = max((len(row) for row in rows), default=0)
    non_empty = sum(1 for row in rows for cell in row if cell)
    return width >= 2 and non_empty >= 4


def _table_to_markdown(rows: list[list[str]]) -> str:
    if not rows:
        return ""
    width = max(len(row) for row in rows)
    padded = [row + [""] * (width - len(row)) for row in rows]
    header = [_escape_table_cell(cell) or f"Column {index + 1}" for index, cell in enumerate(padded[0])]
    separator = ["---"] * width
    body = [[_escape_table_cell(cell) for cell in row] for row in padded[1:]]
    markdown_rows = [header, separator, *body]
    return "\n".join("| " + " | ".join(row) + " |" for row in markdown_rows)


def _escape_table_cell(text: str) -> str:
    return text.replace("|", "\\|")


def _as_bbox(value: Any) -> tuple[float, float, float, float]:
    if not value:
        return (0.0, 0.0, 0.0, 0.0)
    return tuple(float(part) for part in value[:4])  # type: ignore[index, return-value]


def _bbox_area(bbox: tuple[float, float, float, float]) -> float:
    return max(0.0, bbox[2] - bbox[0]) * max(0.0, bbox[3] - bbox[1])


def _overlap_ratio(
    a: tuple[float, float, float, float],
    b: tuple[float, float, float, float],
) -> float:
    x0 = max(a[0], b[0])
    y0 = max(a[1], b[1])
    x1 = min(a[2], b[2])
    y1 = min(a[3], b[3])
    intersection = _bbox_area((x0, y0, x1, y1))
    return intersection / max(_bbox_area(a), 1.0)
