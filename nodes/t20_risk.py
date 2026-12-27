"""T20 The Risk Dial: one clear score. Guardrail: Python does the maths, not the model."""
from core.models import ask
from core.schemas import RiskInput

LIVE = True


def risk_score(impact: int, probability: int, urgency: int) -> tuple[float, str]:
    score = round(0.5 * impact + 0.3 * probability + 0.2 * urgency, 1)
    return score, "High" if score >= 7 else "Medium" if score >= 4 else "Low"


def _result(impact, probability, urgency, why):
    score, level = risk_score(impact, probability, urgency)
    return {"risk": {"impact": impact, "probability": probability, "urgency": urgency,
                     "score": score, "level": level, "why": why}}


def sample(state):
    if not state.get("exposure"):
        return _result(1, 1, 1, "No exposure found in company documents.")
    return _result(9, 7, 8, "Sample values.")


def live(state):
    if not state.get("exposure"):
        return sample(state)
    v = ask("t20", schema=RiskInput, tier="strong",
            **{k: state.get(k) for k in ("claims", "exposure", "conflicts", "company")})
    return _result(v.impact, v.probability, v.urgency, v.why)
