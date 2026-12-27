"""T04 to T07: external research through MCP. Everything returned here is untrusted."""
from __future__ import annotations

import hashlib
import logging
from urllib.parse import urlparse

from argus.context import Context
from argus.mcp_client import ToolError
from argus.schemas import Picks

log = logging.getLogger(__name__)


def item(prefix: str, n: int, kind: str, title: str, url: str, text: str, primary=False) -> dict:
    return {"id": f"{prefix}-{n}", "kind": kind, "title": title, "url": url, "text": text, "primary": primary}


def is_official(url: str, suffixes: list[str]) -> bool:
    host = (urlparse(url).hostname or "").lower()
    return any(host.endswith(s) for s in suffixes)


def t04_news(state: dict, ctx: Context) -> dict:
    hits, seen = [], set()
    for hit in ctx.tools.search(state["plan"]["search"]):
        if hit.get("url") and hit["url"] not in seen:  # never a headline without its link
            seen.add(hit["url"])
            hits.append(hit)
    if not hits:
        raise ToolError("search returned no results")
    listing = [{"id": str(i), **h} for i, h in enumerate(hits)]
    keep = ctx.llm.structured("t04", Picks, {"question": state["question"], "items": listing}).keep
    chosen = [h for i, h in enumerate(hits) if str(i) in keep][: ctx.config["research"]["max_news"]]
    return {"evidence": [item("NEWS", n, "news", h["title"], h["url"], h["text"])
                         for n, h in enumerate(chosen, 1)]}


def t06_official(state: dict, ctx: Context) -> dict:
    suffixes = ctx.config["research"]["official_suffixes"]
    hits = [h for h in ctx.tools.search(state["plan"]["official_search"]) if is_official(h.get("url", ""), suffixes)]
    return {"evidence": [item("GOV", n, "official", h["title"], h["url"], h["text"], True)
                         for n, h in enumerate(hits[:3], 1)]}


def t07_market(state: dict, ctx: Context) -> dict:
    out = []
    for symbol in state["plan"]["tickers"]:
        try:
            history = ctx.tools.price_history(symbol)
            sentence = ctx.llm.text("t07", {"symbol": symbol, "price_history": history[-3000:]})
        except ToolError as exc:
            log.warning("market data for %s failed: %s", symbol, exc)
            continue
        out.append(item("MKT", len(out) + 1, "market", f"{symbol} price move",
                        f"https://finance.yahoo.com/quote/{symbol}", sentence))
    return {"evidence": out}


def t05_reader(state: dict, ctx: Context) -> dict:
    research = ctx.config["research"]
    pages = dict(state.get("pages") or {})
    todo = [e for e in state.get("evidence", []) if e["kind"] in ("official", "news") and e["id"] not in pages]
    todo.sort(key=lambda e: not e["primary"])
    read = 0
    for entry in todo:
        if read >= research["max_pages"]:
            break
        try:
            pages[entry["id"]] = ctx.tools.fetch(entry["url"], research["page_chars"])[: research["page_chars"]]
            read += 1
        except ToolError as exc:  # one broken link must not stop the run
            log.warning("fetch failed for %s: %s", entry["url"], exc)
    return {"pages": pages}


def research_id(url: str) -> str:
    return "DIG-" + hashlib.sha256(url.encode()).hexdigest()[:6]
