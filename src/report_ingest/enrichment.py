from __future__ import annotations

import hashlib
import re
from dataclasses import dataclass
from typing import Any

from .utils import stable_id

THEMES: dict[str, tuple[str, ...]] = {
    "ai_capex": ("ai capex", "ai spending", "accelerator", "gpu", "inference", "training", "compute"),
    "data_center_power": ("data center", "datacenter", "power", "grid", "interconnection", "electricity"),
    "semiconductors": ("semiconductor", "semi", "chip", "foundry", "memory", "wfe", "asic", "tsmc", "nvidia"),
    "liquidity_flows": ("liquidity", "fund flow", "flows", "rebalancing", "positioning", "buyback"),
    "energy_oil": ("oil", "crude", "brent", "wti", "opec", "refinery", "inventory"),
    "metals_mining": ("copper", "aluminum", "nickel", "metal", "mining", "price deck"),
    "crypto_stablecoins": ("stablecoin", "stablecoins", "usdc", "usdt", "tokenized deposit"),
    "valuation": ("valuation", "price target", "multiple", "eps", "ebitda", "bull case", "bear case"),
}

SECTION_ROLE_KEYWORDS: tuple[tuple[str, tuple[str, ...]], ...] = (
    ("disclosure", ("disclosure", "disclaimer", "important information", "risk disclosure")),
    ("risk", ("risk", "risks", "downside", "bear case", "headwind")),
    ("catalyst", ("catalyst", "catalysts", "upside", "bull case", "inflection")),
    ("valuation", ("valuation", "price target", "target price", "multiple", "estimates")),
    ("executive_summary", ("summary", "key points", "key takeaways", "investment conclusion")),
    ("thesis", ("thesis", "outlook", "view", "conclusion")),
    ("appendix", ("appendix", "methodology", "references")),
)

NUMBER_RE = re.compile(
    r"(?<![A-Za-z0-9])(?P<prefix>[$€£])?(?P<number>-?\d+(?:,\d{3})*(?:\.\d+)?)\s*(?P<unit>%|bps|x|bn|billion|mn|million|trillion|tn)?",
    re.IGNORECASE,
)


@dataclass(frozen=True)
class TableSummary:
    row_count: int
    column_count: int
    numeric_cell_count: int


@dataclass(frozen=True)
class NumericFact:
    value_text: str
    unit: str | None
    context: str
    metric_hint: str | None


def section_role(section_path_json: str | list[str]) -> str:
    if isinstance(section_path_json, str):
        haystack = section_path_json.lower()
    else:
        haystack = " ".join(section_path_json).lower()
    for role, keywords in SECTION_ROLE_KEYWORDS:
        if any(keyword in haystack for keyword in keywords):
            return role
    return "body"


def match_themes(text: str, section_path_json: str | list[str]) -> list[str]:
    haystack = f"{section_path_json} {text}".lower()
    matches = []
    for theme, keywords in THEMES.items():
        if any(keyword in haystack for keyword in keywords):
            matches.append(theme)
    return matches


def table_summary(markdown: str) -> TableSummary | None:
    rows = [
        [cell.strip() for cell in line.strip().strip("|").split("|")]
        for line in markdown.splitlines()
        if line.strip().startswith("|") and line.strip().endswith("|")
    ]
    rows = [row for row in rows if not _is_separator_row(row)]
    if len(rows) < 2:
        return None
    column_count = max(len(row) for row in rows)
    numeric_cell_count = sum(1 for row in rows for cell in row if NUMBER_RE.search(cell))
    return TableSummary(row_count=max(0, len(rows) - 1), column_count=column_count, numeric_cell_count=numeric_cell_count)


def numeric_facts(text: str, limit: int = 20) -> list[NumericFact]:
    facts: list[NumericFact] = []
    for match in NUMBER_RE.finditer(text):
        number = match.group("number")
        prefix = match.group("prefix") or ""
        unit = match.group("unit")
        start = max(0, match.start() - 90)
        end = min(len(text), match.end() + 90)
        context = re.sub(r"\s+", " ", text[start:end]).strip()
        facts.append(
            NumericFact(
                value_text=f"{prefix}{number}{unit or ''}",
                unit=unit,
                context=context,
                metric_hint=_metric_hint(context),
            )
        )
        if len(facts) >= limit:
            break
    return facts


def relation_type_for_claim(claim_type: str | None, claim_text: str) -> str:
    haystack = claim_text.lower()
    if claim_type == "risk" or any(word in haystack for word in ("risk", "headwind", "downside", "pressure")):
        return "risk_to"
    if claim_type == "catalyst" or any(word in haystack for word in ("catalyst", "upgrade", "approval", "launch")):
        return "catalyst_for"
    if claim_type == "metric":
        return "metric_for"
    return "related_to"


def hashing_embedding(text: str, dimensions: int = 384) -> list[float]:
    vector = [0.0] * dimensions
    tokens = re.findall(r"[A-Za-z0-9][A-Za-z0-9.\-]{1,}", text.lower())
    for token in tokens:
        digest = hashlib.blake2b(token.encode("utf-8"), digest_size=8).digest()
        bucket = int.from_bytes(digest[:4], "big") % dimensions
        sign = 1.0 if digest[4] % 2 == 0 else -1.0
        vector[bucket] += sign
    norm = sum(value * value for value in vector) ** 0.5
    if norm == 0:
        return vector
    return [value / norm for value in vector]


def chunk_payload(row: Any) -> dict[str, Any]:
    return {
        "chunk_id": row["id"],
        "document_id": row["document_id"],
        "chunk_index": row["chunk_index"],
        "title": row["title"],
        "source_path": row["source_path"],
        "published_date": row["published_date"],
    }


def _is_separator_row(row: list[str]) -> bool:
    return all(re.fullmatch(r":?-{3,}:?", cell.strip()) for cell in row)


def _metric_hint(context: str) -> str | None:
    haystack = context.lower()
    for metric in ("revenue", "eps", "ebitda", "margin", "capex", "price target", "valuation", "volume", "tvl"):
        if metric in haystack:
            return metric
    if "%" in context:
        return "percentage"
    return None
