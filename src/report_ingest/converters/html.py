from __future__ import annotations

import re
from collections.abc import Iterable
from typing import Any

from bs4 import BeautifulSoup, NavigableString, Tag

from report_ingest.models import ConvertedDocument, SourceFile
from report_ingest.utils import date_from_source, normalize_date, safe_read_text

from .common import title_from_path

BLOCK_TAGS = {
    "address",
    "article",
    "aside",
    "blockquote",
    "div",
    "figcaption",
    "figure",
    "footer",
    "header",
    "main",
    "nav",
    "p",
    "pre",
    "section",
}
SKIP_TAGS = {"script", "style", "noscript", "svg", "template"}


def convert_html(source: SourceFile) -> ConvertedDocument:
    html = safe_read_text(source.path)
    soup = BeautifulSoup(html, "html.parser")
    _remove_unwanted_nodes(soup)
    meta = _extract_meta(soup)
    root = _content_root(soup)

    title = (
        meta.get("og:title")
        or meta.get("twitter:title")
        or _title_text(soup)
        or title_from_path(source.path)
    )
    author = meta.get("author") or meta.get("article:author")
    published_date = (
        normalize_date(meta.get("article:published_time"))
        or normalize_date(meta.get("date"))
        or date_from_source(source.path, meta)
    )
    markdown = _normalize_markdown(_render_children(root)) if root else ""
    if not markdown:
        markdown = f"# {title}\n\n"

    return ConvertedDocument(
        source_path=source.path,
        source_type=source.source_type,
        source_sha256=source.sha256,
        markdown=markdown,
        title=title,
        author=author,
        publisher=meta.get("og:site_name"),
        published_date=published_date,
        metadata={
            "html_meta": meta,
            "html_extraction": {
                "method": "beautifulsoup_html_parser",
                "root": root.name if isinstance(root, Tag) else None,
            },
        },
        quality_flags=[] if markdown.strip() else ["html_no_extractable_text"],
    )


def _remove_unwanted_nodes(soup: BeautifulSoup) -> None:
    for node in soup.find_all(SKIP_TAGS):
        node.decompose()


def _extract_meta(soup: BeautifulSoup) -> dict[str, str]:
    meta: dict[str, str] = {}
    for tag in soup.find_all("meta"):
        key = tag.get("name") or tag.get("property")
        content = tag.get("content")
        if key and content:
            meta[str(key).strip().lower()] = str(content).strip()
    return meta


def _title_text(soup: BeautifulSoup) -> str | None:
    if soup.title and soup.title.string:
        title = " ".join(soup.title.string.split())
        return title or None
    return None


def _content_root(soup: BeautifulSoup) -> Tag | BeautifulSoup | None:
    return soup.find("article") or soup.find("main") or _root_near_first_heading(soup) or soup.body or soup


def _root_near_first_heading(soup: BeautifulSoup) -> Tag | None:
    heading = soup.find("h1")
    if not isinstance(heading, Tag):
        return None
    candidate: Tag | None = None
    node = heading
    for parent in heading.parents:
        if not isinstance(parent, Tag) or parent.name == "body":
            break
        text_len = len(parent.get_text(" ", strip=True))
        content_nodes = len(parent.find_all(["h1", "h2", "h3", "p", "table", "ul", "ol"]))
        if text_len >= 2_000 and content_nodes >= 5:
            candidate = parent
            break
        node = parent
    return candidate or node


def _render_children(node: Tag | BeautifulSoup) -> str:
    return "".join(_render_node(child) for child in node.children)


def _render_node(node: Any) -> str:
    if isinstance(node, NavigableString):
        return _clean_inline(str(node))
    if not isinstance(node, Tag):
        return ""

    name = node.name.lower()
    if name in SKIP_TAGS:
        return ""
    if name in {"h1", "h2", "h3", "h4", "h5", "h6"}:
        level = int(name[1])
        text = _inline_text(node)
        return f"\n\n{'#' * level} {text}\n\n" if text else ""
    if name == "br":
        return "\n"
    if name == "hr":
        return "\n\n---\n\n"
    if name == "p":
        text = _render_children(node).strip()
        return f"\n\n{text}\n\n" if text else ""
    if name == "blockquote":
        text = _normalize_markdown(_render_children(node))
        quoted = "\n".join(f"> {line}" if line else ">" for line in text.splitlines())
        return f"\n\n{quoted}\n\n" if quoted else ""
    if name in {"ul", "ol"}:
        return _render_list(node, ordered=name == "ol")
    if name == "li":
        text = _normalize_markdown(_render_children(node))
        return text
    if name == "a":
        text = _inline_text(node)
        href = node.get("href")
        if text and href and not str(href).startswith("#"):
            return f"[{text}]({href})"
        return text
    if name == "img":
        alt = _clean_inline(str(node.get("alt") or "image"))
        src = node.get("src")
        return f"![{alt}]({src})" if src else f"![{alt}]"
    if name == "table":
        return _render_table(node)
    if name == "pre":
        text = node.get_text("\n", strip=False).strip("\n")
        return f"\n\n```\n{text}\n```\n\n" if text else ""
    if name == "code":
        text = node.get_text("", strip=True)
        return f"`{text}`" if text else ""
    if name in {"strong", "b"}:
        text = _render_children(node).strip()
        return f"**{text}**" if text else ""
    if name in {"em", "i"}:
        text = _render_children(node).strip()
        return f"*{text}*" if text else ""
    if name in BLOCK_TAGS:
        text = _render_children(node)
        return f"\n\n{text}\n\n" if text.strip() else ""
    return _render_children(node)


def _render_list(node: Tag, ordered: bool) -> str:
    lines: list[str] = []
    index = 1
    for child in _direct_tag_children(node, "li"):
        text = _normalize_markdown(_render_node(child))
        if not text:
            continue
        marker = f"{index}." if ordered else "-"
        rendered_lines = text.splitlines()
        lines.append(f"{marker} {rendered_lines[0]}")
        lines.extend(f"  {line}" if line else "" for line in rendered_lines[1:])
        index += 1
    return "\n\n" + "\n".join(lines) + "\n\n" if lines else ""


def _render_table(table: Tag) -> str:
    rows: list[list[str]] = []
    for tr in table.find_all("tr"):
        cells = tr.find_all(["th", "td"], recursive=False)
        if cells:
            rows.append([_inline_text(cell) for cell in cells])
    if not rows:
        return ""
    width = max(len(row) for row in rows)
    padded = [row + [""] * (width - len(row)) for row in rows]
    header = [_escape_table_cell(cell) or f"Column {index + 1}" for index, cell in enumerate(padded[0])]
    body = [[_escape_table_cell(cell) for cell in row] for row in padded[1:]]
    markdown_rows = [header, ["---"] * width, *body]
    table_text = "\n".join("| " + " | ".join(row) + " |" for row in markdown_rows)
    return f"\n\n{table_text}\n\n"


def _direct_tag_children(node: Tag, name: str) -> Iterable[Tag]:
    for child in node.children:
        if isinstance(child, Tag) and child.name == name:
            yield child


def _inline_text(node: Tag) -> str:
    text = " ".join(node.get_text(" ", strip=True).split())
    return text


def _clean_inline(text: str) -> str:
    return re.sub(r"[ \t\r\f\v]+", " ", text)


def _normalize_markdown(markdown: str) -> str:
    markdown = re.sub(r"[ \t]+\n", "\n", markdown)
    markdown = re.sub(r"\n{3,}", "\n\n", markdown)
    lines = [line.rstrip() for line in markdown.splitlines()]
    return "\n".join(lines).strip()


def _escape_table_cell(text: str) -> str:
    return text.replace("|", "\\|")
