#!/usr/bin/env bash
set -euo pipefail

ROOT="/Users/chenxu/Work/md"
cd "$ROOT"

export REPORT_INGEST_ROOT="$ROOT"
export REPORT_INGEST_DB="${REPORT_INGEST_DB:-$ROOT/data/reports.sqlite}"

if ! command -v uv >/dev/null 2>&1; then
  echo "ERROR: uv not found in PATH" >&2
  exit 127
fi

exec uv run python -m report_ingest.mcp_server.server
