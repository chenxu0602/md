from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Literal

from .models import Chunk, ContentType

HEADING_RE = re.compile(r"^(?P<marks>#{1,6})\s+(?P<title>.+?)\s*$")
PAGE_RE = re.compile(r"^## Page (?P<page>\d+)\s*$")
LIST_ITEM_RE = re.compile(r"^\s*(?:[-*+]\s+|\d+[.)]\s+)")
TABLE_SEPARATOR_RE = re.compile(r"^\s*\|?\s*:?-{3,}:?\s*(?:\|\s*:?-{3,}:?\s*)+\|?\s*$")
FENCE_RE = re.compile(r"^\s*(```|~~~)")

BlockKind = Literal["heading", "paragraph", "list", "table", "code"]


@dataclass
class SemanticBlock:
    text: str
    kind: BlockKind
    section_path: list[str]
    page_start: int | None
    page_end: int | None
    content_type: ContentType = "text"
    quality_flags: list[str] = field(default_factory=list)


def chunk_markdown(
    markdown: str,
    max_chars: int = 3500,
    overlap_chars: int = 300,
    use_docling: bool = True,
) -> list[Chunk]:
    """Chunk Markdown without cutting through normal semantic boundaries.

    The primary path uses docling-core's HierarchicalChunker for item-level
    segmentation when available. The deterministic Markdown parser remains the
    fallback and also supplies page provenance that is not present in plain
    Markdown text.
    """

    source_blocks = _parse_markdown_blocks(markdown)
    content_blocks = [block for block in source_blocks if block.kind != "heading"]
    blocks = _docling_semantic_blocks(source_blocks) if use_docling else content_blocks
    if not blocks:
        blocks = content_blocks
    return _pack_blocks(blocks, max_chars=max_chars, overlap_chars=overlap_chars)


def estimate_tokens(text: str) -> int:
    words = re.findall(r"\S+", text)
    return max(1, int(len(words) * 1.33))


def _parse_markdown_blocks(markdown: str) -> list[SemanticBlock]:
    lines = markdown.splitlines()
    blocks: list[SemanticBlock] = []
    section_path: list[str] = []
    current_page: int | None = None
    i = 0

    while i < len(lines):
        line = lines[i]
        if not line.strip():
            i += 1
            continue

        heading = HEADING_RE.match(line)
        if heading:
            page = PAGE_RE.match(line)
            if page:
                current_page = int(page.group("page"))
            level = len(heading.group("marks"))
            title = heading.group("title").strip()
            section_path = section_path[: max(0, level - 1)] + [title]
            blocks.append(
                SemanticBlock(
                    text=line.strip(),
                    kind="heading",
                    section_path=section_path[:],
                    page_start=current_page,
                    page_end=current_page,
                )
            )
            i += 1
            continue

        if FENCE_RE.match(line):
            start_page = current_page
            fence = FENCE_RE.match(line).group(1)  # type: ignore[union-attr]
            collected = [line]
            i += 1
            while i < len(lines):
                collected.append(lines[i])
                if lines[i].strip().startswith(fence):
                    i += 1
                    break
                i += 1
            blocks.append(
                SemanticBlock(
                    text="\n".join(collected).strip(),
                    kind="code",
                    section_path=section_path[:],
                    page_start=start_page,
                    page_end=current_page,
                )
            )
            continue

        if _is_table_start(lines, i):
            start_page = current_page
            collected = [line]
            i += 1
            while i < len(lines) and _is_table_line(lines[i]):
                collected.append(lines[i])
                i += 1
            blocks.append(
                SemanticBlock(
                    text="\n".join(collected).strip(),
                    kind="table",
                    section_path=section_path[:],
                    page_start=start_page,
                    page_end=current_page,
                    content_type="table",
                )
            )
            continue

        if LIST_ITEM_RE.match(line):
            start_page = current_page
            collected = [line]
            i += 1
            while i < len(lines):
                next_line = lines[i]
                if not next_line.strip():
                    if i + 1 < len(lines) and _is_list_continuation(lines[i + 1]):
                        collected.append(next_line)
                        i += 1
                        continue
                    break
                if HEADING_RE.match(next_line) or _is_table_start(lines, i) or FENCE_RE.match(next_line):
                    break
                if _is_list_continuation(next_line):
                    collected.append(next_line)
                    i += 1
                    continue
                break
            blocks.append(
                SemanticBlock(
                    text="\n".join(collected).strip(),
                    kind="list",
                    section_path=section_path[:],
                    page_start=start_page,
                    page_end=current_page,
                )
            )
            continue

        start_page = current_page
        collected = [line]
        i += 1
        while i < len(lines):
            next_line = lines[i]
            if not next_line.strip():
                break
            if (
                HEADING_RE.match(next_line)
                or LIST_ITEM_RE.match(next_line)
                or _is_table_start(lines, i)
                or FENCE_RE.match(next_line)
            ):
                break
            collected.append(next_line)
            i += 1
        blocks.append(
            SemanticBlock(
                text="\n".join(collected).strip(),
                kind="paragraph",
                section_path=section_path[:],
                page_start=start_page,
                page_end=current_page,
            )
        )

    return blocks


def _docling_semantic_blocks(source_blocks: list[SemanticBlock]) -> list[SemanticBlock]:
    try:
        from docling_core.transforms.chunker import HierarchicalChunker
        from docling_core.types.doc import DocItemLabel, DoclingDocument
    except Exception:
        return []

    content_blocks = [block for block in source_blocks if block.kind != "heading"]
    if not content_blocks:
        return []

    try:
        doc = DoclingDocument(name="report")
        for block in source_blocks:
            if block.kind == "heading":
                heading = HEADING_RE.match(block.text)
                if heading:
                    doc.add_heading(
                        text=heading.group("title").strip(),
                        level=len(heading.group("marks")),
                    )
                continue
            if block.kind == "list":
                group = doc.add_list_group()
                for item in _split_list_items(block.text):
                    doc.add_list_item(
                        text=_strip_list_marker(item),
                        enumerated=_is_ordered_list_item(item),
                        parent=group,
                    )
                continue
            label = DocItemLabel.PARAGRAPH if block.kind == "paragraph" else DocItemLabel.TEXT
            doc.add_text(label=label, text=block.text)

        docling_chunks = list(HierarchicalChunker().chunk(doc))
    except Exception:
        return []

    blocks: list[SemanticBlock] = []
    cursor = 0
    for docling_chunk in docling_chunks:
        text = docling_chunk.text.strip()
        if not text:
            continue
        matched, cursor = _match_source_block(text, content_blocks, cursor)
        section_path = matched.section_path[:] if matched else list(docling_chunk.meta.headings or [])
        page_start = matched.page_start if matched else None
        page_end = matched.page_end if matched else None
        content_type = matched.content_type if matched else "text"
        kind = matched.kind if matched else "paragraph"
        blocks.append(
            SemanticBlock(
                text=matched.text if matched else text,
                kind=kind,
                section_path=section_path,
                page_start=page_start,
                page_end=page_end,
                content_type=content_type,
                quality_flags=matched.quality_flags[:] if matched else [],
            )
        )
    return blocks


def _pack_blocks(
    blocks: list[SemanticBlock],
    max_chars: int,
    overlap_chars: int,
) -> list[Chunk]:
    chunks: list[Chunk] = []
    buffer: list[SemanticBlock] = []

    def flush(apply_overlap: bool = True) -> None:
        nonlocal buffer
        if not buffer:
            return
        chunks.append(_build_chunk(buffer, len(chunks)))
        buffer = _overlap_blocks(buffer, overlap_chars) if apply_overlap else []

    for block in blocks:
        if len(block.text) > max_chars:
            flush(apply_overlap=False)
            for part in _split_oversized_block(block, max_chars):
                chunks.append(_build_chunk([part], len(chunks)))
            continue

        if buffer and _blocks_len([*buffer, block]) > max_chars:
            flush()
            if buffer and _blocks_len([*buffer, block]) > max_chars:
                buffer = []
        buffer.append(block)

    if buffer:
        chunks.append(_build_chunk(buffer, len(chunks)))

    for index, chunk in enumerate(chunks):
        chunk.chunk_index = index
    return chunks


def _build_chunk(blocks: list[SemanticBlock], index: int) -> Chunk:
    text = "\n\n".join(block.text for block in blocks).strip()
    content_types = {block.content_type for block in blocks}
    quality_flags: list[str] = []
    for block in blocks:
        quality_flags.extend(flag for flag in block.quality_flags if flag not in quality_flags)
    return Chunk(
        chunk_index=index,
        section_path=blocks[0].section_path[:],
        page_start=blocks[0].page_start,
        page_end=blocks[-1].page_end,
        content_type=content_types.pop() if len(content_types) == 1 else "text",
        text=text,
        token_count=estimate_tokens(text),
        quality_flags=quality_flags,
    )


def _split_oversized_block(block: SemanticBlock, max_chars: int) -> list[SemanticBlock]:
    if block.kind == "table":
        parts = _split_table(block.text, max_chars)
    elif block.kind == "list":
        parts = _split_on_list_items(block.text, max_chars)
    else:
        parts = _split_on_paragraphs_or_sentences(block.text, max_chars)

    return [
        SemanticBlock(
            text=part,
            kind=block.kind,
            section_path=block.section_path[:],
            page_start=block.page_start,
            page_end=block.page_end,
            content_type=block.content_type,
            quality_flags=[*block.quality_flags, "oversized_semantic_block_split"],
        )
        for part in parts
        if part.strip()
    ]


def _split_table(text: str, max_chars: int) -> list[str]:
    rows = text.splitlines()
    if len(rows) <= 2:
        return _split_on_paragraphs_or_sentences(text, max_chars)
    header = rows[:2] if TABLE_SEPARATOR_RE.match(rows[1]) else rows[:1]
    body = rows[len(header) :]
    parts: list[str] = []
    current = header[:]
    for row in body:
        candidate = "\n".join([*current, row])
        if len(candidate) > max_chars and len(current) > len(header):
            parts.append("\n".join(current))
            current = [*header, row]
        else:
            current.append(row)
    if current:
        parts.append("\n".join(current))
    return parts


def _split_on_list_items(text: str, max_chars: int) -> list[str]:
    items = _split_list_items(text)
    return _pack_text_units(items, max_chars=max_chars, separator="\n")


def _split_on_paragraphs_or_sentences(text: str, max_chars: int) -> list[str]:
    paragraphs = [part.strip() for part in re.split(r"\n\s*\n", text) if part.strip()]
    if len(paragraphs) > 1:
        return _pack_text_units(paragraphs, max_chars=max_chars, separator="\n\n")
    sentences = re.split(r"(?<=[.!?。！？])\s+", text)
    return _pack_text_units([part for part in sentences if part], max_chars=max_chars, separator=" ")


def _pack_text_units(units: list[str], max_chars: int, separator: str) -> list[str]:
    parts: list[str] = []
    current: list[str] = []
    for unit in units:
        if len(unit) > max_chars:
            if current:
                parts.append(separator.join(current))
                current = []
            parts.extend(_hard_split_text(unit, max_chars))
            continue
        candidate = separator.join([*current, unit]) if current else unit
        if len(candidate) > max_chars and current:
            parts.append(separator.join(current))
            current = [unit]
        else:
            current.append(unit)
    if current:
        parts.append(separator.join(current))
    return parts


def _hard_split_text(text: str, max_chars: int) -> list[str]:
    parts: list[str] = []
    start = 0
    while start < len(text):
        end = min(len(text), start + max_chars)
        if end < len(text):
            boundary = max(text.rfind(" ", start, end), text.rfind("\n", start, end))
            if boundary > start:
                end = boundary
        parts.append(text[start:end].strip())
        start = end
    return [part for part in parts if part]


def _blocks_len(blocks: list[SemanticBlock]) -> int:
    return sum(len(block.text) for block in blocks) + max(0, len(blocks) - 1) * 2


def _overlap_blocks(blocks: list[SemanticBlock], overlap_chars: int) -> list[SemanticBlock]:
    if overlap_chars <= 0:
        return []
    selected: list[SemanticBlock] = []
    total = 0
    for block in reversed(blocks):
        block_len = len(block.text) + (2 if selected else 0)
        if selected and total + block_len > overlap_chars:
            break
        if not selected and block_len > overlap_chars:
            break
        selected.append(block)
        total += block_len
    return list(reversed(selected))


def _is_table_start(lines: list[str], index: int) -> bool:
    return index + 1 < len(lines) and _is_table_line(lines[index]) and TABLE_SEPARATOR_RE.match(lines[index + 1]) is not None


def _is_table_line(line: str) -> bool:
    return "|" in line and bool(line.strip())


def _is_list_continuation(line: str) -> bool:
    return LIST_ITEM_RE.match(line) is not None or line.startswith((" ", "\t"))


def _split_list_items(text: str) -> list[str]:
    items: list[str] = []
    current: list[str] = []
    for line in text.splitlines():
        if LIST_ITEM_RE.match(line) and current:
            items.append("\n".join(current).strip())
            current = [line]
        else:
            current.append(line)
    if current:
        items.append("\n".join(current).strip())
    return [item for item in items if item]


def _strip_list_marker(item: str) -> str:
    return LIST_ITEM_RE.sub("", item, count=1).strip()


def _is_ordered_list_item(item: str) -> bool:
    return re.match(r"^\s*\d+[.)]\s+", item) is not None


def _match_source_block(
    text: str,
    source_blocks: list[SemanticBlock],
    cursor: int,
) -> tuple[SemanticBlock | None, int]:
    normalized = _normalize_for_match(text)
    for index in range(cursor, len(source_blocks)):
        if _normalize_for_match(source_blocks[index].text) == normalized:
            return source_blocks[index], index + 1
    if cursor < len(source_blocks):
        return source_blocks[cursor], cursor + 1
    return None, cursor


def _normalize_for_match(text: str) -> str:
    return re.sub(r"\s+", " ", text).strip()
