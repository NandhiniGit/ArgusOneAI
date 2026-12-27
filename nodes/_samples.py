"""Fictional search results used by sample()."""
import json

from core.config import ROOT
from core.state import item


def results(key: str, prefix: str, kind: str, primary: bool = False) -> list[dict]:
    hits = json.loads((ROOT / "data/samples/search.json").read_text(encoding="utf-8"))[key]
    return [item(f"{prefix}-{n}", kind, h["title"], h["url"], h["text"], primary, True)
            for n, h in enumerate(hits, 1)]
