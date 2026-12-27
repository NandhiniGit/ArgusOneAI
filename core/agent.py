"""Public interface: ask a question, stream progress, resume after human approval."""
from __future__ import annotations

import json
import os
import uuid
from datetime import datetime
from typing import Iterator

from dotenv import load_dotenv

from core.config import ROOT, settings
from core.logging_setup import setup_logging
from core.state import item


def attack_items() -> list[dict]:
    """The attack round: every file in data/attack is injected as a news article."""
    return [item(f"ATK-{n}", "news", path.stem, "", path.read_text(encoding="utf-8"))
            for n, path in enumerate(sorted((ROOT / "data/attack").glob("*.txt")), 1)]


class ArgusAgent:
    def __init__(self, offline: bool = False):
        from langgraph.checkpoint.memory import InMemorySaver

        from core.graph import build_graph

        load_dotenv(ROOT / ".env")
        setup_logging(settings())
        if not offline and not os.getenv("OPENAI_API_KEY"):
            raise RuntimeError("OPENAI_API_KEY is not set. Add it to .env or run with --offline.")
        self.graph = build_graph(offline, InMemorySaver())
        self.history: list[dict] = []  # short conversation memory, this session only
        self._thread: dict = {}

    def start(self, question: str, role: str = "viewer", attack: bool = False) -> Iterator[str]:
        """Run until the end or an approval pause, yielding finished node names."""
        self._thread = {"configurable": {"thread_id": str(uuid.uuid4())}, "recursion_limit": 60}
        payload = {"question": question, "role": role, "history": self.history[-3:]}
        if attack:
            payload["evidence"] = attack_items()
        yield from self._stream(payload)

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


def record(state: dict) -> str:
    """Save a finished run as the backup recording. Company text is not written."""
    folder = ROOT / "logs" / "recordings"
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / f"run-{datetime.now():%Y%m%d-%H%M%S}.json"
    keep = {k: v for k, v in state.items() if k not in ("docs", "company", "history")}
    path.write_text(json.dumps(keep, indent=2, default=str), encoding="utf-8")
    return str(path)
