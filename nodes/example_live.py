"""Finished example of the pattern used by every part. Not wired into the graph."""
from core import tools
from core.models import ask
from core.schemas import Picks
from core.state import item

LIVE = True


def sample(state: dict) -> dict:
    return {"evidence": []}


def live(state: dict) -> dict:
    # 1. read what you need
    hits = tools.search(state["plan"]["search"])
    # 2. ask the model, with a schema
    best = ask("t04", schema=Picks, question=state["question"], items=hits)
    # 3. check the answer (guardrail)
    kept = [h for i, h in enumerate(hits) if str(i) in best.keep and h.get("url")]
    # 4. return only your own keys
    return {"evidence": [item(f"EX-{n}", "news", h["title"], h["url"], h["text"]) for n, h in enumerate(kept, 1)]}
