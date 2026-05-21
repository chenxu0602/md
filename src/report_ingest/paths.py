from __future__ import annotations

from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parents[2]
DEFAULT_SOURCE_DIR = ROOT_DIR / "sources"
DEFAULT_MARKDOWN_DIR = ROOT_DIR / "markdown"
DEFAULT_DATA_DIR = ROOT_DIR / "data"
DEFAULT_DB_PATH = DEFAULT_DATA_DIR / "reports.sqlite"
