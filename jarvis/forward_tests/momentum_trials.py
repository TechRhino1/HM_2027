"""Isolated forward evidence for the H1 gold and bitcoin candidates. No broker writes."""
from __future__ import annotations

import json
import math
import statistics
import time
from collections import defaultdict
from pathlib import Path

VERSION = "gm6-bmvol-m5lock-v1"
TAGS = {"XAUUSD": "FT_GM6L_XAUUSD", "BTCUSD": "FT_BMVL_BTCUSD"}
PATH = Path(__file__).resolve().parents[2] / "data/forward_tests/momentum_trials_v1.json"
MIN_N = 60
MIN_DAYS = 30


def confirms(symbol, bars, side, risk):
    if symbol not in TAGS or side not in (-1, 1) or not math.isfinite(risk) or risk <= 0:
        return False
    try:
        close = bars.close
        if symbol == "XAUUSD":
            change = float(close.iloc[-1] - close.iloc[-7])
            return math.isfinite(change) and side * change > 0
        volumes = bars["tick_volume" if "tick_volume" in bars else "volume"].iloc[-21:]
        if len(volumes) != 21 or not all(math.isfinite(v) and v > 0 for v in volumes):
            return False
        change = float(close.iloc[-1] - close.iloc[-2])
        return bool(math.isfinite(change) and side * change < risk and
                    volumes.iloc[-1] >= .8 * statistics.median(volumes.iloc[:-1]))
    except (KeyError, IndexError, TypeError, ValueError, AttributeError):
        return False


def tighten(peak, current, stop):
    """Applied at the next five-minute boundary, never retroactively."""
    if peak >= 1 and current > .5:
        return max(stop, .5)
    return stop


def advance(position, stamp, bid, ask):
    """Ordered bid/ask ticks. A gap past a stop fills at the adverse quote."""
    if stamp <= position["last"]:
        return None
    if stamp-position["last"] > 60000 or not (0 < bid < ask and math.isfinite(ask)):
        return "gap"
    side = position["side"]
    r = side * ((bid if side == 1 else ask)-position["entry"])/position["risk"]
    if stamp//300000 > position["last"]//300000 and position["variant"] == "candidate":
        position["stop"] = tighten(position["peak"], r, position["stop"])
    position["last"] = stamp
    position["peak"] = max(position["peak"], r)
    position["worst"] = min(position["worst"], r)
    reason = ("lock" if position["stop"] > 0 else "stop") if r <= position["stop"] else (
        "target" if r >= 2 else "time" if stamp >= position["deadline"] else None)
    if reason:
        net = min(r, 2.) - .02
        return dict(position, reason=reason, net=net, stress=net-position["spread_r"])
    return None


def summarize(rows):
    pnl = peak = dd = 0.
    daily = defaultdict(float)
    for row in rows:
        pnl += row["stress"]
        peak = max(peak, pnl)
        dd = max(dd, peak-pnl)
        daily[row["opened"]//86400000] += row["stress"]
    return dict(n=len(rows), days=len(daily), net=sum(x["net"] for x in rows),
                stress=pnl, drawdown=dd), daily


def verdict(s):
    """Only independent completed paths count. Reset the comparison after a data gap."""
    cut = s.get("reset", 0)
    summaries, days = {}, {}
    for name in ("reference", "candidate"):
        rows = [r for r in s["closed"] if r["variant"] == name and r["opened"] > cut]
        last = 0
        for r in rows:
            if not (last < r["opened"] < r["last"] and math.isfinite(r["net"])
                    and math.isfinite(r["stress"]) and r["stress"] <= r["net"] <= 1.981):
                raise ValueError("invalid or overlapping trial history")
            last = r["last"]
        summaries[name], days[name] = summarize(rows)
    a, b = summaries["reference"], summaries["candidate"]
    dates = sorted(set(days["reference"]) | set(days["candidate"]))
    changes = [days["candidate"][d]-days["reference"][d] for d in dates]
    lower = (statistics.mean(changes)-2.58*statistics.stdev(changes)/math.sqrt(len(changes))
             if len(changes)>1 else 0.)
    halves = (dates[:len(dates)//2], dates[len(dates)//2:])
    passed = (min(a["n"], b["n"]) >= MIN_N and min(a["days"], b["days"]) >= MIN_DAYS
              and b["drawdown"] <= a["drawdown"] and lower > 0
              and all(sum(days["candidate"][d] for d in part) > 0 and
                      sum(days["candidate"][d]-days["reference"][d] for d in part)>0
                      for part in halves))
    return dict(**summaries, lower=lower, qualified=passed)


def released(symbol, account, now=None):
    if symbol not in TAGS:
        return False
    now = now if now is not None else time.time()
    try:
        data = json.loads(PATH.read_text(encoding="utf-8"))
        s = data["symbols"][symbol]
        return (account.trade_mode == 0 and data["version"] == VERSION and data["source"] == "demo_ticks"
                and data["account"] == identity(account)
                and 0 <= now-data["updated"] <= 30 and 0 <= now-s["fresh"] <= 15
                and s.get("healthy") is True
                and all(r["last"] <= now*1000 and r["variant"] in ("candidate","reference")
                        for r in s["closed"])
                and verdict(s)["qualified"])
    except (OSError, LookupError, ValueError, TypeError, ArithmeticError, AttributeError):
        return False


def identity(account):
    import hashlib
    return hashlib.sha256(f"{account.server}|{account.login}".encode()).hexdigest()


def dashboard():
    """Only publish aggregate statistics. Never expose the account or raw paths."""
    try:
        data = json.loads(PATH.read_text(encoding="utf-8"))
        if data["version"] != VERSION or data["source"] != "demo_ticks":
            return None
        rows = []
        for symbol in TAGS:
            s = data["symbols"][symbol]
            rows.append(dict(symbol=symbol, status=s["status"], gaps=len(s["gaps"]),
                             active="candidate" in s["open"], **verdict(s)))
        return dict(updated=data["updated"], rows=rows, min_n=MIN_N, min_days=MIN_DAYS)
    except (OSError, LookupError, ValueError, TypeError, ArithmeticError, AttributeError):
        return None


def protective_stop(pos, symbol, initial_stop, proposed, peak, now, armed, demo):
    """The new tag pins the rule to its entry. Never relax any existing protection."""
    if (not demo or symbol not in TAGS or pos.comment != TAGS[symbol] or pos.is_manual
            or pos.type not in ("BUY", "SELL") or not min(pos.sl, proposed, initial_stop)>0):
        return proposed
    side = 1 if pos.type == "BUY" else -1
    risk = side * (pos.open_price-initial_stop)
    if risk <= 0:
        return proposed
    current = side * (pos.current_price-pos.open_price)/risk
    if current >= 1 or peak >= risk:
        armed.setdefault(pos.ticket, int(now//300)+1)
    if pos.ticket not in armed or int(now//300)<armed[pos.ticket]:
        return proposed
    old = max(side*(pos.sl-pos.open_price), side*(proposed-pos.open_price))/risk
    new = tighten(1., current, old)
    if new > old:
        return pos.open_price + side*new*risk
    return proposed
