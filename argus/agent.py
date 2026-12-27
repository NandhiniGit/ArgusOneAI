"""Public interface: ask a question, stream progress, resume after human approval."""
from __future__ import annotations

import uuid
from typing import Iterator

from dotenv import load_dotenv

from argus.config import ROOT, load_config
from argus.context import Context
from argus.graph import build_graph
from argus.logging_setup import setup_logging


def build_context(config: dict, offline: bool) -> Context:
    from argus.rag.index import HashEmbedder, OpenAIEmbedder, VectorIndex

    if offline:
        from argus.demo import OfflineLLM, OfflineTools

        return Context(config, OfflineLLM(), OfflineTools(), VectorIndex(config, HashEmbedder()))
    from argus.llm import OpenAILLM
    from argus.mcp_client import MCPTools

    return Context(config, OpenAILLM(config), MCPTools(config), VectorIndex(config, OpenAIEmbedder(config)))


class ArgusAgent:
    def __init__(self, offline: bool = False, config_path: str | None = None):
        import os

        from langgraph.checkpoint.memory import InMemorySaver

        load_dotenv(ROOT / ".env")
        config = load_config(config_path)
        setup_logging(config)
        if not offline and not os.getenv("OPENAI_API_KEY"):
            raise RuntimeError("OPENAI_API_KEY is not set. Add it to .env or run with --offline.")
        self.graph = build_graph(build_context(config, offline), InMemorySaver())
        self.history: list[dict] = []  # short conversation memory, this session only
        self._thread: dict = {}

    def start(self, question: str, role: str = "viewer") -> Iterator[str]:
        """Run until the end or an approval pause, yielding finished node names."""
        self._thread = {"configurable": {"thread_id": str(uuid.uuid4())}, "recursion_limit": 60}
        yield from self._stream({"question": question, "role": role, "history": self.history[-3:]})

    def resume(self, decision: str) -> Iterator[str]:
        from langgraph.types import Command

        yield from self._stream(Command(resume=decision))

    def _stream(self, payload) -> Iterator[str]:
        for update in self.graph.stream(payload, self._thread, stream_mode="updates"):
            yield from (name for name in update if not name.startswith("__"))
        if not self.pending_approval() and self.state.get("report"):
            self.history.append({"question": self.state["question"],
                                 "summary": self.state["report"]["summary"]})

    @property
    def state(self) -> dict:
        return dict(self.graph.get_state(self._thread).values)

    def pending_approval(self) -> dict | None:
        for task in self.graph.get_state(self._thread).tasks:
            if task.interrupts:
                return task.interrupts[0].value
        return None
