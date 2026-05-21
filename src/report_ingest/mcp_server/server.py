from __future__ import annotations

import os
from pathlib import Path
from typing import Any

from mcp.server.fastmcp import FastMCP

from report_ingest.paths import DEFAULT_DB_PATH
from report_ingest.storage_sqlite import (
    connect,
    get_context,
    get_document,
    init_db,
    inventory,
    query_claims,
    query_entities,
    query_numeric_facts,
    query_relations,
    query_sections,
    query_tables,
    query_themes,
    search_chunks,
)

mcp = FastMCP("research-reports")


def _db_path(path: str | None = None) -> Path:
    if path:
        return Path(path).expanduser().resolve()
    env_path = os.getenv("REPORT_INGEST_DB")
    if env_path:
        return Path(env_path).expanduser().resolve()
    return DEFAULT_DB_PATH


@mcp.tool()
def get_report_inventory(
    db_path: str | None = None,
    source_type: str | None = None,
    limit: int = 50,
) -> dict[str, Any]:
    """List documents available in the local research report store."""
    with connect(_db_path(db_path)) as conn:
        init_db(conn)
        return inventory(conn, source_type=source_type, limit=limit)


@mcp.tool()
def search_report_chunks(
    query: str,
    db_path: str | None = None,
    source_type: str | None = None,
    date_from: str | None = None,
    date_to: str | None = None,
    semantic_backend: str = "sqlite",
    qdrant_path: str | None = None,
    qdrant_collection: str = "research_report_chunks",
    limit: int = 10,
) -> dict[str, Any]:
    """Search analyst report chunks and return cited evidence."""
    with connect(_db_path(db_path)) as conn:
        init_db(conn)
        return search_chunks(
            conn,
            query=query,
            limit=limit,
            source_type=source_type,
            date_from=date_from,
            date_to=date_to,
            semantic_backend=semantic_backend,
            qdrant_path=qdrant_path,
            qdrant_collection=qdrant_collection,
        )


@mcp.tool()
def get_report_document(
    document_id: str,
    db_path: str | None = None,
) -> dict[str, Any]:
    """Return one ingested report document and all of its chunks."""
    with connect(_db_path(db_path)) as conn:
        init_db(conn)
        return get_document(conn, document_id=document_id)


@mcp.tool()
def get_report_context(
    chunk_id: str,
    db_path: str | None = None,
    window: int = 2,
) -> dict[str, Any]:
    """Return neighboring chunks around a matched evidence chunk."""
    with connect(_db_path(db_path)) as conn:
        init_db(conn)
        return get_context(conn, chunk_id=chunk_id, window=window)


@mcp.tool()
def find_report_claims(
    db_path: str | None = None,
    subject: str | None = None,
    claim_type: str | None = None,
    stance: str | None = None,
    date_from: str | None = None,
    date_to: str | None = None,
    limit: int = 25,
) -> dict[str, Any]:
    """Return extracted investment claims with document and chunk provenance."""
    with connect(_db_path(db_path)) as conn:
        init_db(conn)
        return query_claims(
            conn,
            subject=subject,
            claim_type=claim_type,
            stance=stance,
            date_from=date_from,
            date_to=date_to,
            limit=limit,
        )


@mcp.tool()
def find_report_risks(
    db_path: str | None = None,
    subject: str | None = None,
    date_from: str | None = None,
    date_to: str | None = None,
    limit: int = 25,
) -> dict[str, Any]:
    """Return extracted risk claims from analyst reports."""
    with connect(_db_path(db_path)) as conn:
        init_db(conn)
        return query_claims(
            conn,
            subject=subject,
            claim_type="risk",
            date_from=date_from,
            date_to=date_to,
            limit=limit,
        )


@mcp.tool()
def find_report_catalysts(
    db_path: str | None = None,
    subject: str | None = None,
    date_from: str | None = None,
    date_to: str | None = None,
    limit: int = 25,
) -> dict[str, Any]:
    """Return extracted catalyst claims from analyst reports."""
    with connect(_db_path(db_path)) as conn:
        init_db(conn)
        return query_claims(
            conn,
            subject=subject,
            claim_type="catalyst",
            date_from=date_from,
            date_to=date_to,
            limit=limit,
        )


@mcp.tool()
def get_report_entities(
    db_path: str | None = None,
    name: str | None = None,
    entity_type: str | None = None,
    limit: int = 50,
) -> dict[str, Any]:
    """List extracted report entities such as tickers and organizations."""
    with connect(_db_path(db_path)) as conn:
        init_db(conn)
        return query_entities(conn, name=name, entity_type=entity_type, limit=limit)


@mcp.tool()
def get_report_sections(
    db_path: str | None = None,
    role: str | None = None,
    limit: int = 50,
) -> dict[str, Any]:
    """List inferred report sections such as summary, risk, catalyst, valuation, and disclosure."""
    with connect(_db_path(db_path)) as conn:
        init_db(conn)
        return query_sections(conn, role=role, limit=limit)


@mcp.tool()
def get_report_tables(
    db_path: str | None = None,
    document_id: str | None = None,
    limit: int = 25,
) -> dict[str, Any]:
    """Return extracted Markdown table blocks with row/column and numeric-cell counts."""
    with connect(_db_path(db_path)) as conn:
        init_db(conn)
        return query_tables(conn, document_id=document_id, limit=limit)


@mcp.tool()
def find_report_numeric_facts(
    db_path: str | None = None,
    metric_hint: str | None = None,
    query: str | None = None,
    limit: int = 50,
) -> dict[str, Any]:
    """Return numeric facts such as percentages, multiples, price targets, revenue, EPS, and capex values."""
    with connect(_db_path(db_path)) as conn:
        init_db(conn)
        return query_numeric_facts(conn, metric_hint=metric_hint, query=query, limit=limit)


@mcp.tool()
def find_report_relations(
    db_path: str | None = None,
    name: str | None = None,
    relation_type: str | None = None,
    limit: int = 50,
) -> dict[str, Any]:
    """Return lightweight evidence-graph relations derived from claims, entities, and themes."""
    with connect(_db_path(db_path)) as conn:
        init_db(conn)
        return query_relations(conn, name=name, relation_type=relation_type, limit=limit)


@mcp.tool()
def get_report_themes(
    db_path: str | None = None,
    name: str | None = None,
    limit: int = 50,
) -> dict[str, Any]:
    """List inferred investment themes and their document/chunk coverage."""
    with connect(_db_path(db_path)) as conn:
        init_db(conn)
        return query_themes(conn, name=name, limit=limit)


def main() -> None:
    mcp.run()


if __name__ == "__main__":
    main()
