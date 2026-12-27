"""T09/T10: chunk, embed and search. FAISS when installed, NumPy otherwise. No pickle files."""
from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path

import numpy as np


class OpenAIEmbedder:
    def __init__(self, config: dict):
        from langchain_openai import OpenAIEmbeddings

        self.name = config["embeddings"]["model"]
        self._client = OpenAIEmbeddings(model=self.name)

    def __call__(self, texts: list[str]) -> np.ndarray:
        return np.array(self._client.embed_documents(texts), dtype="float32")


class HashEmbedder:
    """Deterministic bag-of-words vectors for offline mode and tests. Not for production."""
    name = "offline-hash"

    def __call__(self, texts: list[str]) -> np.ndarray:
        out = np.zeros((len(texts), 512), dtype="float32")
        for row, text in enumerate(texts):
            for word in re.findall(r"[a-z0-9]+", text.lower()):
                out[row, int(hashlib.md5(word.encode()).hexdigest(), 16) % 512] += 1
        return out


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


class VectorIndex:
    def __init__(self, config: dict, embedder):
        self.settings, self.embedder = config["rag"], embedder
        self.folder = Path(self.settings["index_dir"])
        self.chunks: list[dict] = []
        self.vectors: np.ndarray | None = None
        self._faiss = None

    def build(self, docs: list[dict]) -> None:
        """Embed only when documents, chunking or the embedding model change."""
        size, overlap = self.settings["chunk_size"], self.settings["chunk_overlap"]
        key = hashlib.sha256(json.dumps([docs, size, overlap, self.embedder.name], sort_keys=True)
                             .encode()).hexdigest()[:16]
        meta, data = self.folder / f"{key}.json", self.folder / f"{key}.npy"
        if meta.exists() and data.exists():
            self.chunks = json.loads(meta.read_text(encoding="utf-8"))
            self.vectors = np.load(data, allow_pickle=False)
        else:
            self.chunks = [{**{k: v for k, v in d.items() if k != "text"}, "text": f"{d['title']}\n{piece}"}
                           for d in docs for piece in split(d["text"], size, overlap)]
            if not self.chunks:
                raise ValueError("No company documents to index")
            self.vectors = _normalise(self.embedder([c["text"] for c in self.chunks]))
            self.folder.mkdir(parents=True, exist_ok=True)
            np.save(data, self.vectors, allow_pickle=False)
            meta.write_text(json.dumps(self.chunks), encoding="utf-8")
        try:
            import faiss

            self._faiss = faiss.IndexFlatIP(self.vectors.shape[1])
            self._faiss.add(self.vectors)
        except ImportError:
            self._faiss = None

    def search(self, query: str, accept, k: int) -> list[tuple[float, dict]]:
        """Return up to k accepted chunks. Filtering happens before anything is returned."""
        if self.vectors is None:
            raise RuntimeError("Index not built")
        vector = _normalise(self.embedder([query]))
        if self._faiss is not None:
            scores, ids = self._faiss.search(vector, len(self.chunks))
            ranked = zip(scores[0].tolist(), ids[0].tolist())
        else:
            scores = self.vectors @ vector[0]
            ranked = ((float(scores[i]), int(i)) for i in np.argsort(-scores))
        return [(s, self.chunks[i]) for s, i in ranked if accept(self.chunks[i])][:k]
