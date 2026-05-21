from __future__ import annotations

from pathlib import Path
from typing import Any

from loguru import logger

from .chunking import chunk_markdown
from .converters import convert_source
from .frontmatter import render_frontmatter
from .models import ConvertedDocument, SourceFile
from .normalize import clean_markdown
from .storage_sqlite import connect, document_exists, init_db, upsert_document
from .utils import discover_sources, slug_filename


def ingest_directory(
    source_dir: Path,
    markdown_dir: Path,
    db_path: Path,
    recursive: bool = True,
    force: bool = False,
    max_chunk_chars: int = 3500,
) -> dict[str, Any]:
    sources = discover_sources(source_dir, recursive=recursive)
    conn = connect(db_path)
    init_db(conn)

    converted = 0
    skipped = 0
    failed = 0
    failures: list[dict[str, str]] = []

    for source in sources:
        if not force and document_exists(conn, source.path, source.sha256):
            skipped += 1
            continue
        try:
            result = ingest_source(
                source=source,
                markdown_dir=markdown_dir,
                conn=conn,
                force=force,
                max_chunk_chars=max_chunk_chars,
            )
            converted += 1
            logger.info(f"Ingested {source.path} -> {result['document_id']}")
        except Exception as exc:  # noqa: BLE001 - ingestion should continue across files.
            failed += 1
            failures.append({"source_path": str(source.path), "error": str(exc)})
            logger.exception(f"Failed to ingest {source.path}: {exc}")

    conn.close()
    return {
        "status": "ok" if failed == 0 else "partial",
        "source_dir": str(source_dir),
        "db_path": str(db_path),
        "discovered": len(sources),
        "converted": converted,
        "skipped": skipped,
        "failed": failed,
        "failures": failures,
    }


def ingest_source(
    source: SourceFile,
    markdown_dir: Path,
    conn,
    force: bool = False,
    max_chunk_chars: int = 3500,
) -> dict[str, Any]:
    document = convert_source(source)
    clean_text, clean_flags = clean_markdown(document.markdown)
    document.markdown = clean_text
    document.quality_flags.extend(clean_flags)

    markdown_path = write_markdown(document, markdown_dir)
    chunks = chunk_markdown(document.markdown, max_chars=max_chunk_chars)
    document_id = upsert_document(conn, document, chunks, markdown_path, force=force)
    return {"document_id": document_id, "markdown_path": str(markdown_path), "chunks": len(chunks)}


def write_markdown(document: ConvertedDocument, markdown_dir: Path) -> Path:
    markdown_dir.mkdir(parents=True, exist_ok=True)
    output_path = markdown_dir / f"{slug_filename(document.source_path)}.md"
    metadata = {
        "title": document.title,
        "source_path": str(document.source_path),
        "source_type": document.source_type,
        "source_sha256": document.source_sha256,
        "author": document.author,
        "publisher": document.publisher,
        "published_date": document.published_date,
        "as_of_date": document.as_of_date,
        "page_count": document.page_count,
        "quality_flags": document.quality_flags,
    }
    output_path.write_text(render_frontmatter(metadata) + document.markdown, encoding="utf-8")
    return output_path
