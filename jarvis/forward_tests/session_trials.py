"""Eligibility for demo Gold Asia and SOL H4. No order submissions."""
import json
import math
import statistics
import time
from pathlib import Path

from .momentum_trials import identity, summarize

FILE = Path(__file__).resolve().parents[2] / "data/forward_tests/session_trials_v1.json"
VERSION = "asia03-sol200-carry-v1"
GOLD, SOL = "GOLD.i#", "SOLUSD#"


def sol_filter(bars, side, risk, spread, daily):
    return sol_screen(bars, side, risk, spread, daily, .10)


def sol_screen(bars, side, risk, spread, daily, cap, *, days=5):
    if (len(bars) < 250 or side not in (-1, 1) or
            not all(math.isfinite(x) for x in (risk, spread, daily))
            or not (risk > 0 and spread > 0 and daily >= 0)):
        return False
    close = bars.close.iloc[-250:]
    if not all(math.isfinite(x) and x > 0 for x in close):
        return False
    ema = close.ewm(span=200, adjust=False).mean().iloc[-1]
    return bool(side * (close.iloc[-1] - ema) > 0 and spread <= cap*risk
                and days in (1, 5) and spread + days*daily <= .20*risk)


def financing(spec, side):
    # This broker quotes SOL swap in points, without a triple-swap weekday.
    if spec.swap_mode != 1 or spec.swap_rollover3days != 7 or not spec.point > 0:
        raise ValueError("unsupported carry convention")
    swap = spec.swap_long if side == 1 else spec.swap_short
    if not math.isfinite(swap):
        raise ValueError("unknown carry")
    return max(0., -swap * spec.point)


def score(symbol, s, now):
    from .gold_asia import P1_MIN_TRADES
    if symbol not in (GOLD, SOL):
        raise ValueError("unknown trial")
    need = P1_MIN_TRADES if symbol == GOLD else 60
    rows = {"reference": [], "candidate": []}
    cut = s.get("reset", 0)
    for r in s["closed"]:
        if r["opened"] <= cut:
            continue
        group = rows[r["variant"]]
        if not ((group[-1]["last"] if group else 0) < r["opened"] < r["last"] <= now*1000
                and math.isfinite(r["stress"]) and math.isfinite(r["net"])
                and r["stress"] <= r["net"] and r["spread_r"] > 0 and r["carry"] >= 0
                and math.isclose(r["stress"], r["net"]-r["spread_r"])
                and math.isclose(r["net"], r["gross"]-.02-r["carry"])):
            raise ValueError("invalid trade")
        group.append(r)
    if symbol == GOLD:
        # Do not count the 03:00 winner until its 10:00 control has settled.
        paired = {r["opened"] for r in rows["reference"]}
        rows["candidate"] = [r for r in rows["candidate"] if r["opened"] in paired]
    a, da = summarize(rows["reference"])
    b, db = summarize(rows["candidate"])
    days = sorted(set(da) | set(db))
    delta = [db[d]-da[d] for d in days]
    lower = (statistics.mean(delta)-2.58*statistics.stdev(delta)/math.sqrt(len(days))
             if len(days)>1 else 0.)
    # An observer can already have entered the current bar when the demo
    # checks. Ignore that new fill, never a still-unresolved earlier path.
    pending_old = any(now*1000-p["opened"] >= (1800000 if symbol == GOLD else 180000)
                      for p in s["open"].values())
    passed = (not pending_old and min(a["n"], b["n"]) >= need
              and min(a["days"], b["days"]) >= 30 and lower > 0
              and b["drawdown"] <= a["drawdown"]
              and b["stress"] > max(r["stress"] for r in rows["candidate"])
              and all(sum(db[d] for d in part) > max(0, sum(da[d] for d in part))
                      for part in (days[:len(days)//2], days[len(days)//2:])))
    if passed and symbol == GOLD:
        x, y = rows["reference"], rows["candidate"]
        base, early = [[r["pct"] for r in g] for g in (x, y)]
        passed = (len(x) == len(y) == len(days)
                  and all(u["opened"] == v["opened"] and u["entry"] == v["entry"]
                          for u,v in zip(x,y))
                  and statistics.stdev(base) > 0 and statistics.mean(early) >= statistics.mean(base)
                  and statistics.stdev(early) <= .60*statistics.stdev(base)
                  and min(early) >= min(base))
    return dict(reference=a, candidate=b, required=need, lower=lower, qualified=passed)


def released(orch, symbol):
    if getattr(orch, "mode", None) != "demo" or not FILE.exists():
        return False
    try:
        from jarvis.execution.broker_lock import locked
        import MetaTrader5 as mt
        now = time.time()
        data = json.loads(FILE.read_text())
        s = data["symbols"][symbol]
        if not (data["version"] == VERSION and data["source"] == "demo_ticks"
                and 0 <= now-data["updated"] <= 30 and s["healthy"] is True
                and 0 <= now-s["fresh"] <= 15 and score(symbol, s, now)["qualified"]):
            return False
        account = locked(mt.account_info)
        return (account is not None and account.trade_mode == mt.ACCOUNT_TRADE_MODE_DEMO
                and identity(account) == data["account"] and locked(mt.terminal_info).connected)
    except (ImportError, OSError, ValueError, LookupError, TypeError, AttributeError, ArithmeticError, RuntimeError):
        return False
