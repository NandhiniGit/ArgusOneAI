"""T21 The Storyteller: a 60-second answer. Guardrail: recommend only, never act."""
from datetime import date

from core.models import ask
from core.schemas import Report

LIVE = True


def sample(state):
    exposure = state.get("exposure", [])
    summary = ("SAMPLE ANSWER: new export limits may affect Product Alpha through ABC Semiconductor."
               if exposure else "SAMPLE ANSWER: no link to our suppliers or products was found.")
    actions = [{"action": f"Contact {e['supplier']} about delivery of parts for {e['product']}",
                "owner": "Procurement", "deadline": "24 hours", "priority": "high"} for e in exposure]
    return {"report": {"summary": summary,
                       "facts": [{"text": c["text"], "sources": [c["source"]]} for c in state.get("claims", [])[:5]],
                       "uncertain": state.get("conflicts", []) + state.get("missing", []), "actions": actions}}


def live(state):
    report = ask("t21", schema=Report, tier="strong", today=date.today().isoformat(),
                 **{k: state.get(k) for k in
                    ("question", "claims", "conflicts", "missing", "exposure", "risk", "confidence")})
    out = report.model_dump()
    # a disagreement found earlier must stay visible
    out["uncertain"] = list(dict.fromkeys(out["uncertain"] + (state.get("conflicts") or [])))
    return {"report": out}
