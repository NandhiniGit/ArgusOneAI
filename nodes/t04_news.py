"""T04 The Newshound: today's real news. Guardrail: never a headline without its link."""
from core import tools
from core.config import settings
from core.models import ask
from core.schemas import Picks
from core.state import item
from nodes._samples import results

LIVE = True


def sample(state):
    return {"evidence": results("news", "NEWS", "news")}


def live(state):
    hits, seen = [], set()
    for hit in tools.search(state["plan"]["search"]):
        if hit.get("url") and hit["url"] not in seen:
            seen.add(hit["url"])
            hits.append(hit)
    if not hits:
        raise tools.ToolError("search returned no results")
    listing = [{"id": str(i), **h} for i, h in enumerate(hits)]
    keep = ask("t04", schema=Picks, question=state["question"], items=listing).keep
    chosen = [h for i, h in enumerate(hits) if str(i) in keep][: settings()["research"]["max_news"]]
    return {"evidence": [item(f"NEWS-{n}", "news", h["title"], h["url"], h["text"])
                         for n, h in enumerate(chosen, 1)]}
