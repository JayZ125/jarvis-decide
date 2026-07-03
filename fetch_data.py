#!/usr/bin/env python3
"""fetch_data.py — Pull real-time stock data for one ticker.

US-stocks: 3 Finnhub endpoints in parallel (quote + profile + metric).
HK / A-share: 1 Tencent endpoint, parse GBK response.

Usage:
  export FINNHUB_KEY=<your-key>     # https://finnhub.io/dashboard
  python3 fetch_data.py NVDA        # US
  python3 fetch_data.py 0700.HK     # HK (Tencent)
  python3 fetch_data.py 600519.SS   # A-share (Tencent)

Output: JSON to stdout. Schema:
  {ticker, name, industry, currency, price, prevClose, open,
   dayHigh, dayLow, volume, change, changePct, high52w, low52w,
   pe, peFwd, pb, ps, beta, roe, roa, profitMargin, opMargin,
   divYield, revGrowth, epsGrowth}

Required env var: FINNHUB_KEY (only for US tickers)
"""
import json
import os
import re
import sys
import urllib.request
import urllib.error
from concurrent.futures import ThreadPoolExecutor

# === Config ===
# API key MUST come from environment. Get one free at https://finnhub.io/dashboard
# (60 calls/min free tier, enough for personal use).
FINNHUB_BASE = "https://finnhub.io/api/v1"
TENCENT_BASE = "https://qt.gtimg.cn/q={prefix}{sym}"


def _get_finnhub_key():
    key = os.environ.get("FINNHUB_KEY", "").strip()
    if not key:
        sys.stderr.write(
            "ERROR: FINNHUB_KEY env var not set.\n"
            "  Sign up at https://finnhub.io/dashboard (free) and:\n"
            "    export FINNHUB_KEY=<your-key>\n"
        )
        sys.exit(2)
    return key


def detect_market(ticker):
    if ticker.endswith(".HK"): return "hk"
    if ticker.endswith(".SS"): return "sh"
    if ticker.endswith(".SZ"): return "sz"
    if ticker.endswith(".BJ"): return "bj"
    return "us"


def _get(url, timeout=10):
    req = urllib.request.Request(url, headers={"User-Agent": "jarvis-decide/1.0"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read().decode("utf-8", errors="replace")


def _safe_num(v):
    try:
        if v is None or v == "" or v == "0":
            return None
        f = float(v)
        return f if f == f else None  # NaN check
    except (ValueError, TypeError):
        return None


def fetch_finnhub(ticker):
    """US: 3 endpoints in parallel → merged record."""
    finnhub_key = _get_finnhub_key()

    def call(path):
        return _get(f"{FINNHUB_BASE}{path}?symbol={ticker}&token={finnhub_key}")

    with ThreadPoolExecutor(max_workers=3) as ex:
        f_quote = ex.submit(call, "/quote")
        f_profile = ex.submit(call, "/stock/profile2")
        f_metric = ex.submit(call, "/stock/metric?metric=all")
        try:
            quote = json.loads(f_quote.result())
        except Exception as e:
            raise ValueError(f"Finnhub /quote: {e}")
        if not quote.get("c"):
            raise ValueError(f"Finnhub: no quote for {ticker}")

    try:
        profile = json.loads(f_profile.result())
    except Exception:
        profile = {}
    try:
        m = json.loads(f_metric.result()).get("metric", {})
    except Exception:
        m = {}

    return {
        "source": "Finnhub",
        "ticker": ticker,
        "name": profile.get("name") or ticker,
        "industry": profile.get("finnhubIndustry") or profile.get("industry"),
        "country": profile.get("country"),
        "currency": profile.get("currency") or "USD",
        "weburl": profile.get("weburl"),
        "price": quote["c"],
        "prevClose": quote.get("pc"),
        "open": quote.get("o"),
        "dayHigh": quote.get("h"),
        "dayLow": quote.get("l"),
        "volume": quote.get("v"),
        "change": quote.get("d"),
        "changePct": quote.get("dp"),
        "high52w": _safe_num(m.get("52WeekHigh")),
        "low52w": _safe_num(m.get("52WeekLow")),
        "pe": _safe_num(m.get("peBasicExtraTTM")),
        "peFwd": _safe_num(m.get("peNormalizedAnnual")),
        "pb": _safe_num(m.get("pb")),
        "ps": _safe_num(m.get("psTTM")),
        "beta": _safe_num(m.get("beta")),
        "roe": _safe_num(m.get("roeTTM")),
        "roa": _safe_num(m.get("roaTTM")),
        "profitMargin": _safe_num(m.get("netProfitMarginTTM")),
        "opMargin": _safe_num(m.get("operatingMarginTTM")),
        "divYield": _safe_num(m.get("dividendYieldIndicatedAnnual")),
        "revGrowth": _safe_num(m.get("revenueGrowthTTMYoy")),
        "epsGrowth": _safe_num(m.get("epsGrowthTTMYoy")),
    }


def fetch_tencent(ticker):
    """HK / A-share: 1 endpoint, parse GBK response."""
    sym = ticker
    market = detect_market(ticker)
    if ticker.endswith(".HK"):
        sym = ticker[:-3]
    elif ticker.endswith((".SS", ".SZ", ".BJ")):
        sym = ticker[:-3]
    if sym.isdigit():
        if market == "hk":
            sym = sym.zfill(5)
        elif market in ("sh", "sz", "bj"):
            sym = sym.zfill(6)
    prefix = {"us": "us", "hk": "hk", "sh": "sh", "sz": "sz", "bj": "bj"}[market]
    url = f"{TENCENT_BASE.format(prefix=prefix, sym=sym)}"

    raw = _get(url).encode("utf-8", errors="replace")
    try:
        text = raw.decode("gb18030")
    except UnicodeDecodeError:
        text = raw.decode("utf-8", errors="replace")

    m = re.search(r'="([^"]+)"', text)
    if not m:
        raise ValueError(f"Tencent: no data for {ticker}")
    f = m.group(1).split("~")
    if len(f) < 50:
        raise ValueError(f"Tencent: incomplete data for {ticker} ({len(f)} fields)")

    # Field positions (verified):
    #   Common: [3]=price, [4]=prevClose, [5]=open, [6]=volume
    #   [30]=timestamp, [31]=change abs, [32]=change %, [33]=dayHigh, [34]=dayLow
    #   US/HK: [44]=marketCap, [46]=English name, [48]/[49]=52w high/low
    #   SH/SZ: [1]=Chinese name, [44]=marketCap, [47]/[48]=52w high/low

    if market in ("us", "hk"):
        name = f[46] or ticker
        high52_idx, low52_idx = 48, 49
    else:
        name = f[1] or ticker
        high52_idx, low52_idx = 47, 48

    return {
        "source": "Tencent",
        "ticker": ticker,
        "name": name,
        "industry": None,
        "country": "HK" if market == "hk" else "CN",
        "currency": "USD" if market == "us" else "HKD" if market == "hk" else "CNY",
        "price": _safe_num(f[3]),
        "prevClose": _safe_num(f[4]),
        "open": _safe_num(f[5]),
        "dayHigh": _safe_num(f[33]),
        "dayLow": _safe_num(f[34]),
        "volume": _safe_num(f[6]),
        "change": _safe_num(f[31]),
        "changePct": _safe_num(f[32]),
        "high52w": _safe_num(f[high52_idx] if high52_idx < len(f) else None),
        "low52w": _safe_num(f[low52_idx] if low52_idx < len(f) else None),
        "pe": _safe_num(f[39] if market in ("us", "hk") else None),
        "pb": _safe_num(f[41] if market in ("us", "hk") else None),
        "ps": _safe_num(f[43] if market in ("us", "hk") else None),
        "roe": _safe_num(f[57] if 57 < len(f) else None),
        "revGrowth": None,
        "epsGrowth": None,
        "divYield": None,
    }


def fetch_data(ticker):
    """Try Finnhub first for US, Tencent for HK/A-share, fallback chain."""
    market = detect_market(ticker)
    if market == "us":
        try:
            return fetch_finnhub(ticker)
        except Exception as e1:
            try:
                return fetch_tencent(ticker)
            except Exception as e2:
                raise ValueError(f"US sources failed: Finnhub {e1} / Tencent {e2}")
    else:
        try:
            return fetch_tencent(ticker)
        except Exception as e1:
            try:
                return fetch_finnhub(ticker)
            except Exception as e2:
                raise ValueError(f"Non-US sources failed: Tencent {e1} / Finnhub {e2}")


if __name__ == "__main__":
    if len(sys.argv) < 2:
        print(json.dumps({"error": "usage: fetch_data.py TICKER"}))
        sys.exit(1)
    ticker = sys.argv[1].upper().strip()
    try:
        data = fetch_data(ticker)
        print(json.dumps(data, indent=2, ensure_ascii=False))
    except Exception as e:
        print(json.dumps({"error": str(e), "ticker": ticker}))
        sys.exit(1)
