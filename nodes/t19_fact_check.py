"""T19 The Fact Cop: remove unproven facts. Guardrail: cannot prove it? Remove it."""
import logging

from core.models import ask
from core.schemas import Verdict

LIVE = True
log = logging.getLogger(__name__)


def sources_of(state) -> dict:
    sources = {e["id"]: f"{e['text']}\n{e.get('page', '')}" for e in state.get("safe", [])}
    sources.update({d["id"]: d["text"] for d in state.get("company", [])})
    return sources


def check_ids(state):
    sources, facts, removed = sources_of(state), [], []
    for fact in state["report"].get("facts", []):
        ok = fact["sources"] and all(s in sources for s in fact["sources"])
        (facts if ok else removed).append(fact)
    return sources, facts, removed


def finish(state, facts, removed):
    report = {**state["report"], "facts": facts}
    if not facts:
        report["summary"] = "There is not enough verified evidence to reach a conclusion."
        report["actions"] = []
    elif removed:
        report["summary"] = "Verified facts: " + " ".join(f["text"] for f in facts[:3])
    return {"report": report, "checks": {"passed": len(facts), "removed": [f["text"] for f in removed]}}


def sample(state):
    _, facts, removed = check_ids(state)
    return finish(state, facts, removed)


def live(state):
    sources, facts, removed = check_ids(state)
    if facts:
        try:
            cited = {s: sources[s][:4000] for f in facts for s in f["sources"]}
            bad = set(ask("t19", schema=Verdict, tier="strong", facts=facts, sources=cited).unsupported)
        except Exception as exc:
            log.error("fact check failed: %s", exc)
            bad = set(range(len(facts)))
        removed += [f for i, f in enumerate(facts) if i in bad]
        facts = [f for i, f in enumerate(facts) if i not in bad]
    return finish(state, facts, removed)
