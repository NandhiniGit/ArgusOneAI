"""T20 Risk, T21 Report, T19 Fact check, T18 Approval, T22 Narrator."""
from __future__ import annotations

import logging

from argus.context import Context
from argus.schemas import Report, RiskInput, Verdict

log = logging.getLogger(__name__)


def risk_score(impact: int, probability: int, urgency: int) -> tuple[float, str]:
    score = round(0.5 * impact + 0.3 * probability + 0.2 * urgency, 1)
    return score, "High" if score >= 7 else "Medium" if score >= 4 else "Low"


def t20_risk(state: dict, ctx: Context) -> dict:
    if not state.get("exposure"):
        values = RiskInput(impact=1, probability=1, urgency=1, why="No exposure found in company documents.")
    else:
        values = ctx.llm.structured("t20", RiskInput, {k: state.get(k) for k in
                                    ("claims", "exposure", "conflicts", "company")}, tier="strong")
    score, level = risk_score(values.impact, values.probability, values.urgency)
    return {"risk": {**values.model_dump(), "score": score, "level": level}}


def t21_report(state: dict, ctx: Context) -> dict:
    report = ctx.llm.structured("t21", Report, {k: state.get(k) for k in
                                ("question", "claims", "conflicts", "missing", "exposure", "risk",
                                 "confidence")}, tier="strong")
    return {"report": report.model_dump()}


def t19_fact_check(state: dict, ctx: Context) -> dict:
    report = dict(state["report"])
    sources = {e["id"]: f"{e['text']}\n{e.get('page', '')}" for e in state.get("safe", [])}
    sources.update({d["id"]: d["text"] for d in state.get("company", [])})
    facts, removed = [], []
    for fact in report.get("facts", []):
        ok = fact["sources"] and all(s in sources for s in fact["sources"])
        (facts if ok else removed).append(fact)
    if facts:
        try:
            cited = {s: sources[s][:4000] for f in facts for s in f["sources"]}
            bad = set(ctx.llm.structured("t19", Verdict, {"facts": facts, "sources": cited},
                                         tier="strong").unsupported)
        except Exception as exc:  # cannot prove it: remove it
            log.error("fact check failed: %s", exc)
            bad = set(range(len(facts)))
        removed += [f for i, f in enumerate(facts) if i in bad]
        facts = [f for i, f in enumerate(facts) if i not in bad]
    report["facts"] = facts
    if not facts:
        report["summary"] = "There is not enough verified evidence to reach a conclusion."
        report["actions"] = []
    elif removed:
        report["summary"] = "Verified facts: " + " ".join(f["text"] for f in facts[:3])
    return {"report": report, "checks": {"passed": len(facts), "removed": [f["text"] for f in removed]}}


def needs_approval(state: dict, ctx: Context) -> bool:
    if not state["report"].get("actions"):
        return False
    risk = state["risk"]  # an unknown risk is never treated as low
    return risk["level"] == "Unknown" or risk["score"] >= ctx.config["risk"]["approval_min_score"]


def apply_decision(report: dict, decision: str) -> dict:
    """Anything other than an explicit approval removes the actions."""
    if decision == "approve":
        return {"report": report, "decision": "approve"}
    return {"report": {**report, "actions": []}, "decision": "reject"}


def approval_request(state: dict) -> dict:
    return {"risk": state["risk"], "confidence": state.get("confidence", 0),
            "summary": state["report"]["summary"], "actions": state["report"]["actions"]}


def t22_narrator(state: dict, ctx: Context) -> dict:
    trace = [{k: t[k] for k in ("node", "status")} for t in state.get("trace", [])]
    story = ctx.llm.text("t22", {"trace": trace, "confidence": state.get("confidence"),
                                 "conflicts": state.get("conflicts", []),
                                 "quarantined": state.get("quarantined", []),
                                 "rounds": state.get("rounds", 0), "decision": state.get("decision")})
    return {"story": story}
