"""T10 The Truth Fetcher: right facts only. Guardrail: check the role before returning text."""
from core import rag
from core.config import settings
from core.documents import allowed
from core.models import ask

LIVE = True


def visible(doc: dict, role: str) -> bool:
    """Expired and forbidden documents never reach the model."""
    return doc["status"] != "expired" and allowed(doc, role)


def sample(state):
    return {"company": [{k: d[k] for k in ("id", "title", "text", "supplier")}
                        for d in state.get("docs", []) if visible(d, state["role"])]}


def live(state):
    if not state.get("index_ready"):
        return {"company": []}
    config, role = settings()["rag"], state["role"]
    folder = rag.build(state["docs"])
    accept = lambda chunk: visible(chunk, role)  # noqa: E731
    found = {}
    for topic in state["plan"]["topics"]:
        results = rag.search(folder, topic, accept, config["top_k"])
        if not results or results[0][0] < config["min_score"]:  # weak: rewrite and try once more
            results += rag.search(folder, ask("t10", query=topic) or topic, accept, config["top_k"])
        for _, chunk in results:
            found.setdefault((chunk["id"], chunk["text"]), chunk)
    company = {}
    for chunk in found.values():
        doc = company.setdefault(chunk["id"], {"id": chunk["id"], "title": chunk["title"],
                                               "supplier": chunk["supplier"], "text": ""})
        doc["text"] = f"{doc['text']}\n{chunk['text']}".strip()
    return {"company": list(company.values())}
