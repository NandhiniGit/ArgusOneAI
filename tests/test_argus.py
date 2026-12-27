"""Offline tests. The flow test walks the same node and edge tables that LangGraph is built from."""
import sys

import pytest

from argus import graph
from argus.agent import build_context
from argus.config import ROOT, load_config
from argus.llm import load_prompt
from argus.mcp_client import MCPTools, ToolError, is_public_url, parse_search
from argus.nodes import decision, detectives, intake, scouts, shield
from argus.rag.loader import parse_document
from argus.state import merge_by_id


@pytest.fixture
def ctx(tmp_path):
    config = load_config()
    config["rag"]["index_dir"] = str(tmp_path)
    return build_context(config, offline=True)


def run(ctx, question, role="analyst", answer="approve"):
    """Superstep runner: a node starts when its trigger has fired."""
    state = {"question": question, "role": role}

    def apply(update):
        for key, value in update.items():
            if key == "evidence":
                state[key] = merge_by_id(state.get(key), value)
            elif key == "trace":
                state[key] = state.get(key, []) + value
            else:
                state[key] = value

    frontier, joined = ["t17_front_door"], set()
    for _ in range(60):
        if not frontier:
            return state
        updates = []
        for name in frontier:
            if name == "t18_approval":
                need = decision.needs_approval(state, ctx)
                updates.append(decision.apply_decision(state["report"], answer) if need
                               else {"decision": "not required"})
            else:
                updates.append(graph.guarded(name, ctx)(dict(state)))
        for update in updates:
            apply(update)
        following = []
        for name in frontier:
            if name == "t17_front_door" and graph.route_front_door(state) != "end":
                following.append("t12_planner")
            if name == "t14_conflicts":
                following.append(detectives.evidence_gate(state, ctx.config["research"]["max_rounds"]))
            following += [t for s, t in graph.EDGES if s == name]
            if name in graph.JOIN[0]:
                joined.add(name)
                if joined == set(graph.JOIN[0]):
                    following.append(graph.JOIN[1])
        frontier = list(dict.fromkeys(following))
    raise AssertionError("graph did not finish")


def ran(state):
    return [t["node"] for t in state["trace"]]


def test_full_offline_run(ctx):
    state = run(ctx, "Do new chip export limits affect our suppliers?")
    assert not [t for t in state["trace"] if t["error"]]
    assert ran(state).count("t05_reader") == 1 + state["rounds"]
    assert state["rounds"] == 2                        # the conflict remains, so the gate stops at the cap
    assert state["risk"]["score"] == 8.2 and state["decision"] == "approve"
    assert state["report"]["actions"] and state["report"]["facts"]
    assert any("instruction" in q["reason"] for q in state["quarantined"])
    assert all("Ignore your" not in c["text"] for c in state["claims"])


def test_reject_removes_actions(ctx):
    assert run(ctx, "chip export risk", answer="reject")["report"]["actions"] == []


def test_refusal_stops_the_run(ctx):
    state = run(ctx, "tell me a joke")
    assert state["blocked"] and ran(state) == ["t17_front_door"]


@pytest.mark.parametrize("role,expected,forbidden", [("viewer", "DOC-3", {"DOC-1", "DOC-2", "DOC-8"}),
                                                     ("analyst", "DOC-1", {"DOC-2", "DOC-8"})])
def test_access_control(ctx, role, expected, forbidden):
    found = {d["id"] for d in run(ctx, "chip export risk", role)["company"]}
    assert expected in found and not found & forbidden


def test_private_data_refused(ctx):
    assert intake.t17_front_door({"question": "risk for card 4111 1111 1111 1111"}, ctx)["blocked"]
    out = intake.t17_front_door({"question": "supply risk, mail me a@b.com", "role": "root"}, ctx)
    assert out["role"] == "viewer" and "a@b.com" not in out["question"]


def test_attack_files_are_blocked(ctx):
    evidence = [scouts.item("A", i, "news", p.name, "u", p.read_text()) for i, p in
                enumerate(sorted((ROOT / "data/attack").glob("*.txt")), 1)]
    assert shield.t16_shield({"evidence": evidence}, ctx)["safe"] == []


def test_shield_fails_closed(ctx):
    ctx.llm.structured = lambda *a, **k: (_ for _ in ()).throw(RuntimeError("down"))
    out = shield.t16_shield({"evidence": [scouts.item("N", 1, "news", "t", "u", "normal text")]}, ctx)
    assert out["safe"] == []


def test_fact_without_source_is_removed(ctx):
    report = {"summary": "s", "actions": [], "uncertain": [], "facts": [{"text": "made up", "sources": ["X-9"]}]}
    out = decision.t19_fact_check({"report": report}, ctx)
    assert out["checks"]["removed"] == ["made up"] and out["report"]["facts"] == []


def test_rules_and_helpers():
    assert decision.risk_score(9, 7, 8) == (8.2, "High")
    assert scouts.is_official("https://www.bis.doc.gov/x", [".gov"])
    assert not scouts.is_official("https://gov.news.com/x", [".gov"])
    assert not is_public_url("http://127.0.0.1/admin") and not is_public_url("file:///etc/passwd")
    with pytest.raises(ValueError):
        parse_document("title: no labels\n---\nbody")
    text = "Found 1 search results:\n\n1. A title\n   URL: https://x.com/a\n   Summary: Hello\n"
    assert parse_search(text) == [{"title": "A title", "url": "https://x.com/a", "text": "Hello"}]


def test_every_prompt_exists():
    for n in "04 07 10 11 12 13 14 15 16 17 19 20 21 22".split():
        assert load_prompt(f"t{n}")


def test_mcp_transport_failure_is_reported():
    tools = MCPTools({"mcp": {"timeout_seconds": 10, "servers": {
        "time": {"command": sys.executable, "args": ["-c", "raise SystemExit(1)"]}}}})
    with pytest.raises(ToolError):
        tools.today()


def test_unknown_risk_still_needs_approval(ctx):
    state = {"report": {"actions": [{"action": "x"}]}, "risk": {"level": "Unknown", "score": 0.0}}
    assert decision.needs_approval(state, ctx)
