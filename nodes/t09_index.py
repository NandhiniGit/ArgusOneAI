"""T09 The Indexer: FAISS index. Guardrail: every chunk keeps its access label."""
from core import rag
from core.config import settings
from core.models import ask

LIVE = True


def sample(state):
    return {"index_ready": False}  # the sample retriever reads the documents directly


def live(state):
    enrich = (lambda text: ask("t09", chunk=text)) if settings()["rag"]["summarise_chunks"] else None
    rag.build(state["docs"], enrich=enrich)
    return {"index_ready": True}
