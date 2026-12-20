"""TradingView scanner: quotes plus fundamentals/technicals Yahoo lacks (sector, RVOL, VWAP, earnings date).

The unauthenticated scanner is DELAYED 15 minutes for NSE, BSE and US exchanges
(`update_mode = delayed_streaming_900`, measured 2026-11-18), so its prices are
labelled delayed and are only a fallback for the live sources.
"""
from __future__ import annotations

import threading
import time
import math
from typing import Any, Dict, List, Tuple

import requests

from .models import Provenance
from .nse import SourceError

COLUMNS = ["name", "description", "close", "change", "volume", "high", "low", "open", "update_mode", "exchange",
           "currency", "market_cap_basic", "sector", "industry", "relative_volume_10d_calc", "VWAP", "RSI", "ATR",
           "Perf.W", "Perf.1M", "Perf.3M", "earnings_release_next_date", "average_volume_10d_calc",
           "time", "time|1", "last_update_time"]


def india_id(symbol: str) -> str:
    """Provider spelling only. Never change the exchange symbol in ledgers or NSE requests."""
    s = symbol.strip().upper()
    if s.startswith("BSE:"):
        return s
    s = s.removeprefix("NSE:")
    if s in {"SENSEX","BANKEX"}:
        return "BSE:"+s
    if s in {"BAGMANE","BIRET","EMBASSY","MINDSPACE","NXST","KRT"}:
        s += ".RR"
    s = {"NIFTYNXT50":"NIFTYJR","FINNIFTY":"CNXFINANCE","MIDCPNIFTY":"NIFTY_MID_SELECT"}.get(s,s)
    return "NSE:"+s.replace("-","_")


def provenance(row, endpoint, now):
    mode = str(row.get("update_mode") or "")
    suffix = mode.rsplit("_",1)[-1]
    delay = int(suffix) if mode.startswith("delayed_streaming_") and suffix.isdigit() else None
    source = "tradingview:scanner/"+endpoint
    for field,label in (("last_update_time","source update"),("time|1","one-minute bar start"),("time","daily bar start")):
        stamp = row.get(field)
        if stamp is None or stamp==0:
            continue
        if not isinstance(stamp,(float,int)) or not math.isfinite(stamp):
            break
        if stamp>1e12:
            stamp /= 1000
        if not 0 < stamp <= now:
            break
        if field=="time":
            kind="close" if mode=="endofday" else "stale"
        elif now-stamp > (delay or 0)+120:
            kind="stale"
        elif delay:
            kind="delayed"
        else:
            kind="live" if mode=="streaming" else "close" if mode=="endofday" else "stale"
        return Provenance(source,kind,stamp,fetched_at=now,delay_sec=delay,
                          note=f"{label} · update_mode={mode}").to_dict()
    return Provenance(source,"unavailable",None,fetched_at=now,delay_sec=delay,
                      note="Missing or invalid TradingView timestamp").to_dict()
_lock = threading.Lock()
_cache: Dict[str, Tuple[float, Any]] = {}


def scan(tickers: List[str], market: str) -> Dict[str, Dict[str, Any]]:
    """`tickers` are TradingView ids (NSE:RELIANCE, NASDAQ:AAPL). Returns id → fields with provenance."""
    endpoint = "india" if market == "IN" else "america"
    key = endpoint + "|" + ",".join(sorted(tickers))
    with _lock:
        hit = _cache.get(key)
        if hit and time.time() - hit[0] < 30:
            return hit[1]
    try:
        r = requests.post(f"https://scanner.tradingview.com/{endpoint}/scan",
                          json={"symbols": {"tickers": tickers}, "columns": COLUMNS},
                          headers={"User-Agent": "Mozilla/5.0"}, timeout=15)
        rows = r.json().get("data") or []
    except Exception as exc:
        raise SourceError(f"tradingview {endpoint}: {type(exc).__name__}") from exc
    out: Dict[str, Dict[str, Any]] = {}
    now = time.time()
    for row in rows:
        v = dict(zip(COLUMNS, row.get("d") or []))
        v["prov"] = provenance(v,endpoint,now)
        out[row["s"]] = v
    with _lock:
        if len(_cache) >= 256:
            _cache.pop(min(_cache, key=lambda k: _cache[k][0]), None)
        _cache[key] = (now, out)
    return out
