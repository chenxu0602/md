from __future__ import annotations

import re
from dataclasses import dataclass, field

from .models import Chunk, ConvertedDocument

TICKER_RE = re.compile(
    r"(?:\$|NASDAQ:\s*|NYSE:\s*|AMEX:\s*|LON:\s*|HKEX:\s*)(?P<ticker>[A-Z][A-Z0-9.\-]{0,6})\b"
)
PAREN_TICKER_RE = re.compile(r"\((?P<ticker>[A-Z]{1,5})\)")
COMPANY_RE = re.compile(r"\b([A-Z][A-Za-z0-9&.\-]+(?:\s+[A-Z][A-Za-z0-9&.\-]+){1,4})\b")

RISK_WORDS = {
    "risk",
    "risks",
    "downside",
    "headwind",
    "headwinds",
    "pressure",
    "concern",
    "concerns",
    "challenge",
    "challenges",
    "delay",
    "delays",
    "bottleneck",
    "bottlenecks",
    "weakness",
    "bearish",
}
CATALYST_WORDS = {
    "catalyst",
    "catalysts",
    "launch",
    "approval",
    "inflection",
    "upgrade",
    "event",
    "timeline",
    "expected",
    "guidance",
}
METRIC_WORDS = {
    "revenue",
    "margin",
    "growth",
    "eps",
    "ebitda",
    "capex",
    "valuation",
    "multiple",
    "tvl",
    "volume",
    "cash flow",
}
BULLISH_WORDS = {
    "bullish",
    "upside",
    "strong",
    "accelerate",
    "improve",
    "growth",
    "positive",
    "benefit",
    "tailwind",
}
BEARISH_WORDS = {
    "bearish",
    "downside",
    "weak",
    "decline",
    "pressure",
    "negative",
    "risk",
    "headwind",
}
DISCLOSURE_WORDS = {
    "risk disclosure",
    "please read",
    "disclosure",
    "disclosures",
    "not investment advice",
    "for informational purposes",
    "ark aims to educate investors",
    "source:",
    "note:",
    "past performance",
    "forecasts are inherently limited",
    "recommendation to buy",
    "investment advice",
    "not a recommendation in relation",
    "future returns are not guaranteed",
    "no warranty or guarantee",
    "reader should not assume",
    "be aware of market risk",
}


@dataclass(frozen=True)
class ExtractedEntity:
    name: str
    normalized_name: str
    entity_type: str
    confidence: float = 0.75
    quality_flags: list[str] = field(default_factory=list)


@dataclass(frozen=True)
class ExtractedClaim:
    claim_type: str
    subject: str | None
    claim_text: str
    stance: str | None
    horizon: str | None
    as_of_date: str | None
    confidence: float = 0.55
    quality_flags: list[str] = field(default_factory=list)


def extract_entities(text: str) -> list[ExtractedEntity]:
    seen: set[tuple[str, str]] = set()
    entities: list[ExtractedEntity] = []

    for match in TICKER_RE.finditer(text):
        ticker = match.group("ticker").strip().upper()
        _add_entity(entities, seen, ticker, ticker, "ticker", 0.95)

    for match in PAREN_TICKER_RE.finditer(text):
        ticker = match.group("ticker").strip().upper()
        if ticker not in {"US", "AI", "CEO", "CFO", "GDP", "EPS"}:
            _add_entity(entities, seen, ticker, ticker, "ticker", 0.8)

    for match in COMPANY_RE.finditer(text):
        name = match.group(1).strip()
        if _looks_like_heading_or_noise(name):
            continue
        normalized = normalize_entity_name(name)
        _add_entity(entities, seen, name, normalized, "organization", 0.55)

    return entities[:50]


def extract_claims(document: ConvertedDocument, chunk: Chunk) -> list[ExtractedClaim]:
    claims: list[ExtractedClaim] = []
    default_subject = _default_subject(document)
    for line in _candidate_units(chunk.text):
        claim_type = classify_claim(line, chunk.section_path)
        if not claim_type:
            continue
        quality_flags = _claim_quality_flags(line, chunk)
        subject = first_subject(line) or default_subject
        claims.append(
            ExtractedClaim(
                claim_type=claim_type,
                subject=subject,
                claim_text=line,
                stance=classify_stance(line),
                horizon=classify_horizon(line),
                as_of_date=document.as_of_date or document.published_date,
                confidence=_claim_confidence(line, quality_flags),
                quality_flags=quality_flags,
            )
        )
    return _dedupe_claims(claims)[:30]


def classify_claim(line: str, section_path: list[str]) -> str | None:
    haystack = " ".join([*section_path, line]).lower()
    if _contains_any(haystack, RISK_WORDS):
        return "risk"
    if _contains_any(haystack, CATALYST_WORDS):
        return "catalyst"
    if _contains_any(haystack, METRIC_WORDS):
        return "metric"
    if "thesis" in haystack or "case" in haystack or "outlook" in haystack:
        return "thesis"
    return None


def classify_stance(line: str) -> str | None:
    haystack = line.lower()
    bearish = _contains_any(haystack, BEARISH_WORDS)
    bullish = _contains_any(haystack, BULLISH_WORDS)
    if bearish and not bullish:
        return "bearish"
    if bullish and not bearish:
        return "bullish"
    if bullish and bearish:
        return "mixed"
    return None


def classify_horizon(line: str) -> str | None:
    haystack = line.lower()
    if any(word in haystack for word in ("near term", "short term", "next quarter", "q1", "q2", "q3", "q4")):
        return "short"
    if any(word in haystack for word in ("medium term", "next year", "12 months", "fy")):
        return "medium"
    if any(word in haystack for word in ("long term", "multi-year", "secular")):
        return "long"
    return None


def first_subject(line: str) -> str | None:
    ticker = TICKER_RE.search(line) or PAREN_TICKER_RE.search(line)
    if ticker:
        return ticker.group("ticker").upper()
    company = COMPANY_RE.search(line)
    if company and not _looks_like_heading_or_noise(company.group(1)):
        return company.group(1).strip()
    return None


def normalize_entity_name(name: str) -> str:
    return re.sub(r"\s+", " ", name.strip()).upper()


def _candidate_units(text: str) -> list[str]:
    units: list[str] = []
    buffer: list[str] = []

    def flush() -> None:
        if not buffer:
            return
        candidate = " ".join(buffer)
        candidate = re.sub(r"\s+", " ", candidate).strip()
        buffer.clear()
        if _is_candidate_unit(candidate):
            units.append(candidate)

    for raw_line in text.splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or set(line) <= {"-", "|", " "}:
            flush()
            continue
        if line.lower().startswith(("source:", "note:")):
            flush()
            continue
        is_bullet = bool(re.match(r"^[-*•]\s+", line))
        if is_bullet:
            flush()
            line = re.sub(r"^[-*•]\s+", "- ", line)
        if buffer and _looks_like_new_unit(line):
            flush()
        buffer.append(line)
        if line.endswith((".", "!", "?")) and not is_bullet:
            flush()
    flush()
    return units


def _is_candidate_unit(candidate: str) -> bool:
    if len(candidate) < 40 or len(candidate) > 900:
        return False
    if candidate[0].islower():
        return False
    if candidate.split()[-1].lower().strip(".,;:") in {"using", "of", "for", "to", "and", "or", "with"}:
        return False
    if re.fullmatch(r"[\d\s$€£¥.,%xX()/-]+", candidate):
        return False
    words = re.findall(r"[A-Za-z][A-Za-z'-]+", candidate)
    return len(words) >= 6


def _looks_like_new_unit(line: str) -> bool:
    if line.startswith("- "):
        return True
    if line.endswith((".", "!", "?")):
        return False
    return bool(re.match(r"^[A-Z][A-Za-z0-9 ,:&()/'-]{8,}$", line))


def _default_subject(document: ConvertedDocument) -> str | None:
    if document.title:
        return document.title
    return document.source_path.stem


def _contains_any(text: str, words: set[str]) -> bool:
    return any(word in text for word in words)


def _add_entity(
    entities: list[ExtractedEntity],
    seen: set[tuple[str, str]],
    name: str,
    normalized: str,
    entity_type: str,
    confidence: float,
) -> None:
    name = re.sub(r"\s+", " ", name).strip()
    normalized = re.sub(r"\s+", " ", normalized).strip()
    key = (normalized, entity_type)
    if key in seen:
        return
    seen.add(key)
    entities.append(
        ExtractedEntity(
            name=name,
            normalized_name=normalized,
            entity_type=entity_type,
            confidence=confidence,
            quality_flags=_entity_quality_flags(name, entity_type, confidence),
        )
    )


def _looks_like_heading_or_noise(name: str) -> bool:
    normalized = normalize_entity_name(name)
    noisy = {
        "AI",
        "PDF",
        "HTML",
        "JSON",
        "YAML",
        "TXT",
        "THE",
        "THIS",
        "SOURCE",
        "RESEARCH",
        "PAGE",
        "RISK",
        "RISKS",
        "THESIS",
    }
    if normalized in noisy:
        return True
    return len(normalized) < 3


def _looks_like_disclosure(line: str) -> bool:
    haystack = line.lower()
    return any(phrase in haystack for phrase in DISCLOSURE_WORDS)


def _claim_quality_flags(line: str, chunk: Chunk) -> list[str]:
    flags: list[str] = []
    if _looks_like_disclosure(line):
        flags.append("disclosure_or_legal_context")
    if any(_looks_like_disclosure(part) for part in chunk.section_path):
        flags.append("disclosure_section")
    if _looks_like_citation_or_bibliography(line):
        flags.append("bibliographic_or_citation_context")
    if chunk.content_type in {"table", "figure", "metadata"}:
        flags.append(f"source_content_type:{chunk.content_type}")
    if any(flag.startswith("removed_") for flag in chunk.quality_flags):
        flags.append("source_chunk_had_cleanup_flags")
    words = re.findall(r"[A-Za-z][A-Za-z'-]+", line)
    if len(set(word.lower() for word in words)) < 6:
        flags.append("low_information_density")
    return flags


def _claim_confidence(line: str, quality_flags: list[str]) -> float:
    confidence = 0.7 if line.startswith("- ") else 0.55
    if "disclosure_or_legal_context" in quality_flags or "disclosure_section" in quality_flags:
        confidence -= 0.25
    if "bibliographic_or_citation_context" in quality_flags:
        confidence -= 0.2
    if "low_information_density" in quality_flags:
        confidence -= 0.1
    return max(0.1, round(confidence, 2))


def _entity_quality_flags(name: str, entity_type: str, confidence: float) -> list[str]:
    flags: list[str] = []
    if confidence < 0.6:
        flags.append("low_confidence_rule_match")
    if entity_type == "organization" and len(name.split()) <= 2:
        flags.append("short_organization_name")
    if _looks_like_disclosure(name):
        flags.append("disclosure_or_legal_context")
    return flags


def _looks_like_citation_or_bibliography(line: str) -> bool:
    if re.match(r"^[A-Z][A-Za-z .,&-]{2,80}\.\s+20\d{2}\.", line):
        return True
    if re.search(r"\b(accessed|retrieved)\s+[A-Z][a-z]+\s+\d{1,2},\s+20\d{2}\b", line, re.IGNORECASE):
        return True
    return False


def _dedupe_claims(claims: list[ExtractedClaim]) -> list[ExtractedClaim]:
    seen: set[tuple[str, str]] = set()
    deduped: list[ExtractedClaim] = []
    for claim in claims:
        key = (claim.claim_type, claim.claim_text.lower())
        if key in seen:
            continue
        seen.add(key)
        deduped.append(claim)
    return deduped
