"""T18 The Big Red Button: wait for a human. Guardrail: no click means no action."""
import logging

from core.config import settings
from core.models import ask

LIVE = True
log = logging.getLogger(__name__)


def ask_human(payload: dict) -> str:
    from langgraph.types import interrupt

    return interrupt(payload)  # pauses the graph


def needs_approval(state) -> bool:
    if not state["report"].get("actions"):
        return False
    risk = state["risk"]  # an unknown risk is never treated as low
    return risk["level"] == "Unknown" or risk["score"] >= settings()["risk"]["approval_min_score"]


def _decide(state, summary: str):
    report = state["report"]
    answer = ask_human({"risk": state["risk"], "confidence": state.get("confidence", 0),
                        "summary": summary, "actions": report["actions"]})
    if answer == "approve":
        return {"report": report, "decision": "approve"}
    return {"report": {**report, "actions": []}, "decision": "reject"}


def sample(state):
    if not needs_approval(state):
        return {"decision": "not required"}
    return _decide(state, state["report"]["summary"])


def live(state):
    if not needs_approval(state):
        return {"decision": "not required"}
    try:
        summary = ask("t18", summary=state["report"]["summary"], risk=state["risk"],
                      actions=state["report"]["actions"])
    except Exception as exc:  # the pause must happen even if the model is down
        log.warning("approval summary failed: %s", exc)
        summary = state["report"]["summary"]
    return _decide(state, summary)
