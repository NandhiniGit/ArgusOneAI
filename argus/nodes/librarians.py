"""T08 to T11: company knowledge (RAG)."""
from __future__ import annotations

from argus.context import Context
from argus.rag.loader import allowed, load_company
from argus.schemas import Links


def t08_files(state: dict, ctx: Context) -> dict:
    docs, rejected = load_company(ctx.config["rag"]["company_dir"])
    if not docs:
        raise ValueError(f"No valid company documents ({'; '.join(rejected) or 'folder is empty'})")
    return {"docs": docs}


def t09_index(state: dict, ctx: Context) -> dict:
    ctx.index.build(state.get("docs", []))
    return {"index_ready": True}


def t10_retrieve(state: dict, ctx: Context) -> dict:
    if not state.get("index_ready"):
        return {"company": []}
    role, settings, found = state["role"], ctx.config["rag"], {}

    def accept(chunk):  # expired and forbidden documents never leave the index
        return chunk["status"] != "expired" and allowed(chunk, role)

    for topic in state["plan"]["topics"]:
        results = ctx.index.search(topic, accept, settings["top_k"])
        if not results or results[0][0] < settings["min_score"]:
            better = ctx.llm.text("t10", {"query": topic})
            results += ctx.index.search(better or topic, accept, settings["top_k"])
        for _, chunk in results:
            found.setdefault((chunk["id"], chunk["text"]), chunk)
    company: dict[str, dict] = {}
    for chunk in found.values():
        doc = company.setdefault(chunk["id"], {"id": chunk["id"], "title": chunk["title"], "text": ""})
        doc["text"] = f"{doc['text']}\n{chunk['text']}".strip()
    return {"company": list(company.values())}


def t11_exposure(state: dict, ctx: Context) -> dict:
    ids = {d["id"] for d in state.get("company", [])}
    if not ids or not state.get("claims"):
        return {"exposure": []}
    links = ctx.llm.structured("t11", Links, {"question": state["question"], "claims": state["claims"],
                                              "company": state["company"]}, tier="strong").links
    # No company document ID means no link.
    return {"exposure": [link.model_dump() for link in links if ids & set(link.sources)]}
