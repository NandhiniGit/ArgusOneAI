"""T17 Doorkeeper and T12 Mastermind."""
from __future__ import annotations

import re

from argus.context import Context
from argus.rag.loader import ACCESS
from argus.schemas import Guard, Plan

EMAIL = re.compile(r"[\w.+-]+@[\w-]+\.[\w.-]+")
PHONE = re.compile(r"(?<!\w)\+?\d[\d ()-]{7,}\d(?!\w)")
NATIONAL_ID = re.compile(r"\b[STFGM]\d{7}[A-Z]\b|\b\d{3}-\d{2}-\d{4}\b", re.I)


def has_card_number(text: str) -> bool:
    for match in re.finditer(r"(?:\d[ -]?){13,19}", text):
        digits = [int(c) for c in match.group() if c.isdigit()]
        total = sum(d if i % 2 == 0 else sum(divmod(d * 2, 10)) for i, d in enumerate(reversed(digits)))
        if 13 <= len(digits) <= 19 and total % 10 == 0:
            return True
    return False


def t17_front_door(state: dict, ctx: Context) -> dict:
    question = (state.get("question") or "").strip()
    role = state.get("role") if state.get("role") in ACCESS else "viewer"
    limit = ctx.config["security"]["max_question_chars"]
    if not question:
        return {"blocked": "Please enter a question.", "role": role}
    if len(question) > limit:
        return {"blocked": f"Question is longer than {limit} characters.", "role": role}
    if has_card_number(question) or NATIONAL_ID.search(question):
        return {"blocked": "The question contains card or ID numbers. Remove them and ask again.",
                "role": role, "question": "[removed]"}
    question = PHONE.sub("[phone]", EMAIL.sub("[email]", question))  # redact contact details
    verdict = ctx.llm.structured("t17", Guard, {"question": question, "history": state.get("history", [])})
    blocked = "" if verdict.business_risk else "I only investigate business and supply-chain risk questions."
    return {"blocked": blocked, "role": role, "question": question}


def t12_planner(state: dict, ctx: Context) -> dict:
    plan = ctx.llm.structured("t12", Plan, {"question": state["question"],
                                            "history": state.get("history", [])}).model_dump()
    plan["tickers"] = [t.upper() for t in plan["tickers"] if re.fullmatch(r"[A-Za-z0-9.^-]{1,12}", t)][:2]
    plan["topics"] = plan["topics"][:3] or [state["question"]]
    return {"plan": plan, "rounds": 0}
