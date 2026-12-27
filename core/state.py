"""Shared LangGraph state. Parallel writers use reducers."""
from __future__ import annotations

import operator
from typing import Annotated, TypedDict

from pydantic import BaseModel, Field


class Claim(BaseModel):
    text: str
    source: str = Field(description="ID of the evidence item or company document")


def merge_by_id(old: list[dict] | None, new: list[dict] | None) -> list[dict]:
    """Append evidence, replacing items that share an ID."""
    merged = {item["id"]: item for item in (old or [])}
    merged.update({item["id"]: item for item in (new or [])})
    return list(merged.values())


def item(id: str, kind: str, title: str, url: str, text: str, primary=False, sample=False) -> dict:
    """One piece of evidence."""
    return {"id": id, "kind": kind, "title": title, "url": url, "text": text,
            "primary": primary, "sample": sample}


class ArgusState(TypedDict, total=False):
    question: str
    role: str
    history: list[dict]
    blocked: str
    plan: dict
    evidence: Annotated[list[dict], merge_by_id]
    pages: dict
    docs: list[dict]
    rejected: list[str]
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
