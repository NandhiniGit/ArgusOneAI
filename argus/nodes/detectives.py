"""T13 Claim Hunter, T14 Lie Detector, T15 Digger and the T01 evidence gate."""
from __future__ import annotations

from argus.context import Context
from argus.nodes.scouts import is_official, item, research_id
from argus.schemas import Claims, Conflicts


def t13_claims(state: dict, ctx: Context) -> dict:
    safe, company = state.get("safe", []), state.get("company", [])
    valid = {e["id"] for e in safe} | {d["id"] for d in company}
    if not valid:
        return {"claims": []}
    claims = ctx.llm.structured("t13", Claims, {"question": state["question"], "evidence": safe,
                                                "company": company}).claims
    return {"claims": [c.model_dump() for c in claims if c.source in valid]}


def t14_conflicts(state: dict, ctx: Context) -> dict:
    if not state.get("claims"):
        return {"conflicts": [], "confidence": 0, "missing": ["no verifiable claims found"]}
    primary = [e["id"] for e in state.get("safe", []) if e["primary"]]
    result = ctx.llm.structured("t14", Conflicts, {"question": state["question"], "claims": state["claims"],
                                                   "official_source_ids": primary}, tier="strong")
    confidence = result.confidence if primary else min(result.confidence, 50)
    return {"conflicts": result.conflicts, "confidence": confidence, "missing": result.missing}


def evidence_gate(state: dict, max_rounds: int) -> str:
    """Python, not the model, decides when research stops."""
    needs_more = bool(state.get("missing") or state.get("conflicts"))
    return "t15_digger" if needs_more and state.get("rounds", 0) < max_rounds else "t11_exposure"


def t15_digger(state: dict, ctx: Context) -> dict:
    research, found = ctx.config["research"], {}

    def search(query: str) -> str:
        """Search the public web. Input: a short query with no confidential company data."""
        hits = ctx.tools.search(query, max_results=5)
        for hit in hits:
            found.setdefault(hit["url"], hit)
        return "\n".join(f"{h['title']} | {h['url']} | {h['text']}" for h in hits) or "no results"

    def fetch(url: str) -> str:
        """Read one public web page. Input: a URL returned by search."""
        if url not in found:
            return "Only URLs returned by search may be fetched."
        text = ctx.tools.fetch(url, research["page_chars"])
        found[url]["text"] = text[:1500]
        return text

    try:
        # Only public evidence gaps are sent; company documents never reach this agent.
        ctx.llm.react("t15", {"question": state["question"], "missing": state.get("missing", []),
                              "conflicts": state.get("conflicts", [])},
                      {"search": search, "fetch": fetch}, research["react_max_steps"])
        new = []
        for url, hit in list(found.items())[:4]:
            official = is_official(url, research["official_suffixes"])
            entry = item("DIG", 0, "official" if official else "news", hit["title"], url, hit["text"], official)
            entry["id"] = research_id(url)
            new.append(entry)
    finally:
        rounds = state.get("rounds", 0) + 1
    return {"evidence": new, "rounds": rounds}
