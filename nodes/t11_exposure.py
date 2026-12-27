"""T11 The Link Finder: news to suppliers and products. Guardrail: no document ID means no link."""
from core.models import ask
from core.schemas import Links

LIVE = True


def sample(state):
    ids = [d["id"] for d in state.get("company", [])
           if "ABC Semiconductor" in d["text"] and "Product Alpha" in d["text"]]
    return {"exposure": [{"supplier": "ABC Semiconductor", "product": "Product Alpha",
                          "why": "A current company document names this supplier and product.",
                          "sources": ids}] if ids and state.get("claims") else []}


def live(state):
    ids = {d["id"] for d in state.get("company", [])}
    if not ids or not state.get("claims"):
        return {"exposure": []}
    links = ask("t11", schema=Links, tier="strong", question=state["question"], claims=state["claims"],
                company=state["company"]).links
    out = []
    for link in links:
        sources = [s for s in link.sources if s in ids or any(c["source"] == s for c in state["claims"])]
        if ids & set(sources):
            out.append({**link.model_dump(), "sources": sources})
    return {"exposure": out}
