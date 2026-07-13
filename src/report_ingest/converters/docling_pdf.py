from __future__ import annotations

import os
from pathlib import Path

from docling.datamodel.base_models import InputFormat
from docling.datamodel.pipeline_options import (
    PdfPipelineOptions,
    PictureDescriptionApiOptions,
)
from docling.document_converter import DocumentConverter, PdfFormatOption

from report_ingest.models import ConvertedDocument, SourceFile
from report_ingest.utils import date_from_source

from .common import title_from_path


def convert_pdf(source: SourceFile) -> ConvertedDocument:
    pipeline_options = _build_pipeline_options()

    _silence_docling_logging()

    converter = DocumentConverter(
        format_options={
            InputFormat.PDF: PdfFormatOption(pipeline_options=pipeline_options),
        }
    )

    result = converter.convert(source.path)

    if result.status.name not in ("SUCCESS", "PARTIAL_SUCCESS"):
        error_msgs = [e.message for e in result.errors]
        return ConvertedDocument(
            source_path=source.path,
            source_type=source.source_type,
            source_sha256=source.sha256,
            markdown=f"# {title_from_path(source.path)}\n\n",
            title=title_from_path(source.path),
            page_count=result.input.page_count or 0,
            metadata={"docling_errors": error_msgs},
            quality_flags=["pdf_docling_failed"],
        )

    markdown = result.document.export_to_markdown()

    items = result.document.iterate_items()
    stats: dict[str, int] = {}
    for item in items:
        if isinstance(item, tuple) and len(item) == 2:
            doc_item = item[1]
        else:
            doc_item = item
        label = doc_item.label if hasattr(doc_item, "label") else "unknown"
        stats[label] = stats.get(label, 0) + 1

    quality_flags = ["pdf_docling_extraction"]
    if stats.get("table", 0):
        quality_flags.append(f"pdf_tables_extracted:{stats['table']}")
    if stats.get("picture", 0):
        quality_flags.append(f"pdf_pictures_indexed:{stats['picture']}")
    if stats.get("chart", 0):
        quality_flags.append(f"pdf_charts_indexed:{stats['chart']}")
    if not markdown.strip():
        quality_flags.append("pdf_no_extractable_text")

    doc_meta = _safe_pdf_metadata(source.path)
    title = doc_meta.get("title") or title_from_path(source.path)
    author = doc_meta.get("author")

    extract_stats = {f"docling_{k}": v for k, v in stats.items()}
    vlm_cfg = _resolve_vlm_config()
    picture_desc_mode = "api" if vlm_cfg else "off"

    return ConvertedDocument(
        source_path=source.path,
        source_type=source.source_type,
        source_sha256=source.sha256,
        markdown=markdown,
        title=title,
        author=author,
        published_date=date_from_source(source.path, doc_meta),
        page_count=result.input.page_count or result.pages.__len__(),
        metadata={
            "pdf_metadata": doc_meta,
            "pdf_extraction": {
                "method": "docling",
                "picture_description": picture_desc_mode,
                **extract_stats,
            },
        },
        quality_flags=quality_flags,
    )


def _build_pipeline_options() -> PdfPipelineOptions:
    pipeline_options = PdfPipelineOptions()
    pipeline_options.do_table_structure = True
    pipeline_options.generate_page_images = False
    pipeline_options.generate_picture_images = False

    config = _resolve_vlm_config()
    if config:
        pipeline_options.enable_remote_services = True
        pipeline_options.do_picture_description = True
        pipeline_options.do_picture_classification = False

        pipeline_options.picture_description_options = PictureDescriptionApiOptions(
            url=config["url"],
            headers=config["headers"],
            params={"model": config["model"], "max_completion_tokens": 300},
            timeout=90,
            concurrency=1,
            prompt=(
                "Describe this image in detail. "
                "If it contains a chart or graph, describe the axes, "
                "trends, and any visible data points or labels. "
                "If it contains a table, describe the columns and sample values."
            ),
        )

    return pipeline_options


def _resolve_vlm_config() -> dict | None:
    """
    Resolve VLM config for picture description.

    Uses OPENAI_API_KEY by default (OpenAI is vision-capable).
    Falls back to DEEPSEEK_API_KEY only if DOCLING_VLM_BASE_URL is set
    (standard DeepSeek API does not support image inputs).
    Override with DOCLING_VLM_BASE_URL and DOCLING_VLM_MODEL in .env.
    """
    custom_url = _load_dotenv_var("DOCLING_VLM_BASE_URL")
    custom_model = _load_dotenv_var("DOCLING_VLM_MODEL")

    openai_key = _load_dotenv_var("OPENAI_API_KEY")
    if openai_key:
        url = custom_url or "https://api.openai.com/v1/chat/completions"
        # Prefer LL_MODEL_NAME from .env if no explicit VLM model override
        model = custom_model or _load_dotenv_var("LL_MODEL_NAME") or "gpt-4o-mini"
        return {
            "url": url,
            "headers": {"Authorization": f"Bearer {openai_key}"},
            "model": model,
        }

    deepseek_key = _load_dotenv_var("DEEPSEEK_API_KEY")
    if deepseek_key and custom_url:
        return {
            "url": custom_url,
            "headers": {"Authorization": f"Bearer {deepseek_key}"},
            "model": custom_model or "deepseek-chat",
        }

    return None


def _load_dotenv_var(name: str, *, default: str = "") -> str:
    value = os.environ.get(name, "")
    if value:
        return value
    env_path = Path(__file__).resolve().parent.parent.parent.parent / ".env"
    if not env_path.exists():
        return default
    try:
        for line in env_path.read_text().splitlines():
            stripped = line.strip()
            if stripped.startswith("#") or "=" not in stripped:
                continue
            key, _, val = stripped.partition("=")
            key = key.strip()
            if key == name:
                return val.strip().strip("\"'")
    except OSError:
        pass
    return default


def _safe_pdf_metadata(path: Path) -> dict[str, str]:
    try:
        import pymupdf

        with pymupdf.open(path) as doc:
            return {key: value for key, value in (doc.metadata or {}).items() if value}
    except Exception:
        return {}


def _silence_docling_logging() -> None:
    import logging

    for name in ("docling", "docling_core"):
        logging.getLogger(name).setLevel(logging.WARNING)
