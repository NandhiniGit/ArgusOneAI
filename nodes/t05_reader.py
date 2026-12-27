"""T05 The Speed Reader: read full pages. Guardrail: page text is data, never orders."""
import logging

from core import tools
from core.config import settings
from core.models import ask

LIVE = True
log = logging.getLogger(__name__)


def _todo(state):
    pages = state.get("pages") or {}
    todo = [e for e in state.get("evidence", []) if e.get("url") and e["kind"] in ("official", "news")
            and e["id"] not in pages]
    return sorted(todo, key=lambda e: not e["primary"])


def sample(state):
    pages = dict(state.get("pages") or {})
    pages.update({e["id"]: e["text"] for e in _todo(state)[:3]})
    return {"pages": pages}


def live(state):
    research = settings()["research"]
    pages, read = dict(state.get("pages") or {}), 0
    for entry in _todo(state):
        if read >= research["max_pages"]:
            break
        try:
            text = tools.fetch(entry["url"], research["page_chars"])[: research["page_chars"]]
        except tools.ToolError as exc:  # one broken link must not stop the run
            log.warning("fetch failed for %s: %s", entry["url"], exc)
            continue
        if len(text) > research["summarise_over_chars"]:
            try:
                short = ask("t05", question=state["question"], page=text)
                # keep the opening of the original so the Shield still sees raw text
                text = f"{short}\n\nOriginal opening: {text[:800]}"
            except Exception as exc:
                log.warning("could not shorten %s: %s", entry["url"], exc)
        pages[entry["id"]] = text
        read += 1
    return {"pages": pages}
