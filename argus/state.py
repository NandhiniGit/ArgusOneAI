"""Shared LangGraph state. Parallel writers use reducers."""
from __future__ import annotations

import operator
from typing import Annotated, TypedDict


def merge_by_id(old: list[dict] | None, new: list[dict] | None) -> list[dict]:
    """Append evidence, replacing items that share an ID."""
    merged = {item["id"]: item for item in (old or [])}
    merged.update({item["id"]: item for item in (new or [])})
    return list(merged.values())


class ArgusState(TypedDict, total=False):
    question: str
    role: str
    history: list[dict]
    blocked: str
    plan: dict
    evidence: Annotated[list[dict], merge_by_id]
    pages: dict
    docs: list[dict]
    index_ready: bool
    company: list[dict]
    safe: list[dict]
    quarantined: list[dict]
    claims: list[dict]
    conflicts: list[str]
    confidence: int
    missing: list[str]
    rounds: int
    exposure: list[dict]
    risk: dict
    report: dict
    checks: dict
    decision: str
    story: str
    trace: Annotated[list[dict], operator.add]
