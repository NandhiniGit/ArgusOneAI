"""Public MCP servers over stdio: search, fetch, finance, time."""
from __future__ import annotations

import asyncio
import ipaddress
import logging
import os
import re
import socket
from urllib.parse import urlparse

from core.config import settings

log = logging.getLogger(__name__)


class ToolError(RuntimeError):
    pass


def is_public_url(url: str) -> bool:
    """Reject non-web and internal addresses before asking a server to fetch them."""
    parsed = urlparse(url)
    if parsed.scheme not in ("http", "https") or not parsed.hostname:
        return False
    try:
        infos = socket.getaddrinfo(parsed.hostname, None)
        return all(ipaddress.ip_address(info[4][0]).is_global for info in infos)
    except (OSError, ValueError):
        return False


def parse_search(text: str) -> list[dict]:
    """Parse the numbered result list returned by duckduckgo-mcp-server."""
    hits = []
    for block in re.split(r"(?m)^\s*\d+\.\s+", text)[1:]:
        url = re.search(r"URL:\s*(\S+)", block)
        if not url:
            continue
        summary = re.search(r"Summary:\s*(.*)", block, re.S)
        hits.append({"title": block.splitlines()[0].strip(), "url": url.group(1),
                     "text": " ".join(summary.group(1).split())[:600] if summary else ""})
    return hits


async def _call(server: str, tool: str, arguments: dict) -> str:
    from mcp import ClientSession, StdioServerParameters
    from mcp.client.stdio import stdio_client

    spec = settings()["mcp"]["servers"][server]
    # Third-party servers must not inherit our API key.
    env = {k: v for k, v in os.environ.items() if not k.upper().endswith(("_KEY", "_TOKEN", "_SECRET"))}
    params = StdioServerParameters(command=spec["command"], args=spec.get("args", []), env=env)
    async with stdio_client(params) as (read, write):
        async with ClientSession(read, write) as session:
            await session.initialize()
            result = await session.call_tool(tool, arguments)
    text = "\n".join(c.text for c in result.content if getattr(c, "type", "") == "text")
    if getattr(result, "is_error", False) or getattr(result, "isError", False):
        raise ToolError(text or f"{server}.{tool} failed")
    return text


def call(server: str, tool: str, **arguments) -> str:
    """Call one MCP tool. Any failure or empty answer raises ToolError."""
    try:
        timeout = settings()["mcp"]["timeout_seconds"]
        text = asyncio.run(asyncio.wait_for(_call(server, tool, arguments), timeout))
    except (ToolError, KeyboardInterrupt, SystemExit):
        raise
    except BaseException as exc:  # includes ExceptionGroup from the transport
        raise ToolError(f"{server}.{tool}: {type(exc).__name__}: {exc}") from exc
    if not text.strip():
        raise ToolError(f"{server}.{tool} returned nothing")
    return text


def search(query: str, max_results: int = 8) -> list[dict]:
    return parse_search(call("search", "search", query=query[:300], max_results=max_results))


def fetch(url: str, max_length: int = 4000) -> str:
    if not is_public_url(url):
        raise ToolError(f"Refusing to fetch non-public URL: {url}")
    return call("fetch", "fetch", url=url, max_length=max_length)


async def load_tools(*names: str, found: dict | None = None) -> list:
    """LangChain tools for an agent (T15). Fetch only opens URLs that search returned."""
    from langchain_core.tools import StructuredTool

    found = {} if found is None else found

    def search_tool(query: str) -> str:
        """Search the public web. Use a short query with no confidential company data."""
        try:
            hits = search(query, max_results=5)
        except ToolError as exc:
            return f"Search failed: {exc}"
        for hit in hits:
            found.setdefault(hit["url"], hit)
        return "\n".join(f"{h['title']} | {h['url']} | {h['text']}" for h in hits) or "no results"

    def fetch_tool(url: str) -> str:
        """Read one public web page. The URL must come from a search result."""
        if url not in found:
            return "Only URLs returned by search may be fetched."
        try:
            text = fetch(url, settings()["research"]["page_chars"])
        except ToolError as exc:
            return f"Fetch failed: {exc}"
        found[url]["text"] = text[:1500]
        return text

    available = {"search": search_tool, "fetch": fetch_tool}
    return [StructuredTool.from_function(available[n], name=n) for n in names]
