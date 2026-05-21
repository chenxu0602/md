from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Literal

SourceType = Literal["pdf", "html", "json", "yaml", "markdown", "text"]
ContentType = Literal["text", "table", "figure", "metadata"]


@dataclass(frozen=True)
class SourceFile:
    path: Path
    source_type: SourceType
    sha256: str


@dataclass
class ConvertedDocument:
    source_path: Path
    source_type: SourceType
    source_sha256: str
    markdown: str
    title: str | None = None
    author: str | None = None
    publisher: str | None = None
    published_date: str | None = None
    as_of_date: str | None = None
    page_count: int | None = None
    metadata: dict[str, Any] = field(default_factory=dict)
    quality_flags: list[str] = field(default_factory=list)


@dataclass
class Chunk:
    chunk_index: int
    section_path: list[str]
    text: str
    content_type: ContentType = "text"
    page_start: int | None = None
    page_end: int | None = None
    token_count: int | None = None
    quality_flags: list[str] = field(default_factory=list)
