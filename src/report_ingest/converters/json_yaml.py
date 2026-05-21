from __future__ import annotations

import json
from typing import Any

from report_ingest.models import ConvertedDocument, SourceFile
from report_ingest.utils import date_from_source, normalize_date, safe_read_text

from .common import title_from_path


def convert_json(source: SourceFile) -> ConvertedDocument:
    payload = json.loads(safe_read_text(source.path))
    return _convert_mapping_payload(source, payload, "json_payload")


def convert_yaml(source: SourceFile) -> ConvertedDocument:
    try:
        import yaml
    except ImportError as exc:
        raise RuntimeError("YAML support requires PyYAML. Install project dependencies first.") from exc
    payload = yaml.safe_load(safe_read_text(source.path))
    return _convert_mapping_payload(source, payload, "yaml_payload")


def _convert_mapping_payload(
    source: SourceFile,
    payload: Any,
    metadata_key: str,
) -> ConvertedDocument:
    metadata = payload if isinstance(payload, dict) else {}
    title = _first_str(metadata, "title", "name", "headline") or title_from_path(source.path)
    author = _first_str(metadata, "author", "analyst", "byline")
    publisher = _first_str(metadata, "publisher", "source", "firm")
    published_date = normalize_date(_first_str(metadata, "published_date", "date", "created_at")) or date_from_source(
        source.path
    )
    as_of_date = _first_str(metadata, "as_of_date", "data_as_of")
    markdown = _payload_to_markdown(payload, title)
    return ConvertedDocument(
        source_path=source.path,
        source_type=source.source_type,
        source_sha256=source.sha256,
        markdown=markdown,
        title=title,
        author=author,
        publisher=publisher,
        published_date=published_date,
        as_of_date=as_of_date,
        metadata={metadata_key: payload},
    )


def _first_str(mapping: dict[str, Any], *keys: str) -> str | None:
    for key in keys:
        value = mapping.get(key)
        if value is not None and not isinstance(value, (dict, list)):
            return str(value)
    return None


def _payload_to_markdown(payload: Any, title: str) -> str:
    lines = [f"# {title}", ""]
    _append_value(lines, payload, level=2)
    return "\n".join(lines).strip() + "\n"


def _append_value(lines: list[str], value: Any, level: int) -> None:
    if isinstance(value, dict):
        for key, item in value.items():
            if isinstance(item, (dict, list)):
                lines.extend(["", f"{'#' * min(level, 6)} {key}"])
                _append_value(lines, item, level + 1)
            else:
                lines.append(f"- **{key}:** {item}")
    elif isinstance(value, list):
        for item in value:
            if isinstance(item, (dict, list)):
                lines.append("")
                _append_value(lines, item, level)
            else:
                lines.append(f"- {item}")
    else:
        lines.append(str(value))
