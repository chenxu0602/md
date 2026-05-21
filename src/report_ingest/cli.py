from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from loguru import logger

from .ingest import ingest_directory
from .paths import DEFAULT_DB_PATH, DEFAULT_MARKDOWN_DIR, DEFAULT_SOURCE_DIR
from .storage_sqlite import (
    build_vector_index,
    connect,
    get_context,
    get_document,
    init_db,
    inventory,
    quality_report,
    query_claims,
    query_entities,
    query_numeric_facts,
    query_relations,
    query_sections,
    query_tables,
    query_themes,
    refresh_enrichment,
    search_chunks,
)


def main(argv: list[str] | None = None) -> None:
    _configure_logging()
    parser = build_parser()
    args = parser.parse_args(argv)
    if args.command == "ingest":
        result = ingest_directory(
            source_dir=args.source_dir,
            markdown_dir=args.markdown_dir,
            db_path=args.db,
            recursive=not args.no_recursive,
            force=args.force,
            max_chunk_chars=args.max_chunk_chars,
        )
    elif args.command == "inventory":
        with connect(args.db) as conn:
            init_db(conn)
            result = inventory(conn, source_type=args.source_type, limit=args.limit)
    elif args.command == "search":
        with connect(args.db) as conn:
            init_db(conn)
            result = search_chunks(
                conn,
                query=args.query,
                limit=args.limit,
                source_type=args.source_type,
                date_from=args.date_from,
                date_to=args.date_to,
                semantic_backend=args.semantic_backend,
                qdrant_path=args.qdrant_path,
                qdrant_collection=args.qdrant_collection,
            )
    elif args.command == "document":
        with connect(args.db) as conn:
            init_db(conn)
            result = get_document(conn, args.document_id)
    elif args.command == "context":
        with connect(args.db) as conn:
            init_db(conn)
            result = get_context(conn, args.chunk_id, window=args.window)
    elif args.command == "claims":
        with connect(args.db) as conn:
            init_db(conn)
            result = query_claims(
                conn,
                subject=args.subject,
                claim_type=args.claim_type,
                stance=args.stance,
                date_from=args.date_from,
                date_to=args.date_to,
                limit=args.limit,
            )
    elif args.command == "entities":
        with connect(args.db) as conn:
            init_db(conn)
            result = query_entities(conn, name=args.name, entity_type=args.entity_type, limit=args.limit)
    elif args.command == "quality":
        with connect(args.db) as conn:
            init_db(conn)
            result = quality_report(conn, limit=args.limit)
    elif args.command == "enrich":
        with connect(args.db) as conn:
            init_db(conn)
            result = refresh_enrichment(conn, document_id=args.document_id)
    elif args.command == "sections":
        with connect(args.db) as conn:
            init_db(conn)
            result = query_sections(conn, role=args.role, limit=args.limit)
    elif args.command == "tables":
        with connect(args.db) as conn:
            init_db(conn)
            result = query_tables(conn, document_id=args.document_id, limit=args.limit)
    elif args.command == "facts":
        with connect(args.db) as conn:
            init_db(conn)
            result = query_numeric_facts(conn, metric_hint=args.metric_hint, query=args.query, limit=args.limit)
    elif args.command == "relations":
        with connect(args.db) as conn:
            init_db(conn)
            result = query_relations(conn, name=args.name, relation_type=args.relation_type, limit=args.limit)
    elif args.command == "themes":
        with connect(args.db) as conn:
            init_db(conn)
            result = query_themes(conn, name=args.name, limit=args.limit)
    elif args.command == "index-vectors":
        with connect(args.db) as conn:
            init_db(conn)
            result = build_vector_index(
                conn,
                qdrant_path=args.qdrant_path,
                qdrant_collection=args.qdrant_collection,
                limit=args.limit,
            )
    else:
        parser.error("missing command")
        return
    print(json.dumps(result, ensure_ascii=False, indent=2))


def bulk_main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(
        description="Backward-compatible PDF folder ingestion command.",
    )
    parser.add_argument("--concurrency", type=int, default=1, help="Ignored; ingestion is local and sequential.")
    parser.add_argument("--input-folder-name", type=str, default="PDFs")
    parser.add_argument("--output-folder-name", type=str, default="MDs")
    args, passthrough = parser.parse_known_args(argv)
    main(
        [
            "ingest",
            "--source-dir",
            args.input_folder_name,
            "--markdown-dir",
            args.output_folder_name,
            *passthrough,
        ]
    )


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Ingest investment research reports into Markdown and SQLite.",
    )
    subparsers = parser.add_subparsers(dest="command", required=True)

    ingest = subparsers.add_parser("ingest", help="Convert source reports and write SQLite chunks.")
    ingest.add_argument("--source-dir", type=Path, default=DEFAULT_SOURCE_DIR)
    ingest.add_argument("--markdown-dir", type=Path, default=DEFAULT_MARKDOWN_DIR)
    ingest.add_argument("--db", type=Path, default=DEFAULT_DB_PATH)
    ingest.add_argument("--force", action="store_true", help="Re-ingest documents even if sha256 already exists.")
    ingest.add_argument("--no-recursive", action="store_true", help="Only scan direct children of source-dir.")
    ingest.add_argument("--max-chunk-chars", type=int, default=3500)

    inventory_parser = subparsers.add_parser("inventory", help="List ingested documents.")
    _add_db_arg(inventory_parser)
    inventory_parser.add_argument("--source-type", type=str, default=None)
    inventory_parser.add_argument("--limit", type=int, default=50)

    search = subparsers.add_parser("search", help="Search report chunks.")
    _add_db_arg(search)
    search.add_argument("query", type=str)
    search.add_argument("--limit", type=int, default=10)
    search.add_argument("--source-type", type=str, default=None)
    search.add_argument("--date-from", type=str, default=None)
    search.add_argument("--date-to", type=str, default=None)
    search.add_argument(
        "--semantic-backend",
        type=str,
        default="sqlite",
        choices=["sqlite", "fts", "lexical", "expanded", "rerank", "hybrid", "qdrant"],
        help="Retrieval backend. hybrid merges expanded SQLite recall with optional Qdrant vectors.",
    )
    search.add_argument("--qdrant-path", type=str, default=None)
    search.add_argument("--qdrant-collection", type=str, default="research_report_chunks")

    document = subparsers.add_parser("document", help="Return one document and all chunks.")
    _add_db_arg(document)
    document.add_argument("document_id", type=str)

    context = subparsers.add_parser("context", help="Return neighboring chunks around a chunk id.")
    _add_db_arg(context)
    context.add_argument("chunk_id", type=str)
    context.add_argument("--window", type=int, default=2)

    claims = subparsers.add_parser("claims", help="Query extracted claims, risks, catalysts, and metrics.")
    _add_db_arg(claims)
    claims.add_argument("--subject", type=str, default=None)
    claims.add_argument("--claim-type", type=str, default=None, choices=["risk", "catalyst", "metric", "thesis"])
    claims.add_argument("--stance", type=str, default=None, choices=["bullish", "bearish", "mixed"])
    claims.add_argument("--date-from", type=str, default=None)
    claims.add_argument("--date-to", type=str, default=None)
    claims.add_argument("--limit", type=int, default=25)

    entities = subparsers.add_parser("entities", help="Query extracted entities.")
    _add_db_arg(entities)
    entities.add_argument("--name", type=str, default=None)
    entities.add_argument("--entity-type", type=str, default=None, choices=["ticker", "organization"])
    entities.add_argument("--limit", type=int, default=50)

    quality = subparsers.add_parser("quality", help="Summarize extraction and corpus quality signals.")
    _add_db_arg(quality)
    quality.add_argument("--limit", type=int, default=20)

    enrich = subparsers.add_parser("enrich", help="Backfill sections, tables, facts, themes, and relations.")
    _add_db_arg(enrich)
    enrich.add_argument("--document-id", type=str, default=None)

    sections = subparsers.add_parser("sections", help="Query inferred report sections.")
    _add_db_arg(sections)
    sections.add_argument("--role", type=str, default=None)
    sections.add_argument("--limit", type=int, default=50)

    tables = subparsers.add_parser("tables", help="Query extracted Markdown table blocks.")
    _add_db_arg(tables)
    tables.add_argument("--document-id", type=str, default=None)
    tables.add_argument("--limit", type=int, default=25)

    facts = subparsers.add_parser("facts", help="Query numeric facts extracted from chunks.")
    _add_db_arg(facts)
    facts.add_argument("--metric-hint", type=str, default=None)
    facts.add_argument("--query", type=str, default=None)
    facts.add_argument("--limit", type=int, default=50)

    relations = subparsers.add_parser("relations", help="Query lightweight evidence graph relations.")
    _add_db_arg(relations)
    relations.add_argument("--name", type=str, default=None)
    relations.add_argument("--relation-type", type=str, default=None)
    relations.add_argument("--limit", type=int, default=50)

    themes = subparsers.add_parser("themes", help="Query inferred investment themes.")
    _add_db_arg(themes)
    themes.add_argument("--name", type=str, default=None)
    themes.add_argument("--limit", type=int, default=50)

    vectors = subparsers.add_parser("index-vectors", help="Build optional Qdrant vector index for chunks.")
    _add_db_arg(vectors)
    vectors.add_argument("--qdrant-path", type=str, default=None)
    vectors.add_argument("--qdrant-collection", type=str, default="research_report_chunks")
    vectors.add_argument("--limit", type=int, default=None)
    return parser


def _add_db_arg(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--db", type=Path, default=DEFAULT_DB_PATH)


def _configure_logging() -> None:
    logger.remove()
    logger.add(sys.stderr, level="INFO", format="{time:YYYY-MM-DD HH:mm:ss} | {level} | {message}")


if __name__ == "__main__":
    main()
