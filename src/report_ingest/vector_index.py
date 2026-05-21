from __future__ import annotations

import os
from pathlib import Path
from typing import Any

import sqlite3

from .enrichment import chunk_payload, hashing_embedding

DEFAULT_COLLECTION = "research_report_chunks"
DEFAULT_VECTOR_SIZE = 384


def build_qdrant_index(
    conn: sqlite3.Connection,
    qdrant_path: str | None = None,
    collection_name: str = DEFAULT_COLLECTION,
    limit: int | None = None,
) -> dict[str, Any]:
    client_result = _qdrant_client(qdrant_path)
    if client_result["status"] != "ok":
        return client_result
    client = client_result["client"]
    models = client_result["models"]

    _ensure_collection(client, models, collection_name)
    rows = conn.execute(
        f"""
        SELECT c.id, c.document_id, c.chunk_index, c.text,
               d.title, d.source_path, d.published_date
        FROM chunks c
        JOIN documents d ON d.id = c.document_id
        ORDER BY d.published_date DESC, c.chunk_index ASC
        {"LIMIT ?" if limit else ""}
        """,
        (limit,) if limit else (),
    ).fetchall()

    points = [
        models.PointStruct(
            id=_point_id(row["id"]),
            vector=hashing_embedding(row["text"], DEFAULT_VECTOR_SIZE),
            payload=chunk_payload(row),
        )
        for row in rows
    ]
    if points:
        client.upsert(collection_name=collection_name, points=points)
    return {
        "status": "ok",
        "backend": "qdrant",
        "collection": collection_name,
        "indexed_chunks": len(points),
        "embedding": "local_hashing_v1",
    }


def search_qdrant(
    conn: sqlite3.Connection,
    query: str,
    qdrant_path: str | None = None,
    collection_name: str = DEFAULT_COLLECTION,
    limit: int = 10,
) -> dict[str, Any]:
    client_result = _qdrant_client(qdrant_path)
    if client_result["status"] != "ok":
        return client_result
    client = client_result["client"]
    vector = hashing_embedding(query, DEFAULT_VECTOR_SIZE)
    try:
        hits = client.query_points(
            collection_name=collection_name,
            query=vector,
            limit=limit,
            with_payload=True,
        ).points
    except Exception as exc:
        return {"status": "not_configured", "backend": "qdrant", "error": str(exc), "records": []}

    chunk_ids = [str(hit.payload.get("chunk_id")) for hit in hits if hit.payload and hit.payload.get("chunk_id")]
    if not chunk_ids:
        return {"status": "ok", "backend": "qdrant", "records": []}
    placeholders = ",".join("?" for _ in chunk_ids)
    rows = conn.execute(
        f"""
        SELECT c.id AS chunk_id, c.document_id, c.chunk_index, c.section_path_json,
               c.page_start, c.page_end, c.content_type, c.text,
               d.title, d.source_path, d.source_type, d.published_date, d.as_of_date,
               NULL AS score
        FROM chunks c
        JOIN documents d ON d.id = c.document_id
        WHERE c.id IN ({placeholders})
        """,
        chunk_ids,
    ).fetchall()
    by_id = {row["chunk_id"]: dict(row) for row in rows}
    records: list[dict[str, Any]] = []
    for rank, hit in enumerate(hits, start=1):
        chunk_id = str(hit.payload.get("chunk_id")) if hit.payload else ""
        if chunk_id in by_id:
            record = by_id[chunk_id]
            record["vector_score"] = float(hit.score)
            record["_fusion_score"] = 1.0 / (60 + rank)
            records.append(record)
    return {"status": "ok", "backend": "qdrant", "records": records}


def _qdrant_client(qdrant_path: str | None) -> dict[str, Any]:
    try:
        from qdrant_client import QdrantClient, models
    except Exception as exc:
        return {
            "status": "not_configured",
            "backend": "qdrant",
            "error": f"qdrant-client is not installed: {exc}",
            "records": [],
        }

    path = qdrant_path or os.getenv("REPORT_INGEST_QDRANT_PATH")
    if path:
        Path(path).expanduser().mkdir(parents=True, exist_ok=True)
        client = QdrantClient(path=str(Path(path).expanduser()))
    else:
        url = os.getenv("REPORT_INGEST_QDRANT_URL")
        client = QdrantClient(url=url) if url else QdrantClient(":memory:")
    return {"status": "ok", "client": client, "models": models}


def _ensure_collection(client: Any, models: Any, collection_name: str) -> None:
    collections = client.get_collections().collections
    if any(collection.name == collection_name for collection in collections):
        return
    client.create_collection(
        collection_name=collection_name,
        vectors_config=models.VectorParams(size=DEFAULT_VECTOR_SIZE, distance=models.Distance.COSINE),
    )


def _point_id(chunk_id: str) -> int:
    return int(chunk_id[:16], 16)
