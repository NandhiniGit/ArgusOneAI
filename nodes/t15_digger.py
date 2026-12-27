"""T15 The Digger: ReAct loop. Guardrail: hard limit on steps per round."""
import asyncio
import json
import logging

from core import tools
from core.config import settings
from core.models import model, prompt
from core.state import item
from nodes.t06_official import is_official

LIVE = True
log = logging.getLogger(__name__)


def sample(state):
    number = state.get("rounds", 0) + 1
    note = item(f"DIG-{number}", "news", f"Sample follow-up {number}", "https://wire.example.com/follow-up",
                "Fictional follow-up: the official notice date of 1 March is repeated.", sample=True)
    return {"evidence": [note], "rounds": number}


async def investigate(question: str, gap: str, found: dict) -> str:
    from langchain.agents import create_agent

    toolset = await tools.load_tools("search", "fetch", found=found)
    agent = create_agent(model("strong"), toolset, system_prompt=prompt("t15", missing=gap))
    result = await agent.ainvoke({"messages": [("user", question)]},
                                 {"recursion_limit": settings()["research"]["recursion_limit"]})
    return str(result["messages"][-1].content)


def live(state):
    found: dict = {}
    # Only the question and the gaps are given to this agent, never company documents.
    gap = json.dumps({"missing": state.get("missing", []), "conflicts": state.get("conflicts", [])})
    try:
        asyncio.run(investigate(state["question"], gap, found))
    except Exception as exc:  # step limit or tool trouble: keep whatever was found
        if not found:
            raise
        log.warning("digger stopped early: %s", exc)
    known = {e.get("url") for e in state.get("evidence", [])}
    number = sum(e["id"].startswith("DIG-") for e in state.get("evidence", []))
    suffixes, new = settings()["research"]["official_suffixes"], []
    for url, hit in found.items():
        if url in known or len(new) >= 4:
            continue
        number += 1
        official = is_official(url, suffixes)
        new.append(item(f"DIG-{number}", "official" if official else "news", hit["title"], url,
                        hit["text"], official))
    return {"evidence": new, "rounds": state.get("rounds", 0) + 1}  # always count the round
