"""T14 The Lie Detector: disagreements. Guardrail: never hide a disagreement."""
from core.models import ask
from core.schemas import Conflicts

LIVE = True


def sample(state):
    text = " ".join(c["text"] for c in state.get("claims", []))
    clash = "1 February" in text and "1 March" in text
    primary = any(e["primary"] for e in state.get("safe", []))
    return {"conflicts": ["Sources give different start dates; the official notice says 1 March."] if clash else [],
            "confidence": 70 if primary else 40, "missing": []}


def live(state):
    if not state.get("claims"):
        return {"conflicts": [], "confidence": 0, "missing": ["no verifiable claims found"]}
    primary = [e["id"] for e in state.get("safe", []) if e["primary"]]
    result = ask("t14", schema=Conflicts, tier="strong", question=state["question"], claims=state["claims"],
                 official_source_ids=primary)
    confidence = result.confidence if primary else min(result.confidence, 50)
    return {"conflicts": result.conflicts, "confidence": confidence, "missing": result.missing}
