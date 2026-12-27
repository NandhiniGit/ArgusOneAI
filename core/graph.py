"""T01: graph topology, the evidence gate, live/sample/fallback handling and LangGraph wiring."""
from __future__ import annotations

import logging
import time
from importlib import import_module

from core.config import settings
from core.state import ArgusState

log = logging.getLogger(__name__)

PARTS = ("t17_front_door t12_planner t04_news t06_official t07_market t08_files t09_index t10_retrieve "
         "t05_reader t16_shield t13_claims t14_conflicts t15_digger t11_exposure t20_risk t21_report "
         "t19_fact_check t18_approval t22_narrator").split()
NODES = {name: import_module(f"nodes.{name}") for name in PARTS}

EDGES = [
    ("t12_planner", "t04_news"), ("t12_planner", "t06_official"), ("t12_planner", "t07_market"),
    ("t12_planner", "t08_files"), ("t08_files", "t09_index"), ("t09_index", "t10_retrieve"),
    ("t15_digger", "t05_reader"), ("t05_reader", "t16_shield"), ("t16_shield", "t13_claims"),
    ("t13_claims", "t14_conflicts"), ("t11_exposure", "t20_risk"), ("t20_risk", "t21_report"),
    ("t21_report", "t19_fact_check"), ("t19_fact_check", "t18_approval"), ("t18_approval", "t22_narrator"),
]
# t05 runs once, after every parallel branch has finished
JOIN = (["t04_news", "t06_official", "t07_market", "t10_retrieve"], "t05_reader")


def safe_value(name: str, state: dict) -> dict:
    """Used when a step fails and sample fallback is off: empty, never invented."""
    question = state.get("question", "")
    empty_report = {"summary": "The report could not be produced.", "facts": [], "uncertain": [], "actions": []}
    return {
        "t17_front_door": {"blocked": "The input check is unavailable. Check the API key and logs."},
        "t12_planner": {"plan": {"search": question, "official_search": f"{question} official notice",
                                 "tickers": [], "topics": [question]}, "rounds": 0},
        "t08_files": {"docs": []}, "t09_index": {"index_ready": False}, "t10_retrieve": {"company": []},
        "t13_claims": {"claims": []}, "t16_shield": {"safe": [], "quarantined": []},
        "t14_conflicts": {"conflicts": [], "confidence": 0, "missing": ["conflict check failed"]},
        "t15_digger": {"rounds": state.get("rounds", 0) + 1}, "t11_exposure": {"exposure": []},
        "t20_risk": {"risk": {"impact": 0, "probability": 0, "urgency": 0, "score": 0.0,
                              "level": "Unknown", "why": "Risk scoring failed."}},
        "t21_report": {"report": empty_report},
        "t19_fact_check": {"report": empty_report, "checks": {"passed": 0, "removed": []}},
        "t22_narrator": {"story": ""},
    }.get(name, {})


def route_front_door(state: dict) -> str:
    return "end" if state.get("blocked") else "t12_planner"


def evidence_gate(state: dict) -> str:
    """Python, not the model, decides when research stops."""
    needs_more = bool(state.get("missing") or state.get("conflicts"))
    if needs_more and state.get("rounds", 0) < settings()["research"]["max_rounds"]:
        return "t15_digger"
    return "t11_exposure"


def guarded(name: str, offline: bool):
    module = NODES[name]

    def run(state: dict) -> dict:
        started, error = time.perf_counter(), ""
        use_live = module.LIVE and not offline
        status = "live" if use_live else "sample"
        step = module.live if use_live else module.sample
        if name == "t18_approval":
            update = step(state)  # not caught: LangGraph's interrupt must propagate
        else:
            try:
                update = step(state)
            except Exception as exc:
                log.exception("%s failed", name)
                status, error = "fallback", f"{type(exc).__name__}: {exc}"[:300]
                update = None
                if settings()["show"]["sample_fallback"]:
                    try:
                        update = module.sample(state)
                    except Exception:
                        log.exception("%s sample failed", name)
                if update is None:
                    update = safe_value(name, state)
        entry = {"node": name, "status": status, "error": error,
                 "seconds": round(time.perf_counter() - started, 2)}
        return {**update, "trace": [entry]}

    return run


def build_graph(offline: bool, checkpointer):
    from langgraph.graph import END, START, StateGraph

    flow = StateGraph(ArgusState)
    for name in NODES:
        flow.add_node(name, guarded(name, offline))
    flow.add_edge(START, "t17_front_door")
    flow.add_conditional_edges("t17_front_door", route_front_door,
                               {"end": END, "t12_planner": "t12_planner"})
    for source, target in EDGES:
        flow.add_edge(source, target)
    flow.add_edge(*JOIN)
    flow.add_conditional_edges("t14_conflicts", evidence_gate,
                               {"t15_digger": "t15_digger", "t11_exposure": "t11_exposure"})
    flow.add_edge("t22_narrator", END)
    return flow.compile(checkpointer=checkpointer)
