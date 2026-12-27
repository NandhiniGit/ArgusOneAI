"""T12 The Mastermind: search plan. Guardrail: at most 2 share symbols and 3 topics."""
import re

from core.models import ask
from core.schemas import Plan

LIVE = True


def sample(state):
    return {"plan": {"search": "semiconductor export restrictions China",
                     "official_search": "semiconductor export restrictions official notice",
                     "tickers": [], "topics": ["supplier contract", "product stock"]}, "rounds": 0}


def limit(plan: dict, question: str) -> dict:
    plan["tickers"] = [t.upper() for t in plan["tickers"] if re.fullmatch(r"[A-Za-z0-9.^-]{1,12}", t)][:2]
    plan["topics"] = plan["topics"][:3] or [question]
    return plan


def live(state):
    plan = ask("t12", schema=Plan, question=state["question"], history=state.get("history", []))
    return {"plan": limit(plan.model_dump(), state["question"]), "rounds": 0}
