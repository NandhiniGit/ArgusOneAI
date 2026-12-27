"""T07 The Ticker Watcher: market reaction. Guardrail: no advice, no number without a date."""
import logging
import re

from core import tools
from core.models import ask
from core.state import item

LIVE = True
log = logging.getLogger(__name__)
DATE = re.compile(r"\d{4}-\d{2}-\d{2}|\d{1,2} (?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)", re.I)


def sample(state):
    return {"evidence": []}  # no invented prices


def live(state):
    out = []
    for symbol in state["plan"]["tickers"]:
        try:
            history = tools.call("finance", "yfinance_get_price_history", symbol=symbol,
                                 period="5d", interval="1d")
        except tools.ToolError as exc:
            log.warning("price history for %s failed: %s", symbol, exc)
            continue
        try:
            news = tools.call("finance", "yfinance_get_ticker_news", symbol=symbol)
        except tools.ToolError as exc:
            log.warning("ticker news for %s failed: %s", symbol, exc)
            news = ""
        sentence = ask("t07", symbol=symbol, price_history=history[-3000:], related_news=news[:2000])
        if not DATE.search(sentence):
            log.warning("dropped undated market sentence for %s", symbol)
            continue
        out.append(item(f"MKT-{len(out) + 1}", "market", f"{symbol} price move",
                        f"https://finance.yahoo.com/quote/{symbol}", sentence))
    return {"evidence": out}
