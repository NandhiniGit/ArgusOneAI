"""Load and validate config.yaml. Relative paths resolve against the project root."""
from __future__ import annotations

from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent
REQUIRED = ("llm", "embeddings", "rag", "research", "risk", "security", "mcp", "logging")


def load_config(path: str | Path | None = None) -> dict:
    path = Path(path) if path else ROOT / "config.yaml"
    config = yaml.safe_load(path.read_text(encoding="utf-8"))
    missing = [key for key in REQUIRED if key not in (config or {})]
    if missing:
        raise ValueError(f"config.yaml is missing sections: {', '.join(missing)}")
    for section, key in (("rag", "company_dir"), ("rag", "index_dir"), ("logging", "file")):
        value = Path(config[section][key])
        config[section][key] = str(value if value.is_absolute() else ROOT / value)
    return config
