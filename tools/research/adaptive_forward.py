"""Read-only demo observer. Separate M5 entry probes, never orders or promotion."""
import argparse
import json
import math
import os
import logging
import time
from datetime import datetime, timezone
from pathlib import Path

from jarvis.data.broker_time import broker_utc_offset
from jarvis.execution.adaptive import Frame, MODES, advance
from jarvis.market.sessions import minutes_to_rollover
from tools.research.adaptive_replay import DATA, OUT

STATE = OUT / "forward.json"


def atomic(path, data):
    tmp = path.with_suffix(".tmp")
    payload = json.dumps(data, allow_nan=False)
    # On Windows a dashboard reader can temporarily deny delete sharing.
    # Never truncate the published snapshot, even after a failed replace.
    for delay in (.025, .05, .1, .2, .4, .8, None):
        try:
            tmp.write_text(payload, encoding="utf-8")
            os.replace(tmp, path)
            return
        except PermissionError:
            if delay is None:
                raise
            time.sleep(delay)


def signal(bars):
    prior, last = bars[-13:-1], bars[-1]
    high = max(b["high"] for b in prior)
    low = min(b["low"] for b in prior)
    c = last["close"]
    if last["tick_volume"] <= sorted(b["tick_volume"] for b in prior)[6]:
        return 0, "low volume"
    if c > high or c < low:
        return (1 if c > high else -1), "breakout"
    if last["high"] > high and last["low"] < low:
        return 0, "ambiguous"
    if last["high"] > high and c < last["open"]:
        return -1, "failed breakout"
    if last["low"] < low and c > last["open"]:
        return 1, "failed breakout"
    return 0, "no setup"


def observe(s, bars, bid, ask, stamp, point, rollover, *, compare_btc=False):
    # bars excludes the forming bar. Only enter on a subsequent fresh quote.
    last = int(bars[-1]["time"])
    if s.get("last", 0) >= last:
        return
    previous = s.get("last")
    s["last"] = last
    p = s.get("position")
    continuous = all(b["time"]-a["time"] == 300 for a,b in zip(bars[-15:-1],bars[-14:]))
    if p and (last != previous+300 or not continuous):
        s.pop("position")
        s["gaps"] = s.get("gaps",0)+1
        s["status"] = "incomplete path"
        return
    if not continuous:
        s["status"] = "warming up"
        return
    atr = float(sum(max(b["high"],a["close"])-min(b["low"],a["close"])
                    for a,b in zip(bars[-15:-1],bars[-14:])) / 14)
    if not p:
        side, reason = signal(bars)
        s["status"] = reason
        if not side:
            return
        if rollover <= 30 or stamp-last > 330 or atr <= 0 or ask-bid > .4*atr:
            s["status"] = "session, spread or timing blocked"
            return
        category = "initial"
        if s.get("prior") and last - s["prior"]["end"] <= 3600:
            category = "re-entry" if s["prior"]["side"] == side else "reversal"
        s["position"] = dict(side=side, entry=ask if side==1 else bid, risk=2*atr,
                             opened=stamp, reason=reason, category=category, prices=[], peak=0., book={})
        s["status"] = "paper open"
        return
    # First bar may contain prices from before the entry quote. Use observed quotes
    # for that interval; never credit a pre-entry high or low.
    side, entry, risk = p["side"], p["entry"], p["risk"]
    b = bars[-1]
    if b["spread"] <= 0:
        s.pop("position")
        s["gaps"] = s.get("gaps",0)+1
        s["status"] = "missing spread"
        return
    def r(x):
        return float(side*(x-entry)/risk)
    px = r(bid if side==1 else ask)
    prices = p["prices"]
    if not prices:
        observed = p.get("observed", []) + [px]
        op, hi, lo, c = observed[0], max(observed), min(observed), observed[-1]
    else:
        shift = point*b["spread"] if side < 0 else 0
        op, hi, lo, c = [r(b[k]+shift) for k in ("open","high","low","close")]
        if side < 0:
            hi, lo = lo, hi
    p["peak"] = max(hi,p["peak"])
    f = Frame(c,p["peak"],atr/risk,min(prices[-3:]) if len(prices)>=3 else -1.,
              c-prices[-3] if len(prices)>=3 else 0.,(len(prices)+1)/12)
    advance(p["book"],op,lo,hi,f,2.,compare_btc=compare_btc)
    if compare_btc:
        for v in p["book"].values():
            if "exit" not in v and v.get("pending"):
                v["exit"] = min(px, 2.)
                v["trigger"] = "next quote"
            if "exit" in v and "bar" not in v:
                v["bar"] = len(prices)+1
    prices.append(c)
    s["status"] = "paper open"
    if len(prices)<12 and rollover>15 and not all("exit" in x for x in p["book"].values()):
        return
    cost = max(.01,(ask-bid)/risk)
    results = {m:round(v.get("exit",px)-cost,5) for m,v in p["book"].items()}
    s.setdefault("closed",[]).append(dict(start=p["opened"],end=stamp,side=side,
        reason=p["reason"],category=p["category"],net=results,extra_cost=cost,
        **({"exits":p["book"]} if compare_btc else {})))
    s["prior"] = dict(end=last,side=side)
    s.pop("position")
    s["status"] = "paper closed"


def poll(mt, state, universe):
    acct = mt.account_info()
    if not acct or acct.trade_mode != mt.ACCOUNT_TRADE_MODE_DEMO:
        raise RuntimeError("Demo verification failed")
    offset = broker_utc_offset(mt, symbols=["BTCUSD#"])
    now = time.time()
    missed = now - state.get("updated", now) > 20
    for symbol, (broker, point) in universe.items():
        s = state["symbols"].setdefault(symbol,{})
        if missed and "position" in s:
            interrupted = s.pop("position")
            s.setdefault("incomplete", []).append({
                "reason": "observer gap", "last_seen": state["updated"],
                "position": interrupted,
            })
            s["gaps"] = s.get("gaps", 0) + 1
            s["status"] = "observer gap"
        tick = mt.symbol_info_tick(broker)
        if not tick or not 0 < tick.bid < tick.ask or not math.isfinite(tick.ask):
            s["feed"] = "missing book"
            continue
        stamp = tick.time-offset
        if not -1 <= time.time()-stamp <= 15:
            s["feed"] = "closed or stale"
            continue
        s["feed"] = "fresh"
        p = s.get("position")
        if p and not p["prices"] and stamp < s["last"]+600:
            p.setdefault("observed",[]).append((tick.bid-p["entry"] if p["side"]==1 else p["entry"]-tick.ask)/p["risk"])
        if s.get("last",0)+600 > stamp:
            continue
        raw = mt.copy_rates_from_pos(broker,mt.TIMEFRAME_M5,1,16)
        if raw is None or len(raw)<15:
            s["feed"] = "missing bars"
            continue
        bars = [{k:float(b[k]) for k in ("time","open","high","low","close","spread","tick_volume")} for b in raw]
        for b in bars:
            b["time"] -= offset
        if not 300 <= stamp-bars[-1]["time"] < 600:
            s["feed"] = "stale bars"
            continue
        if p and not p["prices"] and not p.get("observed"):
            s.pop("position")
            s["gaps"] = s.get("gaps",0)+1
            s["status"] = "missing first interval"
            continue
        observe(s,bars,tick.bid,tick.ask,stamp,point,minutes_to_rollover(datetime.fromtimestamp(stamp,timezone.utc)))
    after = mt.account_info()
    if not after or after.trade_mode!=mt.ACCOUNT_TRADE_MODE_DEMO or (acct.login,acct.server)!=(after.login,after.server):
        raise RuntimeError("Account changed")
    state["updated"] = int(now)
    atomic(STATE,state)


def main():
    import MetaTrader5 as mt
    import msvcrt
    parser = argparse.ArgumentParser()
    parser.add_argument("--watch",action="store_true")
    args = parser.parse_args()
    OUT.mkdir(exist_ok=True)
    lock = (OUT/"observer.lock").open("a+b")
    lock.seek(0)
    msvcrt.locking(lock.fileno(),msvcrt.LK_NBLCK,1)
    universe = {}
    for path in DATA.glob("*/*_M5_365d.manifest.json"):
        meta = json.loads(path.read_text())
        universe[meta["symbol"]] = (meta["broker_symbol"],meta["meta"]["point"])
    assert len(universe)==24
    state = json.loads(STATE.read_text()) if STATE.exists() else {"symbols":{},"modes":MODES}
    if not mt.initialize(timeout=10000):
        raise RuntimeError("MT5 unavailable")
    try:
        writes_failed = 0
        while True:
            try:
                poll(mt,state,universe)
                writes_failed = 0
            except PermissionError:
                if not args.watch:
                    raise
                writes_failed += 1
                if writes_failed == 1 or writes_failed % 12 == 0:
                    logging.warning("Paper snapshot busy, keeping results in memory and retrying")
            if not args.watch:
                print({k:v["feed"] for k,v in state["symbols"].items()})
                break
            time.sleep(5)
    finally:
        mt.shutdown()
        lock.close()


if __name__ == "__main__":
    main()
