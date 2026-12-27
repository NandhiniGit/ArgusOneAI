"""Load config.yaml once. Relative paths resolve against the project root."""
from __future__ import annotations

import os
from functools import lru_cache
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent
REQUIRED = ("llm", "embeddings", "rag", "research", "risk", "security", "show", "mcp", "logging")


@lru_cache
def settings() -> dict:
    config = yaml.safe_load((ROOT / "config.yaml").read_text(encoding="utf-8"))
    missing = [key for key in REQUIRED if key not in (config or {})]
    if missing:
        raise ValueError(f"config.yaml is missing sections: {', '.join(missing)}")
    for section, key in (("rag", "company_dir"), ("rag", "index_dir"), ("logging", "file")):
        value = Path(config[section][key])
        config[section][key] = str(value if value.is_absolute() else ROOT / value)
    if os.getenv("MODEL_NAME"):  # quick switch from .env, e.g. when a model limit is reached
        config["llm"]["model"] = config["llm"]["strong_model"] = os.environ["MODEL_NAME"]
    return config
