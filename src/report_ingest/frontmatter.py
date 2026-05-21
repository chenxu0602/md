from __future__ import annotations

from collections.abc import Mapping
from typing import Any


def render_frontmatter(metadata: Mapping[str, Any]) -> str:
    lines = ["---"]
    for key, value in metadata.items():
        if value is None or value == "" or value == [] or value == {}:
            continue
        if isinstance(value, list):
            lines.append(f"{key}:")
            lines.extend(f"  - {format_yaml_scalar(item)}" for item in value)
        else:
            lines.append(f"{key}: {format_yaml_scalar(value)}")
    lines.append("---")
    return "\n".join(lines) + "\n\n"


def format_yaml_scalar(value: Any) -> str:
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, (int, float)):
        return str(value)
    text = str(value).replace("\\", "\\\\").replace('"', '\\"')
    return f'"{text}"'
