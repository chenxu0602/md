from __future__ import annotations

import json
import re
import sqlite3
from collections.abc import Iterable
from pathlib import Path
from typing import Any

from .enrichment import match_themes, numeric_facts, relation_type_for_claim, section_role, table_summary
from .extraction import ExtractedClaim, ExtractedEntity, extract_claims, extract_entities
from .models import Chunk, ConvertedDocument
from .retrieval import expand_query, reciprocal_rank_merge, rerank_records
from .utils import json_dumps, stable_id
from .vector_index import DEFAULT_COLLECTION, build_qdrant_index, search_qdrant

SCHEMA = """
PRAGMA journal_mode=WAL;

CREATE TABLE IF NOT EXISTS documents (
    id TEXT PRIMARY KEY,
    source_path TEXT NOT NULL,
    source_sha256 TEXT NOT NULL,
    source_type TEXT NOT NULL,
    title TEXT,
    author TEXT,
    publisher TEXT,
    published_date TEXT,
    as_of_date TEXT,
    page_count INTEGER,
    metadata_json TEXT NOT NULL DEFAULT '{}',
    quality_flags_json TEXT NOT NULL DEFAULT '[]',
    markdown_path TEXT,
    ingested_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX IF NOT EXISTS idx_documents_dates
ON documents(published_date, as_of_date);

CREATE TABLE IF NOT EXISTS chunks (
    id TEXT PRIMARY KEY,
    document_id TEXT NOT NULL,
    chunk_index INTEGER NOT NULL,
    section_path_json TEXT NOT NULL DEFAULT '[]',
    page_start INTEGER,
    page_end INTEGER,
    content_type TEXT NOT NULL DEFAULT 'text',
    text TEXT NOT NULL,
    token_count INTEGER,
    quality_flags_json TEXT NOT NULL DEFAULT '[]',
    FOREIGN KEY(document_id) REFERENCES documents(id) ON DELETE CASCADE
);

CREATE UNIQUE INDEX IF NOT EXISTS idx_chunks_doc_index
ON chunks(document_id, chunk_index);

CREATE TABLE IF NOT EXISTS entities (
    id TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    normalized_name TEXT NOT NULL,
    entity_type TEXT NOT NULL DEFAULT 'unknown',
    quality_flags_json TEXT NOT NULL DEFAULT '[]'
);

CREATE UNIQUE INDEX IF NOT EXISTS idx_entities_normalized_type
ON entities(normalized_name, entity_type);

CREATE TABLE IF NOT EXISTS chunk_entities (
    chunk_id TEXT NOT NULL,
    entity_id TEXT NOT NULL,
    confidence REAL NOT NULL DEFAULT 1.0,
    quality_flags_json TEXT NOT NULL DEFAULT '[]',
    PRIMARY KEY(chunk_id, entity_id),
    FOREIGN KEY(chunk_id) REFERENCES chunks(id) ON DELETE CASCADE,
    FOREIGN KEY(entity_id) REFERENCES entities(id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS claims (
    id TEXT PRIMARY KEY,
    document_id TEXT NOT NULL,
    chunk_id TEXT,
    claim_type TEXT,
    subject TEXT,
    claim_text TEXT NOT NULL,
    stance TEXT,
    horizon TEXT,
    as_of_date TEXT,
    confidence REAL,
    quality_flags_json TEXT NOT NULL DEFAULT '[]',
    occurrence_count INTEGER NOT NULL DEFAULT 1,
    FOREIGN KEY(document_id) REFERENCES documents(id) ON DELETE CASCADE,
    FOREIGN KEY(chunk_id) REFERENCES chunks(id) ON DELETE SET NULL
);

CREATE INDEX IF NOT EXISTS idx_claims_type_subject
ON claims(claim_type, subject);

CREATE INDEX IF NOT EXISTS idx_claims_as_of_date
ON claims(as_of_date);

CREATE TABLE IF NOT EXISTS sections (
    id TEXT PRIMARY KEY,
    document_id TEXT NOT NULL,
    section_path_json TEXT NOT NULL,
    section_role TEXT NOT NULL DEFAULT 'body',
    page_start INTEGER,
    page_end INTEGER,
    chunk_count INTEGER NOT NULL DEFAULT 0,
    FOREIGN KEY(document_id) REFERENCES documents(id) ON DELETE CASCADE
);

CREATE INDEX IF NOT EXISTS idx_sections_role
ON sections(section_role);

CREATE TABLE IF NOT EXISTS tables (
    id TEXT PRIMARY KEY,
    document_id TEXT NOT NULL,
    chunk_id TEXT NOT NULL,
    row_count INTEGER,
    column_count INTEGER,
    numeric_cell_count INTEGER,
    markdown TEXT NOT NULL,
    FOREIGN KEY(document_id) REFERENCES documents(id) ON DELETE CASCADE,
    FOREIGN KEY(chunk_id) REFERENCES chunks(id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS numeric_facts (
    id TEXT PRIMARY KEY,
    document_id TEXT NOT NULL,
    chunk_id TEXT NOT NULL,
    value_text TEXT NOT NULL,
    unit TEXT,
    metric_hint TEXT,
    context TEXT NOT NULL,
    FOREIGN KEY(document_id) REFERENCES documents(id) ON DELETE CASCADE,
    FOREIGN KEY(chunk_id) REFERENCES chunks(id) ON DELETE CASCADE
);

CREATE INDEX IF NOT EXISTS idx_numeric_facts_metric
ON numeric_facts(metric_hint);

CREATE TABLE IF NOT EXISTS themes (
    id TEXT PRIMARY KEY,
    name TEXT NOT NULL UNIQUE
);

CREATE TABLE IF NOT EXISTS chunk_themes (
    chunk_id TEXT NOT NULL,
    theme_id TEXT NOT NULL,
    confidence REAL NOT NULL DEFAULT 0.65,
    PRIMARY KEY(chunk_id, theme_id),
    FOREIGN KEY(chunk_id) REFERENCES chunks(id) ON DELETE CASCADE,
    FOREIGN KEY(theme_id) REFERENCES themes(id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS relations (
    id TEXT PRIMARY KEY,
    document_id TEXT NOT NULL,
    chunk_id TEXT,
    source_name TEXT NOT NULL,
    relation_type TEXT NOT NULL,
    target_name TEXT NOT NULL,
    evidence_text TEXT NOT NULL,
    confidence REAL NOT NULL DEFAULT 0.55,
    FOREIGN KEY(document_id) REFERENCES documents(id) ON DELETE CASCADE,
    FOREIGN KEY(chunk_id) REFERENCES chunks(id) ON DELETE SET NULL
);

CREATE INDEX IF NOT EXISTS idx_relations_source_target
ON relations(source_name, target_name, relation_type);
"""

FTS_SCHEMA = """
CREATE VIRTUAL TABLE IF NOT EXISTS chunks_fts USING fts5(
    chunk_id UNINDEXED,
    document_id UNINDEXED,
    title,
    section_path,
    text
);
"""


def connect(db_path: Path) -> sqlite3.Connection:
    db_path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys=ON")
    return conn


def init_db(conn: sqlite3.Connection) -> None:
    conn.executescript(SCHEMA)
    _migrate_quality_flag_columns(conn)
    _migrate_document_sha_index(conn)
    try:
        conn.executescript(FTS_SCHEMA)
    except sqlite3.OperationalError:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS chunks_fts_fallback (
                chunk_id TEXT PRIMARY KEY,
                document_id TEXT,
                title TEXT,
                section_path TEXT,
                text TEXT
            )
            """
        )
    conn.commit()


def _migrate_quality_flag_columns(conn: sqlite3.Connection) -> None:
    _add_column_if_missing(conn, "entities", "quality_flags_json", "TEXT NOT NULL DEFAULT '[]'")
    _add_column_if_missing(conn, "chunk_entities", "quality_flags_json", "TEXT NOT NULL DEFAULT '[]'")
    _add_column_if_missing(conn, "claims", "quality_flags_json", "TEXT NOT NULL DEFAULT '[]'")
    _add_column_if_missing(conn, "claims", "occurrence_count", "INTEGER NOT NULL DEFAULT 1")


def _add_column_if_missing(conn: sqlite3.Connection, table: str, column: str, definition: str) -> None:
    columns = {row["name"] for row in conn.execute(f"PRAGMA table_info({table})").fetchall()}
    if column not in columns:
        conn.execute(f"ALTER TABLE {table} ADD COLUMN {column} {definition}")


def _migrate_document_sha_index(conn: sqlite3.Connection) -> None:
    conn.execute("DROP INDEX IF EXISTS idx_documents_source_sha")
    duplicate_rows = conn.execute(
        """
        SELECT source_sha256, GROUP_CONCAT(id) AS ids
        FROM documents
        GROUP BY source_sha256
        HAVING COUNT(*) > 1
        """
    ).fetchall()
    for row in duplicate_rows:
        ids = str(row["ids"]).split(",")
        keep_id = ids[0]
        for duplicate_id in ids[1:]:
            _delete_document(conn, duplicate_id)
        _delete_fts_document(conn, keep_id)
        _rebuild_fts_document(conn, keep_id)
    conn.execute(
        """
        CREATE UNIQUE INDEX IF NOT EXISTS idx_documents_source_sha
        ON documents(source_sha256)
        """
    )


def upsert_document(
    conn: sqlite3.Connection,
    document: ConvertedDocument,
    chunks: Iterable[Chunk],
    markdown_path: Path | None,
    force: bool = False,
) -> str:
    existing_by_hash = _document_id_for_sha(conn, document.source_sha256)
    if force:
        if existing_by_hash:
            _delete_document(conn, existing_by_hash)
        document_id = _document_id(document)
    elif existing_by_hash:
        return existing_by_hash
    else:
        document_id = _document_id(document)

    existing = conn.execute("SELECT id FROM documents WHERE id = ?", (document_id,)).fetchone()
    if existing:
        return document_id

    chunk_list = list(chunks)
    conn.execute(
        """
        INSERT INTO documents (
            id, source_path, source_sha256, source_type, title, author, publisher,
            published_date, as_of_date, page_count, metadata_json, quality_flags_json,
            markdown_path
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            document_id,
            str(document.source_path.resolve()),
            document.source_sha256,
            document.source_type,
            document.title,
            document.author,
            document.publisher,
            document.published_date,
            document.as_of_date,
            document.page_count,
            json_dumps(document.metadata),
            json_dumps(document.quality_flags),
            str(markdown_path) if markdown_path else None,
        ),
    )

    for chunk in chunk_list:
        chunk_id = stable_id(document_id, str(chunk.chunk_index), chunk.text[:80])
        section_path = " > ".join(chunk.section_path)
        conn.execute(
            """
            INSERT INTO chunks (
                id, document_id, chunk_index, section_path_json, page_start, page_end,
                content_type, text, token_count, quality_flags_json
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                chunk_id,
                document_id,
                chunk.chunk_index,
                json_dumps(chunk.section_path),
                chunk.page_start,
                chunk.page_end,
                chunk.content_type,
                chunk.text,
                chunk.token_count,
                json_dumps(chunk.quality_flags),
            ),
        )
        _insert_fts_row(conn, chunk_id, document_id, document.title or "", section_path, chunk.text)
        _insert_extractions(conn, document, chunk, chunk_id, document_id)

    _insert_document_enrichment(conn, document_id)
    conn.commit()
    return document_id


def document_exists(conn: sqlite3.Connection, source_path: Path, source_sha256: str) -> bool:
    return _document_id_for_sha(conn, source_sha256) is not None


def inventory(
    conn: sqlite3.Connection,
    source_type: str | None = None,
    limit: int = 50,
) -> dict[str, Any]:
    args: list[Any] = []
    where = ""
    if source_type:
        where = "WHERE source_type = ?"
        args.append(source_type)
    rows = conn.execute(
        f"""
        SELECT id, source_path, source_type, title, author, publisher,
               published_date, as_of_date, page_count, markdown_path, ingested_at
        FROM documents
        {where}
        ORDER BY COALESCE(published_date, ingested_at) DESC
        LIMIT ?
        """,
        (*args, limit),
    ).fetchall()
    total = conn.execute(f"SELECT COUNT(*) AS count FROM documents {where}", args).fetchone()["count"]
    return {"status": "ok", "total_documents": total, "records": [dict(row) for row in rows]}


def search_chunks(
    conn: sqlite3.Connection,
    query: str,
    limit: int = 10,
    source_type: str | None = None,
    date_from: str | None = None,
    date_to: str | None = None,
    semantic_backend: str = "sqlite",
    qdrant_path: str | None = None,
    qdrant_collection: str = DEFAULT_COLLECTION,
) -> dict[str, Any]:
    if semantic_backend in {"expanded", "hybrid", "rerank"}:
        return _expanded_search(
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
    if semantic_backend == "qdrant":
        return search_qdrant(conn, query, qdrant_path=qdrant_path, collection_name=qdrant_collection, limit=limit)
    if semantic_backend not in {"sqlite", "fts", "lexical"}:
        return {
            "status": "not_configured",
            "query": query,
            "semantic_backend": semantic_backend,
            "error": (
                "Semantic retrieval is not configured for this SQLite-only store. "
                "Build a vector index and register a backend before using hybrid search."
            ),
            "records": [],
        }

    where_sql, args = _search_filters(source_type, date_from, date_to)
    rows = _lexical_search(conn, query, where_sql, args, limit)
    return {
        "status": "ok",
        "query": query,
        "semantic_backend": "sqlite",
        "records": [dict(row) for row in rows],
    }


def build_vector_index(
    conn: sqlite3.Connection,
    qdrant_path: str | None = None,
    qdrant_collection: str = DEFAULT_COLLECTION,
    limit: int | None = None,
) -> dict[str, Any]:
    return build_qdrant_index(conn, qdrant_path=qdrant_path, collection_name=qdrant_collection, limit=limit)


def refresh_enrichment(conn: sqlite3.Connection, document_id: str | None = None) -> dict[str, Any]:
    if document_id:
        rows = conn.execute("SELECT id FROM documents WHERE id = ?", (document_id,)).fetchall()
    else:
        rows = conn.execute("SELECT id FROM documents ORDER BY ingested_at").fetchall()
    for row in rows:
        _delete_document_enrichment(conn, row["id"])
        _insert_document_enrichment(conn, row["id"])
    conn.commit()
    return {"status": "ok", "documents_enriched": len(rows)}


def _search_filters(
    source_type: str | None,
    date_from: str | None,
    date_to: str | None,
) -> tuple[str, list[Any]]:
    filters = []
    args: list[Any] = []
    if source_type:
        filters.append("d.source_type = ?")
        args.append(source_type)
    if date_from:
        filters.append("COALESCE(d.published_date, d.as_of_date) >= ?")
        args.append(date_from)
    if date_to:
        filters.append("COALESCE(d.published_date, d.as_of_date) <= ?")
        args.append(date_to)
    where = " AND ".join(filters)
    return (f" AND {where}" if where else ""), args


def _lexical_search(
    conn: sqlite3.Connection,
    query: str,
    where_sql: str,
    args: list[Any],
    limit: int,
) -> list[sqlite3.Row]:
    if _has_fts(conn):
        try:
            return conn.execute(
                f"""
                SELECT c.id AS chunk_id, c.document_id, c.chunk_index, c.section_path_json,
                       c.page_start, c.page_end, c.content_type, c.text,
                       d.title, d.source_path, d.source_type, d.published_date, d.as_of_date,
                       bm25(chunks_fts) AS score
                FROM chunks_fts
                JOIN chunks c ON c.id = chunks_fts.chunk_id
                JOIN documents d ON d.id = c.document_id
                WHERE chunks_fts MATCH ? {where_sql}
                ORDER BY score
                LIMIT ?
                """,
                (_fts_query(query), *args, limit),
            ).fetchall()
        except sqlite3.OperationalError:
            return _like_search(conn, query, where_sql, args, limit)
    return _like_search(conn, query, where_sql, args, limit)


def _expanded_search(
    conn: sqlite3.Connection,
    query: str,
    limit: int,
    source_type: str | None,
    date_from: str | None,
    date_to: str | None,
    semantic_backend: str,
    qdrant_path: str | None,
    qdrant_collection: str,
) -> dict[str, Any]:
    where_sql, args = _search_filters(source_type, date_from, date_to)
    expanded_queries = expand_query(query)
    result_sets: list[list[dict[str, Any]]] = []
    for expanded_query in expanded_queries:
        rows = [dict(row) for row in _lexical_search(conn, expanded_query, where_sql, args, max(limit * 4, 20))]
        for row in rows:
            row["_matched_query"] = expanded_query
        result_sets.append(rows)

    qdrant_status = None
    if semantic_backend == "hybrid":
        vector_result = search_qdrant(
            conn,
            query,
            qdrant_path=qdrant_path,
            collection_name=qdrant_collection,
            limit=max(limit * 4, 20),
        )
        qdrant_status = vector_result.get("status")
        if qdrant_status == "ok":
            for row in vector_result.get("records", []):
                row["_matched_query"] = "qdrant_vector"
            result_sets.append(vector_result.get("records", []))

    merged = reciprocal_rank_merge(result_sets)
    records = rerank_records(query, merged, limit)
    for record in records:
        record.pop("_fusion_score", None)
    return {
        "status": "ok",
        "query": query,
        "semantic_backend": semantic_backend if qdrant_status == "ok" or semantic_backend != "hybrid" else "hybrid_sqlite_fallback",
        "expanded_queries": expanded_queries,
        "qdrant_status": qdrant_status,
        "records": records,
    }


def _like_search(
    conn: sqlite3.Connection,
    query: str,
    where_sql: str,
    args: list[Any],
    limit: int,
) -> list[sqlite3.Row]:
    return conn.execute(
        f"""
        SELECT c.id AS chunk_id, c.document_id, c.chunk_index, c.section_path_json,
               c.page_start, c.page_end, c.content_type, c.text,
               d.title, d.source_path, d.source_type, d.published_date, d.as_of_date,
               NULL AS score
        FROM chunks c
        JOIN documents d ON d.id = c.document_id
        WHERE c.text LIKE ? {where_sql}
        ORDER BY d.published_date DESC
        LIMIT ?
        """,
        (f"%{query}%", *args, limit),
    ).fetchall()


def _fts_query(query: str) -> str:
    tokens = re.findall(r"[\w]+", query)
    if not tokens:
        return '""'
    quoted = [f'"{token}"' for token in tokens]
    return " OR ".join(quoted)


def get_document(conn: sqlite3.Connection, document_id: str) -> dict[str, Any]:
    doc = conn.execute("SELECT * FROM documents WHERE id = ?", (document_id,)).fetchone()
    if not doc:
        return {"status": "not_found", "document_id": document_id}
    chunks = conn.execute(
        """
        SELECT id, chunk_index, section_path_json, page_start, page_end, content_type,
               text, token_count, quality_flags_json
        FROM chunks
        WHERE document_id = ?
        ORDER BY chunk_index
        """,
        (document_id,),
    ).fetchall()
    return {"status": "ok", "document": dict(doc), "chunks": [dict(row) for row in chunks]}


def get_context(conn: sqlite3.Connection, chunk_id: str, window: int = 2) -> dict[str, Any]:
    chunk = conn.execute("SELECT * FROM chunks WHERE id = ?", (chunk_id,)).fetchone()
    if not chunk:
        return {"status": "not_found", "chunk_id": chunk_id}
    start = max(0, int(chunk["chunk_index"]) - window)
    end = int(chunk["chunk_index"]) + window
    rows = conn.execute(
        """
        SELECT c.id AS chunk_id, c.chunk_index, c.section_path_json, c.page_start,
               c.page_end, c.content_type, c.text, d.title, d.source_path,
               d.published_date, d.as_of_date
        FROM chunks c
        JOIN documents d ON d.id = c.document_id
        WHERE c.document_id = ? AND c.chunk_index BETWEEN ? AND ?
        ORDER BY c.chunk_index
        """,
        (chunk["document_id"], start, end),
    ).fetchall()
    return {"status": "ok", "chunk_id": chunk_id, "records": [dict(row) for row in rows]}


def query_claims(
    conn: sqlite3.Connection,
    subject: str | None = None,
    claim_type: str | None = None,
    stance: str | None = None,
    date_from: str | None = None,
    date_to: str | None = None,
    limit: int = 25,
) -> dict[str, Any]:
    filters = []
    args: list[Any] = []
    if subject:
        filters.append("(cl.subject LIKE ? OR cl.claim_text LIKE ? OR d.title LIKE ?)")
        subject_like = f"%{subject}%"
        args.extend([subject_like, subject_like, subject_like])
    if claim_type:
        filters.append("cl.claim_type = ?")
        args.append(claim_type)
    if stance:
        filters.append("cl.stance = ?")
        args.append(stance)
    if date_from:
        filters.append("COALESCE(cl.as_of_date, d.published_date, d.as_of_date) >= ?")
        args.append(date_from)
    if date_to:
        filters.append("COALESCE(cl.as_of_date, d.published_date, d.as_of_date) <= ?")
        args.append(date_to)
    where_sql = f"WHERE {' AND '.join(filters)}" if filters else ""
    rows = conn.execute(
        f"""
        SELECT cl.id, cl.document_id, cl.chunk_id, cl.claim_type, cl.subject,
               cl.claim_text, cl.stance, cl.horizon, cl.as_of_date, cl.confidence,
               cl.quality_flags_json, cl.occurrence_count,
               d.title, d.source_path, d.published_date,
               c.chunk_index, c.section_path_json, c.page_start, c.page_end
        FROM claims cl
        JOIN documents d ON d.id = cl.document_id
        LEFT JOIN chunks c ON c.id = cl.chunk_id
        {where_sql}
        ORDER BY COALESCE(cl.as_of_date, d.published_date, d.as_of_date) DESC,
                 cl.confidence DESC
        LIMIT ?
        """,
        (*args, limit),
    ).fetchall()
    return {"status": "ok", "records": [dict(row) for row in rows]}


def query_entities(
    conn: sqlite3.Connection,
    name: str | None = None,
    entity_type: str | None = None,
    limit: int = 50,
) -> dict[str, Any]:
    filters = []
    args: list[Any] = []
    if name:
        filters.append("(e.name LIKE ? OR e.normalized_name LIKE ?)")
        name_like = f"%{name.upper()}%"
        args.extend([f"%{name}%", name_like])
    if entity_type:
        filters.append("e.entity_type = ?")
        args.append(entity_type)
    where_sql = f"WHERE {' AND '.join(filters)}" if filters else ""
    rows = conn.execute(
        f"""
        SELECT e.id, e.name, e.normalized_name, e.entity_type,
               e.quality_flags_json,
               COUNT(DISTINCT ce.chunk_id) AS chunk_count,
               COUNT(DISTINCT c.document_id) AS document_count
        FROM entities e
        LEFT JOIN chunk_entities ce ON ce.entity_id = e.id
        LEFT JOIN chunks c ON c.id = ce.chunk_id
        {where_sql}
        GROUP BY e.id, e.name, e.normalized_name, e.entity_type
        ORDER BY document_count DESC, chunk_count DESC, e.name ASC
        LIMIT ?
        """,
        (*args, limit),
    ).fetchall()
    return {"status": "ok", "records": [dict(row) for row in rows]}


def query_sections(conn: sqlite3.Connection, role: str | None = None, limit: int = 50) -> dict[str, Any]:
    where_sql = "WHERE s.section_role = ?" if role else ""
    args: tuple[Any, ...] = (role, limit) if role else (limit,)
    rows = conn.execute(
        f"""
        SELECT s.id, s.document_id, s.section_path_json, s.section_role,
               s.page_start, s.page_end, s.chunk_count,
               d.title, d.source_path, d.published_date
        FROM sections s
        JOIN documents d ON d.id = s.document_id
        {where_sql}
        ORDER BY d.published_date DESC, s.chunk_count DESC
        LIMIT ?
        """,
        args,
    ).fetchall()
    return {"status": "ok", "records": [dict(row) for row in rows]}


def query_tables(conn: sqlite3.Connection, document_id: str | None = None, limit: int = 25) -> dict[str, Any]:
    where_sql = "WHERE t.document_id = ?" if document_id else ""
    args: tuple[Any, ...] = (document_id, limit) if document_id else (limit,)
    rows = conn.execute(
        f"""
        SELECT t.id, t.document_id, t.chunk_id, t.row_count, t.column_count,
               t.numeric_cell_count, t.markdown,
               d.title, d.source_path, d.published_date,
               c.chunk_index, c.page_start, c.page_end
        FROM tables t
        JOIN documents d ON d.id = t.document_id
        JOIN chunks c ON c.id = t.chunk_id
        {where_sql}
        ORDER BY t.numeric_cell_count DESC, t.row_count DESC
        LIMIT ?
        """,
        args,
    ).fetchall()
    return {"status": "ok", "records": [dict(row) for row in rows]}


def query_numeric_facts(
    conn: sqlite3.Connection,
    metric_hint: str | None = None,
    query: str | None = None,
    limit: int = 50,
) -> dict[str, Any]:
    filters = []
    args: list[Any] = []
    if metric_hint:
        filters.append("nf.metric_hint = ?")
        args.append(metric_hint)
    if query:
        filters.append("(nf.context LIKE ? OR d.title LIKE ?)")
        like = f"%{query}%"
        args.extend([like, like])
    where_sql = f"WHERE {' AND '.join(filters)}" if filters else ""
    rows = conn.execute(
        f"""
        SELECT nf.id, nf.document_id, nf.chunk_id, nf.value_text, nf.unit,
               nf.metric_hint, nf.context,
               d.title, d.source_path, d.published_date,
               c.chunk_index, c.page_start, c.page_end
        FROM numeric_facts nf
        JOIN documents d ON d.id = nf.document_id
        JOIN chunks c ON c.id = nf.chunk_id
        {where_sql}
        ORDER BY d.published_date DESC
        LIMIT ?
        """,
        (*args, limit),
    ).fetchall()
    return {"status": "ok", "records": [dict(row) for row in rows]}


def query_relations(
    conn: sqlite3.Connection,
    name: str | None = None,
    relation_type: str | None = None,
    limit: int = 50,
) -> dict[str, Any]:
    filters = []
    args: list[Any] = []
    if name:
        filters.append("(r.source_name LIKE ? OR r.target_name LIKE ?)")
        like = f"%{name}%"
        args.extend([like, like])
    if relation_type:
        filters.append("r.relation_type = ?")
        args.append(relation_type)
    where_sql = f"WHERE {' AND '.join(filters)}" if filters else ""
    rows = conn.execute(
        f"""
        SELECT r.id, r.document_id, r.chunk_id, r.source_name, r.relation_type,
               r.target_name, r.evidence_text, r.confidence,
               d.title, d.source_path, d.published_date,
               c.chunk_index, c.page_start, c.page_end
        FROM relations r
        JOIN documents d ON d.id = r.document_id
        LEFT JOIN chunks c ON c.id = r.chunk_id
        {where_sql}
        ORDER BY r.confidence DESC, d.published_date DESC
        LIMIT ?
        """,
        (*args, limit),
    ).fetchall()
    return {"status": "ok", "records": [dict(row) for row in rows]}


def query_themes(conn: sqlite3.Connection, name: str | None = None, limit: int = 50) -> dict[str, Any]:
    filters = []
    args: list[Any] = []
    if name:
        filters.append("t.name LIKE ?")
        args.append(f"%{name}%")
    where_sql = f"WHERE {' AND '.join(filters)}" if filters else ""
    rows = conn.execute(
        f"""
        SELECT t.id, t.name,
               COUNT(DISTINCT ct.chunk_id) AS chunk_count,
               COUNT(DISTINCT c.document_id) AS document_count
        FROM themes t
        LEFT JOIN chunk_themes ct ON ct.theme_id = t.id
        LEFT JOIN chunks c ON c.id = ct.chunk_id
        {where_sql}
        GROUP BY t.id, t.name
        ORDER BY document_count DESC, chunk_count DESC, t.name ASC
        LIMIT ?
        """,
        (*args, limit),
    ).fetchall()
    return {"status": "ok", "records": [dict(row) for row in rows]}


def quality_report(conn: sqlite3.Connection, limit: int = 20) -> dict[str, Any]:
    totals = {
        "documents": _count(conn, "documents"),
        "chunks": _count(conn, "chunks"),
        "claims": _count(conn, "claims"),
        "entities": _count(conn, "entities"),
        "sections": _count(conn, "sections"),
        "tables": _count(conn, "tables"),
        "numeric_facts": _count(conn, "numeric_facts"),
        "relations": _count(conn, "relations"),
        "themes": _count(conn, "themes"),
    }
    source_type_counts = [
        dict(row)
        for row in conn.execute(
            """
            SELECT source_type, COUNT(*) AS count
            FROM documents
            GROUP BY source_type
            ORDER BY count DESC, source_type ASC
            """
        ).fetchall()
    ]
    claim_type_counts = [
        dict(row)
        for row in conn.execute(
            """
            SELECT COALESCE(claim_type, 'unknown') AS claim_type, COUNT(*) AS count
            FROM claims
            GROUP BY COALESCE(claim_type, 'unknown')
            ORDER BY count DESC, claim_type ASC
            """
        ).fetchall()
    ]

    return {
        "status": "ok",
        "summary": totals,
        "source_type_counts": source_type_counts,
        "claim_type_counts": claim_type_counts,
        "quality_flag_counts": {
            "documents": _flag_counts(conn, "documents"),
            "chunks": _flag_counts(conn, "chunks"),
            "claims": _flag_counts(conn, "claims"),
            "entities": _flag_counts(conn, "entities"),
        },
        "quality_flag_base_counts": {
            "documents": _flag_base_counts(conn, "documents"),
            "chunks": _flag_base_counts(conn, "chunks"),
            "claims": _flag_base_counts(conn, "claims"),
            "entities": _flag_base_counts(conn, "entities"),
        },
        "documents_with_quality_flags": _documents_with_quality_flags(conn, limit),
        "largest_chunks": _chunk_extremes(conn, limit, largest=True),
        "smallest_chunks": _chunk_extremes(conn, limit, largest=False),
        "low_confidence_claims": _low_confidence_claims(conn, limit),
        "duplicate_claims": _duplicate_claims(conn, limit),
        "residual_boilerplate_terms": _residual_boilerplate_terms(conn),
    }


def _count(conn: sqlite3.Connection, table: str) -> int:
    return int(conn.execute(f"SELECT COUNT(*) AS count FROM {table}").fetchone()["count"])


def _flag_counts(conn: sqlite3.Connection, table: str) -> list[dict[str, Any]]:
    rows = conn.execute(f"SELECT quality_flags_json FROM {table}").fetchall()
    counts: dict[str, int] = {}
    for row in rows:
        for flag in _json_list(row["quality_flags_json"]):
            counts[flag] = counts.get(flag, 0) + 1
    return [
        {"flag": flag, "count": count}
        for flag, count in sorted(counts.items(), key=lambda item: (-item[1], item[0]))
    ]


def _flag_base_counts(conn: sqlite3.Connection, table: str) -> list[dict[str, Any]]:
    rows = conn.execute(f"SELECT quality_flags_json FROM {table}").fetchall()
    counts: dict[str, int] = {}
    for row in rows:
        for flag in _json_list(row["quality_flags_json"]):
            base_flag = flag.split(":", 1)[0]
            counts[base_flag] = counts.get(base_flag, 0) + 1
    return [
        {"flag": flag, "count": count}
        for flag, count in sorted(counts.items(), key=lambda item: (-item[1], item[0]))
    ]


def _documents_with_quality_flags(conn: sqlite3.Connection, limit: int) -> list[dict[str, Any]]:
    rows = conn.execute(
        """
        SELECT id, title, source_path, source_type, published_date, quality_flags_json
        FROM documents
        WHERE quality_flags_json != '[]'
        ORDER BY LENGTH(quality_flags_json) DESC, COALESCE(published_date, ingested_at) DESC
        LIMIT ?
        """,
        (limit,),
    ).fetchall()
    return [dict(row) for row in rows]


def _chunk_extremes(conn: sqlite3.Connection, limit: int, largest: bool) -> list[dict[str, Any]]:
    order = "DESC" if largest else "ASC"
    rows = conn.execute(
        f"""
        SELECT c.id AS chunk_id, c.document_id, c.chunk_index, c.token_count,
               LENGTH(c.text) AS char_count, c.quality_flags_json,
               d.title, d.source_path
        FROM chunks c
        JOIN documents d ON d.id = c.document_id
        ORDER BY LENGTH(c.text) {order}, c.token_count {order}
        LIMIT ?
        """,
        (limit,),
    ).fetchall()
    return [dict(row) for row in rows]


def _low_confidence_claims(conn: sqlite3.Connection, limit: int) -> list[dict[str, Any]]:
    rows = conn.execute(
        """
        SELECT cl.id, cl.claim_type, cl.subject, cl.claim_text, cl.confidence,
               cl.quality_flags_json, cl.occurrence_count,
               d.title, d.source_path
        FROM claims cl
        JOIN documents d ON d.id = cl.document_id
        WHERE cl.confidence IS NOT NULL AND cl.confidence < 0.5
        ORDER BY cl.confidence ASC, cl.occurrence_count DESC
        LIMIT ?
        """,
        (limit,),
    ).fetchall()
    return [dict(row) for row in rows]


def _duplicate_claims(conn: sqlite3.Connection, limit: int) -> list[dict[str, Any]]:
    rows = conn.execute(
        """
        SELECT cl.id, cl.claim_type, cl.subject, cl.claim_text, cl.confidence,
               cl.quality_flags_json, cl.occurrence_count,
               d.title, d.source_path
        FROM claims cl
        JOIN documents d ON d.id = cl.document_id
        WHERE cl.occurrence_count > 1
        ORDER BY cl.occurrence_count DESC, cl.confidence ASC
        LIMIT ?
        """,
        (limit,),
    ).fetchall()
    return [dict(row) for row in rows]


def _residual_boilerplate_terms(conn: sqlite3.Connection) -> list[dict[str, Any]]:
    terms = [
        "Ask Copilot",
        "Back to Research Reports",
        "hold any investment, loan",
        "recommendation or suggestion",
        "messari.io/report/",
        "Read more",
        "Mentioned in this report",
        "FOR INFORMATIONAL PURPOSES ONLY",
    ]
    records: list[dict[str, Any]] = []
    for term in terms:
        row = conn.execute(
            """
            SELECT COUNT(*) AS chunk_count,
                   COUNT(DISTINCT document_id) AS document_count
            FROM chunks
            WHERE text LIKE ?
            """,
            (f"%{term}%",),
        ).fetchone()
        records.append(
            {
                "term": term,
                "chunk_count": int(row["chunk_count"]),
                "document_count": int(row["document_count"]),
            }
        )
    return records


def _has_fts(conn: sqlite3.Connection) -> bool:
    row = conn.execute(
        "SELECT name FROM sqlite_master WHERE type = 'table' AND name = 'chunks_fts'"
    ).fetchone()
    return row is not None


def _insert_fts_row(
    conn: sqlite3.Connection,
    chunk_id: str,
    document_id: str,
    title: str,
    section_path: str,
    text: str,
) -> None:
    table = "chunks_fts" if _has_fts(conn) else "chunks_fts_fallback"
    conn.execute(
        f"INSERT INTO {table} (chunk_id, document_id, title, section_path, text) VALUES (?, ?, ?, ?, ?)",
        (chunk_id, document_id, title, section_path, text),
    )


def _document_id(document: ConvertedDocument) -> str:
    return stable_id(str(document.source_path.resolve()), document.source_sha256)


def _document_id_for_sha(conn: sqlite3.Connection, source_sha256: str) -> str | None:
    row = conn.execute("SELECT id FROM documents WHERE source_sha256 = ? LIMIT 1", (source_sha256,)).fetchone()
    return str(row["id"]) if row else None


def _delete_document(conn: sqlite3.Connection, document_id: str) -> None:
    _delete_fts_document(conn, document_id)
    conn.execute("DELETE FROM documents WHERE id = ?", (document_id,))


def _delete_document_enrichment(conn: sqlite3.Connection, document_id: str) -> None:
    for table in ("sections", "tables", "numeric_facts", "relations"):
        conn.execute(f"DELETE FROM {table} WHERE document_id = ?", (document_id,))
    chunk_ids = [
        str(row["id"])
        for row in conn.execute("SELECT id FROM chunks WHERE document_id = ?", (document_id,)).fetchall()
    ]
    if chunk_ids:
        placeholders = ",".join("?" for _ in chunk_ids)
        conn.execute(f"DELETE FROM chunk_themes WHERE chunk_id IN ({placeholders})", chunk_ids)
    conn.execute(
        """
        DELETE FROM themes
        WHERE id NOT IN (SELECT DISTINCT theme_id FROM chunk_themes)
        """
    )


def _delete_fts_document(conn: sqlite3.Connection, document_id: str) -> None:
    table = "chunks_fts" if _has_fts(conn) else "chunks_fts_fallback"
    conn.execute(f"DELETE FROM {table} WHERE document_id = ?", (document_id,))


def _rebuild_fts_document(conn: sqlite3.Connection, document_id: str) -> None:
    document = conn.execute("SELECT title FROM documents WHERE id = ?", (document_id,)).fetchone()
    if not document:
        return
    rows = conn.execute(
        """
        SELECT id, section_path_json, text
        FROM chunks
        WHERE document_id = ?
        ORDER BY chunk_index
        """,
        (document_id,),
    ).fetchall()
    for row in rows:
        _insert_fts_row(
            conn,
            row["id"],
            document_id,
            document["title"] or "",
            " > ".join(_json_list(row["section_path_json"])),
            row["text"],
        )


def _json_list(payload: str) -> list[str]:
    try:
        value = json.loads(payload)
    except Exception:
        return []
    return [str(item) for item in value] if isinstance(value, list) else []


def _insert_extractions(
    conn: sqlite3.Connection,
    document: ConvertedDocument,
    chunk: Chunk,
    chunk_id: str,
    document_id: str,
) -> None:
    for entity in extract_entities(chunk.text):
        _insert_entity(conn, entity, chunk_id)
    for claim in extract_claims(document, chunk):
        _insert_claim(conn, claim, chunk_id, document_id)


def _insert_document_enrichment(conn: sqlite3.Connection, document_id: str) -> None:
    _insert_sections(conn, document_id)
    _insert_tables_and_facts(conn, document_id)
    _insert_themes(conn, document_id)
    _insert_relations(conn, document_id)


def _insert_sections(conn: sqlite3.Connection, document_id: str) -> None:
    rows = conn.execute(
        """
        SELECT section_path_json,
               MIN(page_start) AS page_start,
               MAX(page_end) AS page_end,
               COUNT(*) AS chunk_count
        FROM chunks
        WHERE document_id = ?
        GROUP BY section_path_json
        """,
        (document_id,),
    ).fetchall()
    for row in rows:
        section_id = stable_id(document_id, row["section_path_json"])
        conn.execute(
            """
            INSERT OR REPLACE INTO sections (
                id, document_id, section_path_json, section_role, page_start, page_end, chunk_count
            ) VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (
                section_id,
                document_id,
                row["section_path_json"],
                section_role(row["section_path_json"]),
                row["page_start"],
                row["page_end"],
                row["chunk_count"],
            ),
        )


def _insert_tables_and_facts(conn: sqlite3.Connection, document_id: str) -> None:
    rows = conn.execute(
        """
        SELECT id, text, content_type
        FROM chunks
        WHERE document_id = ?
        ORDER BY chunk_index
        """,
        (document_id,),
    ).fetchall()
    for row in rows:
        summary = table_summary(row["text"])
        if summary:
            conn.execute(
                """
                INSERT OR REPLACE INTO tables (
                    id, document_id, chunk_id, row_count, column_count, numeric_cell_count, markdown
                ) VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    stable_id(document_id, row["id"], "table"),
                    document_id,
                    row["id"],
                    summary.row_count,
                    summary.column_count,
                    summary.numeric_cell_count,
                    row["text"],
                ),
            )
        for index, fact in enumerate(numeric_facts(row["text"])):
            conn.execute(
                """
                INSERT OR REPLACE INTO numeric_facts (
                    id, document_id, chunk_id, value_text, unit, metric_hint, context
                ) VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    stable_id(document_id, row["id"], "fact", str(index), fact.value_text, fact.context[:80]),
                    document_id,
                    row["id"],
                    fact.value_text,
                    fact.unit,
                    fact.metric_hint,
                    fact.context,
                ),
            )


def _insert_themes(conn: sqlite3.Connection, document_id: str) -> None:
    rows = conn.execute(
        """
        SELECT id, section_path_json, text
        FROM chunks
        WHERE document_id = ?
        """,
        (document_id,),
    ).fetchall()
    for row in rows:
        for theme in match_themes(row["text"], row["section_path_json"]):
            theme_id = stable_id("theme", theme)
            conn.execute(
                "INSERT OR IGNORE INTO themes (id, name) VALUES (?, ?)",
                (theme_id, theme),
            )
            conn.execute(
                """
                INSERT OR IGNORE INTO chunk_themes (chunk_id, theme_id, confidence)
                VALUES (?, ?, ?)
                """,
                (row["id"], theme_id, 0.65),
            )


def _insert_relations(conn: sqlite3.Connection, document_id: str) -> None:
    claims = conn.execute(
        """
        SELECT id, chunk_id, claim_type, subject, claim_text, confidence
        FROM claims
        WHERE document_id = ?
        """,
        (document_id,),
    ).fetchall()
    for claim in claims:
        source_name = claim["subject"]
        if not source_name:
            continue
        relation_type = relation_type_for_claim(claim["claim_type"], claim["claim_text"])
        targets = _relation_targets(conn, claim["chunk_id"], source_name)
        for target_name in targets:
            relation_id = stable_id(document_id, claim["id"], source_name, relation_type, target_name)
            conn.execute(
                """
                INSERT OR IGNORE INTO relations (
                    id, document_id, chunk_id, source_name, relation_type,
                    target_name, evidence_text, confidence
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    relation_id,
                    document_id,
                    claim["chunk_id"],
                    source_name,
                    relation_type,
                    target_name,
                    claim["claim_text"],
                    claim["confidence"] or 0.55,
                ),
            )


def _relation_targets(conn: sqlite3.Connection, chunk_id: str | None, source_name: str) -> list[str]:
    if not chunk_id:
        return []
    targets: list[str] = []
    rows = conn.execute(
        """
        SELECT e.name
        FROM chunk_entities ce
        JOIN entities e ON e.id = ce.entity_id
        WHERE ce.chunk_id = ?
        ORDER BY ce.confidence DESC
        LIMIT 8
        """,
        (chunk_id,),
    ).fetchall()
    for row in rows:
        name = re.sub(r"\s+", " ", str(row["name"])).strip()
        if name.lower() != source_name.lower() and name not in targets:
            targets.append(name)
    theme_rows = conn.execute(
        """
        SELECT t.name
        FROM chunk_themes ct
        JOIN themes t ON t.id = ct.theme_id
        WHERE ct.chunk_id = ?
        ORDER BY t.name
        LIMIT 5
        """,
        (chunk_id,),
    ).fetchall()
    for row in theme_rows:
        name = f"theme:{row['name']}"
        if name not in targets:
            targets.append(name)
    return targets[:8]


def _insert_entity(conn: sqlite3.Connection, entity: ExtractedEntity, chunk_id: str) -> None:
    entity_id = stable_id(entity.normalized_name, entity.entity_type)
    existing = conn.execute("SELECT quality_flags_json FROM entities WHERE id = ?", (entity_id,)).fetchone()
    if existing:
        merged_flags = _merge_json_flags(existing["quality_flags_json"], entity.quality_flags)
        conn.execute(
            "UPDATE entities SET quality_flags_json = ? WHERE id = ?",
            (json_dumps(merged_flags), entity_id),
        )
    else:
        conn.execute(
            """
            INSERT INTO entities (id, name, normalized_name, entity_type, quality_flags_json)
            VALUES (?, ?, ?, ?, ?)
            """,
            (
                entity_id,
                entity.name,
                entity.normalized_name,
                entity.entity_type,
                json_dumps(entity.quality_flags),
            ),
        )
    conn.execute(
        """
        INSERT OR REPLACE INTO chunk_entities (chunk_id, entity_id, confidence, quality_flags_json)
        VALUES (?, ?, ?, ?)
        """,
        (chunk_id, entity_id, entity.confidence, json_dumps(entity.quality_flags)),
    )


def _insert_claim(
    conn: sqlite3.Connection,
    claim: ExtractedClaim,
    chunk_id: str,
    document_id: str,
) -> None:
    claim_id = stable_id(document_id, claim.claim_type, claim.claim_text.lower())
    existing = conn.execute("SELECT quality_flags_json FROM claims WHERE id = ?", (claim_id,)).fetchone()
    quality_flags = claim.quality_flags
    if existing:
        quality_flags = _merge_json_flags(existing["quality_flags_json"], [*claim.quality_flags, "duplicate_claim_text"])
        conn.execute(
            """
            UPDATE claims
            SET quality_flags_json = ?,
                occurrence_count = occurrence_count + 1,
                confidence = MIN(confidence, ?)
            WHERE id = ?
            """,
            (json_dumps(quality_flags), claim.confidence, claim_id),
        )
        return

    conn.execute(
        """
        INSERT OR IGNORE INTO claims (
            id, document_id, chunk_id, claim_type, subject, claim_text,
            stance, horizon, as_of_date, confidence, quality_flags_json, occurrence_count
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            claim_id,
            document_id,
            chunk_id,
            claim.claim_type,
            claim.subject,
            claim.claim_text,
            claim.stance,
            claim.horizon,
            claim.as_of_date,
            claim.confidence,
            json_dumps(quality_flags),
            1,
        ),
    )


def _merge_json_flags(existing_json: str, new_flags: list[str]) -> list[str]:
    existing = _json_list(existing_json)
    merged = existing[:]
    for flag in new_flags:
        if flag not in merged:
            merged.append(flag)
    return merged
