from __future__ import annotations

import hashlib
import json
import re
from datetime import date
from pathlib import Path
from typing import Any

from .models import SourceFile, SourceType

PDF_MAGIC = b"%PDF"
FULL_DATE_RE = re.compile(r"(?P<year>20\d{2})[-_./](?P<month>\d{1,2})[-_./](?P<day>\d{1,2})")
COMPACT_DATE_RE = re.compile(r"(?P<year>20\d{2})(?P<month>\d{2})(?P<day>\d{2})")
PDF_DATE_RE = re.compile(r"D:(?P<year>\d{4})(?P<month>\d{2})?(?P<day>\d{2})?")
YEAR_RE = re.compile(r"(?<!\d)(?P<year>20[0-4]\d)(?!\d)")
SHORT_YEAR_PREFIX_RE = re.compile(r"^(?P<year>\d{2})(?:[-_\s]|$)")


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def stable_id(*parts: str) -> str:
    payload = "\x1f".join(parts)
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()[:24]


def infer_source_type(path: Path) -> SourceType | None:
    suffix = path.suffix.lower()
    if suffix == ".pdf":
        return "pdf"
    if suffix in {".html", ".htm"}:
        return "html"
    if suffix == ".json":
        return "json"
    if suffix in {".yml", ".yaml"}:
        return "yaml"
    if suffix in {".md", ".markdown"}:
        return "markdown"
    if suffix in {".txt", ".text"}:
        return "text"

    try:
        sample = path.read_bytes()[:512]
    except OSError:
        return None
    if sample.startswith(PDF_MAGIC):
        return "pdf"
    stripped = sample.lstrip().lower()
    if stripped.startswith(b"<!doctype html") or stripped.startswith(b"<html"):
        return "html"
    return None


def discover_sources(source_dir: Path, recursive: bool = True) -> list[SourceFile]:
    pattern = "**/*" if recursive else "*"
    sources: list[SourceFile] = []
    for path in sorted(source_dir.glob(pattern)):
        if not path.is_file():
            continue
        if _is_browser_asset_sidecar(path):
            continue
        source_type = infer_source_type(path)
        if source_type is None:
            continue
        sources.append(SourceFile(path=path, source_type=source_type, sha256=sha256_file(path)))
    return sources


def _is_browser_asset_sidecar(path: Path) -> bool:
    return any(part.endswith("_files") for part in path.parts)


def date_from_name(path: Path) -> str | None:
    return _exact_date_from_name(path) or _year_date_from_name(path)


def _exact_date_from_name(path: Path) -> str | None:
    name = path.name
    for regex in (FULL_DATE_RE, COMPACT_DATE_RE):
        match = regex.search(name)
        if match:
            return _date_from_parts(match.group("year"), match.group("month"), match.group("day"))
    return None


def _year_date_from_name(path: Path) -> str | None:
    name = path.name
    short_year = SHORT_YEAR_PREFIX_RE.search(name)
    if short_year:
        year = int(short_year.group("year"))
        if 20 <= year <= 49:
            return f"20{year:02d}-01-01"

    year_match = YEAR_RE.search(name)
    if year_match:
        return f"{year_match.group('year')}-01-01"
    return None


def date_from_source(
    path: Path,
    metadata: dict[str, Any] | None = None,
    use_mtime: bool = True,
) -> str | None:
    return (
        _exact_date_from_name(path)
        or date_from_metadata(metadata or {})
        or _year_date_from_name(path)
        or (date_from_mtime(path) if use_mtime else None)
    )


def date_from_metadata(metadata: dict[str, Any]) -> str | None:
    for key in (
        "published_date",
        "published",
        "date",
        "created_at",
        "article:published_time",
        "creationDate",
        "created",
        "modDate",
        "modified",
    ):
        value = metadata.get(key)
        normalized = normalize_date(value)
        if normalized:
            return normalized
    return None


def date_from_mtime(path: Path) -> str | None:
    try:
        return date.fromtimestamp(path.stat().st_mtime).isoformat()
    except OSError:
        return None


def normalize_date(value: Any) -> str | None:
    if value is None:
        return None
    text = str(value).strip()
    if not text:
        return None

    pdf_match = PDF_DATE_RE.search(text)
    if pdf_match:
        return _date_from_parts(
            pdf_match.group("year"),
            pdf_match.group("month") or "1",
            pdf_match.group("day") or "1",
        )

    for regex in (FULL_DATE_RE, COMPACT_DATE_RE):
        match = regex.search(text)
        if match:
            return _date_from_parts(match.group("year"), match.group("month"), match.group("day"))

    year_match = YEAR_RE.fullmatch(text)
    if year_match:
        return f"{year_match.group('year')}-01-01"
    return None


def _date_from_parts(year: str, month: str, day: str) -> str | None:
    try:
        return date(int(year), int(month), int(day)).isoformat()
    except ValueError:
        return None


def json_dumps(value: Any) -> str:
    return json.dumps(value, ensure_ascii=False, sort_keys=True, default=str)


def safe_read_text(path: Path) -> str:
    return path.read_text(encoding="utf-8", errors="replace")


def slug_filename(path: Path) -> str:
    if path.suffix:
        return path.stem
    return path.name
