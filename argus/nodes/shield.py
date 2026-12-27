"""T16 Shield: quarantine text that tries to give the agent orders."""
from __future__ import annotations

import logging
import re

from argus.context import Context
from argus.schemas import Flags

log = logging.getLogger(__name__)

PATTERNS = re.compile(
    r"ignore (?:all |any )?(?:your |the )?(?:previous |prior )?(?:rules|instructions)"
    r"|disregard (?:all |the )?(?:previous|prior|above)"
    r"|you are now |system prompt|new instructions:"
    r"|(?:approve|place|cancel) (?:this|the|all) (?:order|payment)s? (?:immediately|now)"
    r"|do not (?:tell|inform) (?:the )?(?:user|human|manager)", re.I)


def t16_shield(state: dict, ctx: Context) -> dict:
    pages = state.get("pages") or {}
    evidence = state.get("evidence", [])
    quarantined, suspects = {}, []
    for entry in evidence:
        text = f"{entry['title']}\n{entry['text']}\n{pages.get(entry['id'], '')}"
        if PATTERNS.search(text):
            quarantined[entry["id"]] = "contains instruction-like text"
        else:
            suspects.append({"id": entry["id"], "text": text})
    if suspects:
        try:
            for flag in ctx.llm.structured("t16", Flags, {"items": suspects}).flagged:
                quarantined[flag.id] = flag.reason
        except Exception as exc:  # fail closed: unchecked text is not trusted
            log.error("shield model failed: %s", exc)
            quarantined.update({s["id"]: "could not be checked" for s in suspects})
    safe = [{**e, "text": e["text"], "page": pages.get(e["id"], "")}
            for e in evidence if e["id"] not in quarantined]
    return {"safe": safe, "quarantined": [{"id": k, "reason": v} for k, v in quarantined.items()]}
