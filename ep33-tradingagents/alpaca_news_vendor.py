"""Historical news for TradingAgents from the Alpaca (Benzinga) news API, registered as vendor "alpaca".

yfinance news is empty for past dates, so the stock firm was news-blind in the first run (VERDICT.md).
Alpaca keeps Benzinga history back to 2015. Look-ahead guard: nothing published after 16:00 ET on the
trade date (the decision is made at the Friday close). The framework's tools already clamp end_date to
the trade date; this adds the intraday cutoff.

Credentials: read-only market-data keys from ALPACA_KEY / ALPACA_SECRET or ~/.alpaca/credentials. No order path is
reachable from here.

Usage: import this module before building the graph, and set the news vendor to "alpaca,yfinance"
(alpaca serves news; yfinance still serves insider transactions, which share the news_data category).
"""
import os
from datetime import datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

import requests

from tradingagents.dataflows.config import get_config
from tradingagents.dataflows.router import VENDOR_METHODS

NEWS_URL = "https://data.alpaca.markets/v1beta1/news"
CREDS_PATH = Path.home() / ".alpaca" / "credentials"
ET = ZoneInfo("America/New_York")


def _creds():
    key, secret = os.getenv("ALPACA_KEY"), os.getenv("ALPACA_SECRET")
    if not (key and secret) and CREDS_PATH.exists():
        for line in CREDS_PATH.read_text().splitlines():
            k, _, v = line.strip().partition("=")
            if k.strip() == "ALPACA_KEY" and not key:
                key = v.strip()
            elif k.strip() == "ALPACA_SECRET" and not secret:
                secret = v.strip()
    if not (key and secret):
        raise RuntimeError(f"Alpaca credentials not found (env or {CREDS_PATH})")
    return key, secret


def _cutoff(day):
    """16:00 ET on `day` (YYYY-MM-DD), in UTC RFC3339."""
    close = datetime.strptime(day, "%Y-%m-%d").replace(hour=16, tzinfo=ET)
    return close.astimezone(ZoneInfo("UTC")).strftime("%Y-%m-%dT%H:%M:%SZ")


def fetch(start_date, end_date, limit, symbols=None):
    """Newest-first articles published in [start_date 00:00 ET, end_date 16:00 ET]."""
    key, secret = _creds()
    start = datetime.strptime(start_date, "%Y-%m-%d").replace(tzinfo=ET).astimezone(ZoneInfo("UTC"))
    params = {"start": start.strftime("%Y-%m-%dT%H:%M:%SZ"), "end": _cutoff(end_date),
              "limit": min(limit, 50), "sort": "desc", "include_content": "false"}
    if symbols:
        params["symbols"] = symbols
    r = requests.get(NEWS_URL, params=params, timeout=20,
                     headers={"APCA-API-KEY-ID": key, "APCA-API-SECRET-KEY": secret})
    r.raise_for_status()
    return r.json().get("news", [])[:limit]


def _format(articles):
    out = ""
    for a in articles:
        out += f"### {a.get('headline', '').strip()} (source: {a.get('source') or 'benzinga'}, {a.get('created_at', '')[:16]})\n"
        if (a.get("summary") or "").strip():
            out += a["summary"].strip() + "\n"
        out += "\n"
    return out


def get_news_alpaca(ticker, start_date, end_date):
    arts = fetch(start_date, end_date, get_config()["news_article_limit"], symbols=ticker)
    if not arts:
        return f"<No Alpaca/Benzinga news for {ticker} from {start_date} to {end_date}>"
    return f"## {ticker} News, from {start_date} to {end_date} (up to 16:00 ET):\n\n{_format(arts)}"


def get_global_news_alpaca(as_of_date, look_back_days=None, limit=None):
    cfg = get_config()
    look_back_days = look_back_days or cfg["global_news_lookback_days"]
    limit = limit or cfg["global_news_article_limit"]
    start = (datetime.strptime(as_of_date, "%Y-%m-%d") - timedelta(days=look_back_days)).strftime("%Y-%m-%d")
    arts = fetch(start, as_of_date, limit)
    if not arts:
        return f"<No Alpaca/Benzinga market news from {start} to {as_of_date}>"
    return f"## Market news, from {start} to {as_of_date} (up to 16:00 ET):\n\n{_format(arts)}"


VENDOR_METHODS["get_news"]["alpaca"] = get_news_alpaca
VENDOR_METHODS["get_global_news"]["alpaca"] = get_global_news_alpaca
