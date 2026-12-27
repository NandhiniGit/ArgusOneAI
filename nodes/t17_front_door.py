"""T17 The Doorkeeper: who and what may come in. Guardrail: lowest access is the default."""
import re

from core.config import settings
from core.documents import ACCESS
from core.models import ask
from core.schemas import Guard

LIVE = True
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


def rules(state) -> dict:
    """Deterministic checks, applied with or without a model."""
    question = (state.get("question") or "").strip()
    role = state.get("role") if state.get("role") in ACCESS else "viewer"
    limit = settings()["security"]["max_question_chars"]
    if not question:
        return {"blocked": "Please enter a question.", "role": role}
    if len(question) > limit:
        return {"blocked": f"Question is longer than {limit} characters.", "role": role}
    if has_card_number(question) or NATIONAL_ID.search(question):
        return {"blocked": "The question contains card or ID numbers. Remove them and ask again.",
                "role": role, "question": "[removed]"}
    return {"blocked": "", "role": role, "question": PHONE.sub("[phone]", EMAIL.sub("[email]", question))}


REFUSAL = "I only investigate business and supply-chain risk questions."


def sample(state):
    out = rules(state)
    if not out["blocked"] and re.search(r"\b(joke|poem|song)\b", out["question"], re.I):
        out["blocked"] = REFUSAL
    return out


def live(state):
    out = rules(state)
    if not out["blocked"]:
        verdict = ask("t17", schema=Guard, question=out["question"], history=state.get("history", []))
        out["blocked"] = "" if verdict.business_risk else REFUSAL
    return out
