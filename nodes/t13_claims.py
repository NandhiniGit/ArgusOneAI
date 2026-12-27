"""T13 The Claim Hunter: checkable facts. Guardrail: safe evidence only."""
from core.models import ask
from core.schemas import Claims

LIVE = True


def sample(state):
    claims = [{"text": e["text"], "source": e["id"]} for e in state.get("safe", [])]
    claims += [{"text": d["text"].split("\n")[0], "source": d["id"]} for d in state.get("company", [])]
    return {"claims": claims}


def live(state):
    safe, company = state.get("safe", []), state.get("company", [])
    valid = {e["id"] for e in safe} | {d["id"] for d in company}
    if not valid:
        return {"claims": []}
    claims = ask("t13", schema=Claims, question=state["question"], evidence=safe, company=company).claims
    return {"claims": [c.model_dump() for c in claims if c.source in valid]}  # no invented IDs
