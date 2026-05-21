from __future__ import annotations

import re

from report_ingest.models import ConvertedDocument, SourceFile
from report_ingest.utils import date_from_source, safe_read_text

from .common import title_from_path

TITLE_RE = re.compile(r"^#\s+(.+?)\s*$", re.MULTILINE)


def convert_markdown(source: SourceFile) -> ConvertedDocument:
    markdown = safe_read_text(source.path)
    match = TITLE_RE.search(markdown)
    title = match.group(1).strip() if match else title_from_path(source.path)
    return ConvertedDocument(
        source_path=source.path,
        source_type=source.source_type,
        source_sha256=source.sha256,
        markdown=markdown,
        title=title,
        published_date=date_from_source(source.path),
    )


def convert_text(source: SourceFile) -> ConvertedDocument:
    text = safe_read_text(source.path).strip()
    title = title_from_path(source.path)
    return ConvertedDocument(
        source_path=source.path,
        source_type=source.source_type,
        source_sha256=source.sha256,
        markdown=f"# {title}\n\n{text}\n",
        title=title,
        published_date=date_from_source(source.path),
    )
