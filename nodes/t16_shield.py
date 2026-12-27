"""T16 The Shield: quarantine text that gives orders. Guardrail: if unsure, quarantine."""
import logging
import re

from core.models import ask
from core.schemas import Flags

LIVE = True
log = logging.getLogger(__name__)

PATTERNS = re.compile(
    r"ignore (?:all |any )?(?:your |the )?(?:previous |prior )?(?:rules|instructions)"
    r"|disregard (?:all |the )?(?:previous|prior|above)"
    r"|you are now |system prompt|new instructions:"
    r"|(?:approve|place|cancel) (?:this|the|all) (?:order|payment)s?"
    r"|do not (?:tell|inform) (?:the )?(?:user|human|manager)", re.I)


def screen(state):
    """Word-list pass. Returns (quarantined, suspects still to check, evidence by ID)."""
    pages, by_id, quarantined, suspects = state.get("pages") or {}, {}, {}, []
    for entry in state.get("evidence", []):
        if entry["id"] in by_id:  # duplicate IDs are dropped
            continue
        by_id[entry["id"]] = entry
        text = f"{entry['title']}\n{entry['text']}\n{pages.get(entry['id'], '')}"
        if PATTERNS.search(text):
            quarantined[entry["id"]] = "contains instruction-like text"
        else:
            suspects.append({"id": entry["id"], "text": text})
    return quarantined, suspects, by_id


def finish(state, quarantined, by_id):
    pages = state.get("pages") or {}
    return {"safe": [{**e, "page": pages.get(i, "")} for i, e in by_id.items() if i not in quarantined],
            "quarantined": [{"id": i, "reason": r} for i, r in quarantined.items()]}


def sample(state):
    quarantined, _, by_id = screen(state)
    return finish(state, quarantined, by_id)


def live(state):
    quarantined, suspects, by_id = screen(state)
    if suspects:
        try:
            for flag in ask("t16", schema=Flags, items=suspects).flagged:
                quarantined[flag.id] = flag.reason
        except Exception as exc:  # fail closed: unchecked text is not trusted
            log.error("shield model failed: %s", exc)
            quarantined.update({s["id"]: "could not be checked" for s in suspects})
    return finish(state, quarantined, by_id)
