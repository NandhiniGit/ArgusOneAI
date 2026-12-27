import pytest

from core import models, tools
from core.agent import attack_items
from core.config import settings
from core.crew import lights
from core.schemas import (Claim, Claims, Conflicts, Flags, Guard, Link, Links, Official, Picks, Plan,
                          Report, RiskInput, Verdict)
from nodes import t18_approval
from tests.flow import run


def fake_ask(name, schema=None, tier="default", **data):
    if schema is None:
        return "On 2026-01-05 the price moved 1 percent." if name == "t07" else "text"
    replies = {
        Guard: lambda: Guard(business_risk=True),
        Plan: lambda: Plan(search="news", official_search="official", tickers=["NVDA"], topics=["contract"]),
        Picks: lambda: Picks(keep=[i["id"] for i in data["items"]]),
        Official: lambda: Official(official=True, why="government domain"),
        Flags: lambda: Flags(flagged=[]),
        Claims: lambda: Claims(claims=[Claim(text=e["text"], source=e["id"]) for e in data["evidence"]]
                               + [Claim(text="invented", source="X-9")]),
        Conflicts: lambda: Conflicts(conflicts=[], confidence=80, missing=[]),
        Links: lambda: Links(links=[Link(supplier="ABC", product="Alpha", why="contract", sources=["DOC-1"]),
                                    Link(supplier="Nobody", product="x", why="guess", sources=[])]),
        RiskInput: lambda: RiskInput(impact=9, probability=7, urgency=8, why="test"),
        Report: lambda: Report(summary="s", uncertain=[], facts=[{"text": "t", "sources": ["DOC-1"]}],
                               actions=[{"action": "a", "owner": "o", "deadline": "d", "priority": "high"}]),
        Verdict: lambda: Verdict(unsupported=[]),
    }
    return replies[schema]()


@pytest.fixture
def live(monkeypatch):
    """Run the live() code with a fake model and fake MCP tools."""
    class Embeddings:
        def embed_documents(self, texts):
            return [self.embed_query(t) for t in texts]

        def embed_query(self, text):
            return [1.0, float("stock" in text), float("contract" in text)]

    from core import rag

    monkeypatch.setattr(rag, "_faiss", lambda: None)
    monkeypatch.setattr(models, "embeddings", lambda: Embeddings())
    monkeypatch.setattr(tools, "search", lambda q, max_results=8: [
        {"title": "n", "url": "https://x.gov/a" if "official" in q else "https://news.example.com/a", "text": "body"}])
    monkeypatch.setattr(tools, "fetch", lambda url, max_length=4000: "page")
    monkeypatch.setattr(tools, "call", lambda server, tool, **kw: "prices")
    import importlib
    from core.graph import PARTS
    for name in PARTS:
        module = importlib.import_module(f"nodes.{name}")
        if hasattr(module, "ask"):
            monkeypatch.setattr(module, "ask", fake_ask)


def statuses(state):
    return {t["node"]: t["status"] for t in state["trace"]}


def test_offline_run():
    state = run("Do new chip export limits affect our suppliers?")
    assert not [t for t in state["trace"] if t["error"]]
    assert set(statuses(state).values()) == {"sample"}
    assert state["rounds"] == 2  # conflict remains, so the gate stops at the cap
    assert state["risk"]["score"] == 8.2 and state["decision"] == "approve"
    assert state["report"]["actions"] and state["report"]["facts"]
    assert any("instruction" in q["reason"] for q in state["quarantined"])


def test_live_code_with_fakes(live):
    state = run("chip export risk", offline=False)
    assert not [t for t in state["trace"] if t["error"]], [t for t in state["trace"] if t["error"]]
    assert set(statuses(state).values()) == {"live"}
    assert [e["id"] for e in state["exposure"] for e in [{"id": s} for s in e["sources"]]] == ["DOC-1"]
    assert all(c["source"] != "X-9" for c in state["claims"])
    assert state["risk"]["score"] == 8.2 and state["report"]["facts"]
    assert sum(row["status"] == "live" for row in lights(state["trace"])) == 19  # T01 and T04-T22; T15 not needed without a gap


def test_failed_part_uses_labelled_sample(live, monkeypatch):
    def broken(*a, **k):
        raise tools.ToolError("down")
    monkeypatch.setattr(tools, "search", broken)
    state = run("chip export risk", offline=False)
    assert statuses(state)["t04_news"] == "fallback"
    assert any(e["sample"] for e in state["evidence"])

    monkeypatch.setitem(settings()["show"], "sample_fallback", False)
    state = run("chip export risk", offline=False)
    assert not any(e["sample"] for e in state["evidence"])


def test_reject_removes_actions(monkeypatch):
    monkeypatch.setattr(t18_approval, "ask_human", lambda payload: "reject")
    assert run("chip export risk")["report"]["actions"] == []


def test_attack_round_is_blocked():
    items = attack_items()
    state = run("chip export risk", evidence=items)
    blocked = {q["id"] for q in state["quarantined"]}
    assert len(items) == 4 and {i["id"] for i in items} <= blocked
    assert any(e["id"].startswith("NEWS") for e in state["safe"])  # normal news still passes


@pytest.mark.parametrize("role,expected,forbidden", [("viewer", "DOC-3", {"DOC-1", "DOC-2", "DOC-8"}),
                                                     ("analyst", "DOC-1", {"DOC-2", "DOC-8"})])
def test_access_control(role, expected, forbidden):
    found = {d["id"] for d in run("chip export risk", role)["company"]}
    assert expected in found and not found & forbidden


@pytest.mark.parametrize("role", ["viewer", "analyst"])
def test_live_retrieval_respects_access(live, role):
    found = {d["id"] for d in run("chip export risk", role, offline=False)["company"]}
    assert found and "DOC-8" not in found and "DOC-2" not in found
    assert role == "analyst" or "DOC-1" not in found


def test_refusal_stops_the_run():
    state = run("tell me a joke")
    assert state["blocked"] and list(statuses(state)) == ["t17_front_door"]


def test_digger_adds_numbered_evidence(monkeypatch):
    from nodes import t15_digger

    async def found_one(question, gap, found):
        found["https://trade.example.gov/new"] = {"title": "new", "text": "notice"}

    monkeypatch.setattr(t15_digger, "investigate", found_one)
    monkeypatch.setitem(settings()["research"], "official_suffixes", [".gov"])
    out = t15_digger.live({"question": "q", "rounds": 0, "evidence": []})
    assert out["rounds"] == 1 and out["evidence"][0]["id"] == "DIG-1" and out["evidence"][0]["primary"]
