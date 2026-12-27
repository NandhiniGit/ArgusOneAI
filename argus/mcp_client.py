"""Minimal synchronous client for public MCP servers over stdio, plus result parsing."""
from __future__ import annotations

import asyncio
import ipaddress
import logging
import os
import re
import socket
from urllib.parse import urlparse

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


class MCPTools:
    mode = "live"

    def __init__(self, config: dict):
        self.servers = config["mcp"]["servers"]
        self.timeout = config["mcp"]["timeout_seconds"]

    async def _call(self, server: str, tool: str, arguments: dict) -> str:
        from mcp import ClientSession, StdioServerParameters
        from mcp.client.stdio import stdio_client

        spec = self.servers[server]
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

    def call(self, server: str, tool: str, **arguments) -> str:
        try:
            return asyncio.run(asyncio.wait_for(self._call(server, tool, arguments), self.timeout))
        except ToolError:
            raise
        except BaseException as exc:  # includes ExceptionGroup from the transport
            if isinstance(exc, (KeyboardInterrupt, SystemExit)):
                raise
            raise ToolError(f"{server}.{tool}: {type(exc).__name__}: {exc}") from exc

    def search(self, query: str, max_results: int = 8) -> list[dict]:
        return parse_search(self.call("search", "search", query=query[:300], max_results=max_results))

    def fetch(self, url: str, max_length: int = 4000) -> str:
        if not is_public_url(url):
            raise ToolError(f"Refusing to fetch non-public URL: {url}")
        return self.call("fetch", "fetch", url=url, max_length=max_length)

    def price_history(self, symbol: str) -> str:
        return self.call("finance", "yfinance_get_price_history", symbol=symbol, period="5d", interval="1d")

    def today(self) -> str:
        return self.call("time", "get_current_time", timezone="Asia/Singapore")
