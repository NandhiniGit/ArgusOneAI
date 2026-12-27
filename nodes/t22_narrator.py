"""T22 The Narrator: what ARGUS just did. Guardrail: tell only what the trace shows."""
from collections import Counter

from core.models import ask

LIVE = True


def counts(state) -> dict:
    found = Counter(t["status"] for t in state.get("trace", []))
    return {key: found.get(key, 0) for key in ("live", "sample", "fallback")}


def sample(state):
    c = counts(state)
    return {"story": f"Case closed: {c['live']} live, {c['sample']} sample and {c['fallback']} fallback steps. "
                     f"{len(state.get('quarantined', []))} item(s) locked up, "
                     f"{state.get('rounds', 0)} extra research round(s)."}


def live(state):
    story = ask("t22", counts=counts(state), trace=[{"node": t["node"], "status": t["status"]}
                                                   for t in state.get("trace", [])],
                confidence=state.get("confidence"), conflicts=state.get("conflicts", []),
                quarantined=state.get("quarantined", []), rounds=state.get("rounds", 0),
                decision=state.get("decision"))
    return {"story": story}
