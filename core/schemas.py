"""Structured outputs requested from the model."""
from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field

from core.state import Claim


class Guard(BaseModel):
    business_risk: bool = Field(description="True if the question is about business or supply-chain risk")
    reason: str = ""


class Plan(BaseModel):
    search: str
    official_search: str
    tickers: list[str]
    topics: list[str]


class Picks(BaseModel):
    keep: list[str] = Field(description="IDs of relevant, non-duplicate items")


class Flag(BaseModel):
    id: str
    reason: str


class Flags(BaseModel):
    flagged: list[Flag]


class Claims(BaseModel):
    claims: list[Claim]


class Conflicts(BaseModel):
    conflicts: list[str]
    confidence: int = Field(ge=0, le=100)
    missing: list[str]


class Link(BaseModel):
    supplier: str
    product: str
    why: str
    sources: list[str]


class Links(BaseModel):
    links: list[Link]


class RiskInput(BaseModel):
    impact: int = Field(ge=1, le=10)
    probability: int = Field(ge=1, le=10)
    urgency: int = Field(ge=1, le=10)
    why: str


class Fact(BaseModel):
    text: str
    sources: list[str]


class Action(BaseModel):
    action: str
    owner: str
    deadline: str
    priority: Literal["high", "medium", "low"]


class Report(BaseModel):
    summary: str
    facts: list[Fact]
    uncertain: list[str]
    actions: list[Action]


class Verdict(BaseModel):
    unsupported: list[int] = Field(description="Zero-based indexes of facts the sources do not support")


class Labels(BaseModel):
    id: str
    title: str
    status: str
    access: str
    supplier: str


class Official(BaseModel):
    official: bool
    why: str
