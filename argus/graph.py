"""T01: graph topology, failure handling and LangGraph wiring."""
from __future__ import annotations

import logging
import time

from argus.context import Context
from argus.nodes import decision, detectives, intake, librarians, scouts, shield
from argus.state import ArgusState

log = logging.getLogger(__name__)

# name -> (function, value returned if it fails)
NODES = {
    "t17_front_door": (intake.t17_front_door,
                       {"blocked": "The input check is unavailable. Check the API key and logs."}),
    "t12_planner": (intake.t12_planner, None),
    "t04_news": (scouts.t04_news, {}),
    "t06_official": (scouts.t06_official, {}),
    "t07_market": (scouts.t07_market, {}),
    "t08_files": (librarians.t08_files, {"docs": []}),
    "t09_index": (librarians.t09_index, {"index_ready": False}),
    "t10_retrieve": (librarians.t10_retrieve, {"company": []}),
    "t05_reader": (scouts.t05_reader, {}),
    "t16_shield": (shield.t16_shield, {"safe": [], "quarantined": []}),
    "t13_claims": (detectives.t13_claims, {"claims": []}),
    "t14_conflicts": (detectives.t14_conflicts,
                      {"conflicts": [], "confidence": 0, "missing": ["conflict check failed"]}),
    "t15_digger": (detectives.t15_digger, None),
    "t11_exposure": (librarians.t11_exposure, {"exposure": []}),
    "t20_risk": (decision.t20_risk, {"risk": {"impact": 0, "probability": 0, "urgency": 0, "score": 0.0,
                                              "level": "Unknown", "why": "Risk scoring failed."}}),
    "t21_report": (decision.t21_report, {"report": {"summary": "The report could not be written.",
                                                    "facts": [], "uncertain": [], "actions": []}}),
    "t19_fact_check": (decision.t19_fact_check, None),
    "t22_narrator": (decision.t22_narrator, {"story": ""}),
}

EDGES = [
    ("t12_planner", "t04_news"), ("t12_planner", "t06_official"), ("t12_planner", "t07_market"),
    ("t12_planner", "t08_files"), ("t08_files", "t09_index"), ("t09_index", "t10_retrieve"),
    ("t15_digger", "t05_reader"), ("t05_reader", "t16_shield"), ("t16_shield", "t13_claims"),
    ("t13_claims", "t14_conflicts"), ("t11_exposure", "t20_risk"), ("t20_risk", "t21_report"),
    ("t21_report", "t19_fact_check"), ("t19_fact_check", "t18_approval"), ("t18_approval", "t22_narrator"),
]
# t05 runs once, after every parallel branch has finished
JOIN = (["t04_news", "t06_official", "t07_market", "t10_retrieve"], "t05_reader")


def route_front_door(state: dict) -> str:
    return "end" if state.get("blocked") else "t12_planner"


def guarded(name: str, ctx: Context):
    """Run a node; on failure record it and continue with a safe value."""
    function, fallback = NODES[name]

    def run(state: dict) -> dict:
        started = time.perf_counter()
        status, error = ctx.llm.mode, ""
        try:
            update = function(state, ctx)
        except Exception as exc:
            log.exception("%s failed", name)
            status, error = "fallback", f"{type(exc).__name__}: {exc}"[:300]
            if name == "t12_planner":
                q = state["question"]
                update = {"plan": {"search": q, "official_search": f"{q} official notice",
                                   "tickers": [], "topics": [q]}, "rounds": 0}
            elif name == "t15_digger":
                update = {"rounds": state.get("rounds", 0) + 1}
            elif name == "t19_fact_check":
                update = {"report": {"summary": "Facts could not be verified.", "facts": [],
                                     "uncertain": [], "actions": []},
                          "checks": {"passed": 0, "removed": []}}
            else:
                update = dict(fallback)
        entry = {"node": name, "status": status, "error": error,
                 "seconds": round(time.perf_counter() - started, 2)}
        return {**update, "trace": [entry]}

    return run


def approval_node(ctx: Context):
    """Not wrapped in 'guarded': LangGraph's interrupt must be able to propagate."""
    def run(state: dict) -> dict:
        from langgraph.types import interrupt

        if not decision.needs_approval(state, ctx):
            update = {"decision": "not required"}
        else:
            answer = interrupt(decision.approval_request(state))
            update = decision.apply_decision(state["report"], answer)
        return {**update, "trace": [{"node": "t18_approval", "status": ctx.llm.mode, "error": "", "seconds": 0}]}

    return run


def build_graph(ctx: Context, checkpointer):
    from langgraph.graph import END, START, StateGraph

    flow = StateGraph(ArgusState)
    for name in NODES:
        flow.add_node(name, guarded(name, ctx))
    flow.add_node("t18_approval", approval_node(ctx))
    flow.add_edge(START, "t17_front_door")
    flow.add_conditional_edges("t17_front_door", route_front_door,
                               {"end": END, "t12_planner": "t12_planner"})
    for source, target in EDGES:
        flow.add_edge(source, target)
    flow.add_edge(*JOIN)
    max_rounds = ctx.config["research"]["max_rounds"]
    flow.add_conditional_edges("t14_conflicts", lambda s: detectives.evidence_gate(s, max_rounds),
                               {"t15_digger": "t15_digger", "t11_exposure": "t11_exposure"})
    flow.add_edge("t22_narrator", END)
    return flow.compile(checkpointer=checkpointer)
