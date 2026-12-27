"""Offline stand-ins: fixed sample data and rule-based answers. No network, no API key.

They exercise the workflow; they are not real analysis.
"""
from __future__ import annotations

import json

from argus import schemas as s
from argus.config import ROOT
from argus.mcp_client import ToolError


class OfflineTools:
    mode = "offline"

    def __init__(self):
        self.data = json.loads((ROOT / "data/samples/search.json").read_text(encoding="utf-8"))

    def search(self, query: str, max_results: int = 8) -> list[dict]:
        key = "official" if "official" in query.lower() else "news"
        return [dict(h) for h in self.data[key]][:max_results]

    def fetch(self, url: str, max_length: int = 4000) -> str:
        for hits in self.data.values():
            for hit in hits:
                if hit["url"] == url:
                    return hit["text"][:max_length]
        raise ToolError("page not found")

    def price_history(self, symbol: str) -> str:
        raise ToolError("no market data in offline mode")


class OfflineLLM:
    mode = "offline"

    def structured(self, prompt, schema, payload, tier="default"):
        if schema is s.Guard:
            return s.Guard(business_risk="joke" not in payload["question"].lower())
        if schema is s.Plan:
            return s.Plan(search="semiconductor export restrictions China",
                          official_search="semiconductor export restrictions official notice",
                          tickers=[], topics=["supplier contract semiconductor", "product stock inventory"])
        if schema is s.Picks:
            return s.Picks(keep=[i["id"] for i in payload["items"]])
        if schema is s.Flags:
            return s.Flags(flagged=[])
        if schema is s.Claims:
            claims = [s.Claim(text=e["text"], source=e["id"]) for e in payload["evidence"]]
            return s.Claims(claims=claims)
        if schema is s.Conflicts:
            return s.Conflicts(conflicts=["Sources give different start dates."], confidence=70, missing=[])
        if schema is s.Links:
            docs = [d["id"] for d in payload["company"] if "ABC Semiconductor" in d["text"]]
            return s.Links(links=[s.Link(supplier="ABC Semiconductor", product="Product Alpha",
                                         why="Supplier contract names this product.", sources=docs)] if docs else [])
        if schema is s.RiskInput:
            return s.RiskInput(impact=9, probability=7, urgency=8, why="Offline sample values.")
        if schema is s.Report:
            facts = [s.Fact(text=c["text"], sources=[c["source"]]) for c in payload["claims"][:4]]
            return s.Report(summary="OFFLINE SAMPLE: export limits may affect Product Alpha.", facts=facts,
                            uncertain=payload["conflicts"], actions=[s.Action(
                                action="Contact ABC Semiconductor", owner="Procurement",
                                deadline="24 hours", priority="high")])
        if schema is s.Verdict:
            return s.Verdict(unsupported=[])
        raise ValueError(f"No offline answer for {schema.__name__}")

    def text(self, prompt, payload, tier="default"):
        if prompt == "t22":
            return f"Offline run: {len(payload['trace'])} steps, {len(payload['quarantined'])} item(s) quarantined."
        return payload.get("query", "")

    def react(self, prompt, payload, tools, max_steps):
        tools["search"]("official semiconductor notice")
        return "done"
