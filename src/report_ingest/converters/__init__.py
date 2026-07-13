from __future__ import annotations

from report_ingest.models import ConvertedDocument, SourceFile

from .html import convert_html
from .json_yaml import convert_json, convert_yaml
from .markdown import convert_markdown, convert_text
from .docling_pdf import convert_pdf


def convert_source(source: SourceFile) -> ConvertedDocument:
    converters = {
        "pdf": convert_pdf,
        "html": convert_html,
        "json": convert_json,
        "yaml": convert_yaml,
        "markdown": convert_markdown,
        "text": convert_text,
    }
    return converters[source.source_type](source)
