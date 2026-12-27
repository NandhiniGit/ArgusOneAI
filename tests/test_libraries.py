"""Checks against the real libraries. Skipped if they are not installed; run these after setup."""
import pytest


def test_real_langgraph_pause_and_resume(monkeypatch):
    pytest.importorskip("langgraph")
    from core.agent import ArgusAgent
    from nodes import t18_approval

    monkeypatch.undo()  # use the real interrupt()

    def real(payload):
        from langgraph.types import interrupt
        return interrupt(payload)

    monkeypatch.setattr(t18_approval, "ask_human", real)
    agent = ArgusAgent(offline=True)
    list(agent.start("Do new chip export limits affect our suppliers?", "analyst"))
    assert agent.pending_approval()
    list(agent.resume("reject"))
    assert agent.state["decision"] == "reject" and agent.state["report"]["actions"] == []
    assert agent.state["rounds"] == 2 and agent.state["story"]


def test_real_faiss_index(monkeypatch):
    for name in ("faiss", "langchain_community", "langchain_text_splitters"):
        pytest.importorskip(name)
    from langchain_core.embeddings import DeterministicFakeEmbedding

    from core import models, rag

    monkeypatch.setattr(models, "embeddings", lambda: DeterministicFakeEmbedding(size=32))
    docs = [{"id": "D1", "title": "t", "text": "stock report", "status": "current", "access": "viewer",
             "supplier": "s"}]
    hits = rag.search(rag.build(docs), "stock", lambda c: c["access"] == "viewer", 2)
    assert hits[0][1]["id"] == "D1"
