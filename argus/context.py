"""Everything a node needs, injected so that live and offline modes share the same code."""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any


@dataclass
class Context:
    config: dict
    llm: Any
    tools: Any
    index: Any
