# Research Report Ingestion

Local ingestion and retrieval for investment research reports.

This project converts local reports into clean Markdown, chunks them into
evidence units, stores the canonical data in SQLite, extracts lightweight
claims/entities, and exposes read-only MCP tools for downstream agents.

Supported source formats:

- PDF
- HTML / HTM
- JSON
- YAML / YML
- Markdown
- TXT

Default folders:

- `sources/`: raw reports
- `markdown/`: human-readable converted Markdown
- `data/reports.sqlite`: canonical SQLite store

The legacy `PDFs/` and `MDs/` folder names are still supported through the
`bulk` compatibility command, but new workflows should use `sources/` and
`markdown/`.

## Ingest

```bash
uv run report-ingest ingest --source-dir sources --markdown-dir markdown --db data/reports.sqlite
```

Force a rebuild:

```bash
uv run report-ingest ingest --source-dir sources --markdown-dir markdown --db data/reports.sqlite --force
```

## Search

```bash
uv run report-ingest search "AI capex risk" --db data/reports.sqlite --limit 5
```

## Claims And Entities

Ingestion also extracts local rule-based claims and entities. This is deliberately
lightweight: it is meant to give agents a structured starting point, not replace
full LLM analysis.

```bash
uv run report-ingest claims --db data/reports.sqlite --claim-type risk --subject NVDA
uv run report-ingest claims --db data/reports.sqlite --claim-type catalyst
uv run report-ingest entities --db data/reports.sqlite --entity-type ticker
```

## Inventory

```bash
uv run report-ingest inventory --db data/reports.sqlite
```

## MCP

Run:

```bash
scripts/run_mcp_server.sh
```

MCP server name: `research-reports`.

Tools:

- `get_report_inventory`
- `search_report_chunks`
- `get_report_document`
- `get_report_context`
- `find_report_claims`
- `find_report_risks`
- `find_report_catalysts`
- `get_report_entities`

Use this MCP alongside `port-research` when doing investment analysis: let
`port-research` provide market/factor data and this project provide analyst
report evidence.
