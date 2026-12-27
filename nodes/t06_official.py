"""T06 The Badge Checker: official sources. Guardrail: no official domain means no badge."""
import logging
from urllib.parse import urlparse

from core import tools
from core.config import settings
from core.models import ask
from core.schemas import Official
from core.state import item
from nodes._samples import results

LIVE = True
log = logging.getLogger(__name__)


def is_official(url: str, suffixes: list[str]) -> bool:
    host = (urlparse(url).hostname or "").lower()
    return any(host.endswith(s) for s in suffixes)


def sample(state):
    return {"evidence": results("official", "GOV", "official", True)}


def live(state):
    suffixes = settings()["research"]["official_suffixes"]
    hits = [h for h in tools.search(state["plan"]["official_search"]) if is_official(h.get("url", ""), suffixes)]
    out = []
    for n, hit in enumerate(hits[:3], 1):
        entry = item(f"GOV-{n}", "official", hit["title"], hit["url"], hit["text"], True)
        try:  # the model explains; the domain rule alone decides
            entry["why"] = ask("t06", schema=Official, url=hit["url"], title=hit["title"]).why
        except Exception as exc:
            log.warning("no explanation for %s: %s", hit["url"], exc)
        out.append(entry)
    return {"evidence": out}
