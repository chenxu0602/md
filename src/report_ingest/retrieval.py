from __future__ import annotations

import math
import re
from typing import Any

DOMAIN_EXPANSIONS: dict[str, tuple[str, ...]] = {
    "ai": ("artificial intelligence", "accelerator", "gpu", "inference", "training", "compute"),
    "capex": ("capital expenditure", "spending", "infrastructure investment", "data center buildout"),
    "data": ("data center", "datacenter"),
    "power": ("grid", "electricity", "interconnection", "transmission", "generation", "load growth"),
    "grid": ("power", "interconnection", "transmission", "utility"),
    "semiconductor": ("semi", "chip", "foundry", "memory", "wfe", "gpu", "asic"),
    "semi": ("semiconductor", "chip", "foundry", "memory", "wfe", "gpu", "asic"),
    "oil": ("crude", "brent", "wti", "opec", "inventory", "refinery"),
    "copper": ("metal", "mining", "electrification", "grid", "supply deficit"),
    "metals": ("copper", "aluminum", "nickel", "mining", "price deck"),
    "liquidity": ("flows", "positioning", "fund flow", "rebalancing", "buybacks"),
    "flow": ("flows", "fund flow", "rebalancing", "positioning"),
    "stablecoin": ("stablecoins", "usdc", "usdt", "tokenized deposits", "payment rails"),
    "risk": ("downside", "headwind", "bottleneck", "constraint", "pressure"),
    "catalyst": ("inflection", "launch", "approval", "upgrade", "event", "timeline"),
}

STOPWORDS = {
    "a",
    "an",
    "and",
    "are",
    "as",
    "at",
    "for",
    "from",
    "in",
    "is",
    "of",
    "on",
    "or",
    "the",
    "to",
    "with",
}


def expand_query(query: str, max_expansions: int = 6) -> list[str]:
    """Return deterministic investment-domain query variants."""
    base = re.sub(r"\s+", " ", query).strip()
    if not base:
        return []

    variants = [base]
    tokens = [token.lower() for token in re.findall(r"[A-Za-z0-9][A-Za-z0-9.\-]*", base)]
    additions: list[str] = []
    for token in tokens:
        if token in DOMAIN_EXPANSIONS:
            additions.extend(DOMAIN_EXPANSIONS[token])
    for phrase in _dedupe(additions)[:max_expansions]:
        variants.append(f"{base} {phrase}")
    if additions:
        variants.append(" ".join(_dedupe([*tokens, *additions])[:14]))
    return _dedupe(variants)


def rerank_records(query: str, records: list[dict[str, Any]], limit: int) -> list[dict[str, Any]]:
    query_terms = _terms(query)
    if not query_terms:
        return records[:limit]

    ranked: list[dict[str, Any]] = []
    for index, record in enumerate(records):
        text = " ".join(
            str(record.get(key) or "")
            for key in ("title", "section_path_json", "text")
        ).lower()
        term_hits = sum(1 for term in query_terms if term in text)
        phrase_bonus = 1.0 if query.lower() in text else 0.0
        recency_bonus = 0.0 if not record.get("published_date") else 0.05
        lexical_score = float(record.get("_fusion_score") or 0.0)
        score = lexical_score + term_hits * 0.1 + phrase_bonus + recency_bonus - index * 0.0001
        ranked_record = dict(record)
        ranked_record["rerank_score"] = round(score, 6)
        ranked.append(ranked_record)
    ranked.sort(key=lambda row: row["rerank_score"], reverse=True)
    return ranked[:limit]


def reciprocal_rank_merge(result_sets: list[list[dict[str, Any]]], k: int = 60) -> list[dict[str, Any]]:
    merged: dict[str, dict[str, Any]] = {}
    for rows in result_sets:
        for rank, row in enumerate(rows, start=1):
            chunk_id = str(row["chunk_id"])
            score = 1.0 / (k + rank)
            if chunk_id not in merged:
                merged[chunk_id] = dict(row)
                merged[chunk_id]["_fusion_score"] = 0.0
                merged[chunk_id]["matched_queries"] = []
            merged[chunk_id]["_fusion_score"] += score
            query = row.get("_matched_query")
            if query and query not in merged[chunk_id]["matched_queries"]:
                merged[chunk_id]["matched_queries"].append(query)
    rows = list(merged.values())
    rows.sort(key=lambda row: float(row.get("_fusion_score") or 0.0), reverse=True)
    return rows


def _terms(text: str) -> set[str]:
    return {
        token.lower()
        for token in re.findall(r"[A-Za-z0-9][A-Za-z0-9.\-]*", text)
        if token.lower() not in STOPWORDS and len(token) > 1
    }


def _dedupe(items: list[str] | tuple[str, ...]) -> list[str]:
    seen: set[str] = set()
    deduped: list[str] = []
    for item in items:
        normalized = re.sub(r"\s+", " ", item).strip()
        key = normalized.lower()
        if normalized and key not in seen:
            seen.add(key)
            deduped.append(normalized)
    return deduped


def cosine_similarity(left: list[float], right: list[float]) -> float:
    numerator = sum(a * b for a, b in zip(left, right))
    left_norm = math.sqrt(sum(a * a for a in left))
    right_norm = math.sqrt(sum(b * b for b in right))
    if left_norm == 0.0 or right_norm == 0.0:
        return 0.0
    return numerator / (left_norm * right_norm)
