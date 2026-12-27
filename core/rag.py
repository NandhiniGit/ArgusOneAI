"""Vector index. LangChain FAISS when installed (normal setup); a small NumPy index otherwise."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

import numpy as np

from core import models
from core.config import settings


def split(text: str, size: int, overlap: int) -> list[str]:
    """Paragraph-aware splitter."""
    chunks, current = [], ""
    for paragraph in filter(None, (p.strip() for p in text.split("\n\n"))):
        if current and len(current) + len(paragraph) + 2 > size:
            chunks.append(current)
            current = current[-overlap:] if overlap else ""
        current = f"{current}\n\n{paragraph}".strip()
        while len(current) > size:
            chunks.append(current[:size])
            current = current[size - overlap:]
    return chunks + [current] if current else chunks


def _normalise(vectors: np.ndarray) -> np.ndarray:
    return vectors / np.clip(np.linalg.norm(vectors, axis=1, keepdims=True), 1e-9, None)


def _folder(docs: list[dict], size: int) -> Path:
    key = json.dumps([docs, size, settings()["rag"], settings()["embeddings"]["model"]], sort_keys=True)
    return Path(settings()["rag"]["index_dir"]) / hashlib.sha256(key.encode()).hexdigest()[:16]


def _faiss():
    try:
        import faiss  # noqa: F401
        from langchain_community.vectorstores import FAISS
        from langchain_core.documents import Document
        from langchain_text_splitters import RecursiveCharacterTextSplitter
    except ImportError:
        return None
    return FAISS, Document, RecursiveCharacterTextSplitter


def build(docs: list[dict], chunk_size: int | None = None, enrich=None) -> Path:
    """Split, label and save the index. Returns its folder; unchanged input is not re-embedded."""
    rag = settings()["rag"]
    size = chunk_size or rag["chunk_size"]
    overlap = min(rag["chunk_overlap"], size // 4)
    folder = _folder(docs, size)
    if (folder / "index.faiss").exists() or (folder / "chunks.json").exists():
        return folder
    meta = [{k: v for k, v in d.items() if k != "text"} for d in docs]  # every chunk keeps its labels
    library = _faiss()
    if library:
        FAISS, Document, Splitter = library
        chunks = Splitter(chunk_size=size, chunk_overlap=overlap).split_documents(
            [Document(page_content=d["text"], metadata=m) for d, m in zip(docs, meta)])
    else:
        chunks = [{**m, "text": piece} for d, m in zip(docs, meta) for piece in split(d["text"], size, overlap)]
    if not chunks:
        raise ValueError("No company documents to index")

    def content(title: str, text: str) -> str:
        summary = f"{enrich(text)}\n" if enrich else ""
        return f"{title}\n{summary}{text}"

    folder.mkdir(parents=True, exist_ok=True)
    if library:
        for chunk in chunks:
            chunk.page_content = content(chunk.metadata["title"], chunk.page_content)
        FAISS.from_documents(chunks, models.embeddings()).save_local(str(folder))
    else:
        for chunk in chunks:
            chunk["text"] = content(chunk["title"], chunk["text"])
        vectors = np.array(models.embeddings().embed_documents([c["text"] for c in chunks]), dtype="float32")
        np.save(folder / "vectors.npy", vectors, allow_pickle=False)
        (folder / "chunks.json").write_text(json.dumps(chunks), encoding="utf-8")
    return folder


def search(folder: Path, query: str, accept, k: int) -> list[tuple[float, dict]]:
    """Up to k (similarity, chunk) pairs. Forbidden chunks are filtered before anything is returned."""
    library = _faiss()
    if library and (folder / "index.faiss").exists():
        # Safe only because this process wrote the index; never point index_dir at untrusted files.
        store = library[0].load_local(str(folder), models.embeddings(), allow_dangerous_deserialization=True)
        hits = store.similarity_search_with_score(query, k=store.index.ntotal)
        ranked = [(1 - float(d) / 2, {**doc.metadata, "text": doc.page_content}) for doc, d in hits]
    else:
        chunks = json.loads((folder / "chunks.json").read_text(encoding="utf-8"))
        matrix = np.load(folder / "vectors.npy", allow_pickle=False)
        vector = np.array(models.embeddings().embed_query(query), dtype="float32")
        norms = np.clip(np.linalg.norm(matrix, axis=1) * np.linalg.norm(vector), 1e-9, None)
        ranked = sorted(zip((matrix @ vector / norms).tolist(), chunks), key=lambda pair: -pair[0])
    return [(score, chunk) for score, chunk in ranked if accept(chunk)][:k]
