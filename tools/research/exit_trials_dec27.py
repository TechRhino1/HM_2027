"""Independent, paper-only comparisons. No connection to demo release files."""
from datetime import datetime, timezone
import json
import math
import time

import numpy as np
import pandas as pd

from jarvis.forward_tests.session_trials import FILE as SESSION, GOLD, SOL
from jarvis.forward_tests.momentum_trials import summarize
from jarvis.market.sessions import minutes_to_rollover
from tools.research import adaptive_forward as btc, session_forward as session

BTC = "BTCUSD#"
FILE = SESSION.with_name("exit_study_v1.json")
VERSION = "financing-volatility-confirmation-v1"
ARMS = {SOL: ("cap10_d1", "cap10_d5", "cap15_d1", "cap15_d5", "cap15_d1_120h_3R", "cap15_d1_120h_4.5R"),
        GOLD: ("early", "normal", "volatility"), BTC: ("baseline", "adaptive", "confirmed")}


def volatility(bars):
    high, low, prev = bars.high, bars.low, bars.close.shift()
    atr = (np.maximum(high, prev)-np.minimum(low, prev)).rolling(20).mean()
    prior = atr.iloc[-121:-1]
    if len(prior)!=120 or not (np.isfinite(prior) & (prior>0)).all():
        return None
    ratio = float(atr.iloc[-1]/prior.median())
    return ratio if math.isfinite(ratio) and ratio>0 else None


def gold_regime(mt, symbol, stamp, offset):
    bars = pd.DataFrame(mt.copy_rates_from_pos(symbol, mt.TIMEFRAME_H1, 1, 150))
    if len(bars)<141 or not bars.time.is_monotonic_increasing or not bars.time.is_unique:
        return None
    # Gold has a scheduled break before Asia and can be closed over a weekend.
    lag = stamp/1000+offset-bars.time.iloc[-1]-3600
    limit = 74 if session.clock(stamp).weekday()==0 else 3
    if not 0 <= lag < limit*3600:
        return None
    return volatility(bars)


def observe_btc(mt, s, now, offset):
    tick = mt.symbol_info_tick(BTC)
    s["healthy"] = False
    p = s.get("position")
    if p and now-s["fresh"] > 20:
        s.setdefault("incomplete", []).append(s.pop("position"))
        s["gaps"] += 1
        p = None
    if not tick or not 0 < tick.bid < tick.ask or not math.isfinite(tick.ask):
        s["status"] = "missing quote"
        return
    stamp = tick.time-offset
    if not 0 <= now-stamp <= 15:
        s["status"] = "stale"
        return
    if p and not p["prices"] and stamp < s["last"]+600:
        px = tick.bid if p["side"]==1 else tick.ask
        p.setdefault("observed", []).append(p["side"]*(px-p["entry"])/p["risk"])
    if s.get("last",0)+600 <= stamp:
        raw = mt.copy_rates_from_pos(BTC,mt.TIMEFRAME_M5,1,16)
        if raw is None or len(raw)<15:
            s["status"] = "missing bars"
            return
        bars = [{k:float(b[k]) for k in ("time","open","high","low","close","spread","tick_volume")} for b in raw]
        for b in bars:
            b["time"] -= offset
        if not 300 <= stamp-bars[-1]["time"] <= 330:
            s["status"] = "waiting for next M5"
            if p:
                s.setdefault("incomplete", []).append(s.pop("position"))
                s["gaps"] += 1
            return
        if p and not p["prices"] and not p.get("observed"):
            s.pop("position")
            s["gaps"] += 1
            return
        btc.observe(s,bars,tick.bid,tick.ask,stamp,mt.symbol_info(BTC).point,
                    minutes_to_rollover(datetime.fromtimestamp(stamp,timezone.utc)),compare_btc=True)
    s.update(fresh=stamp, healthy=True)


def observe(mt,s,symbol,now,offset):
    if symbol == BTC:
        if s["gaps"] == []:
            s["gaps"] = 0
        observe_btc(mt,s,now,offset)
    else:
        session.observe(mt,s,symbol,now,offset,study=True)


def results(symbol,s):
    output = {}
    rows = s["closed"]
    if symbol == GOLD:
        complete = {r["opened"] for r in rows if r["variant"]=="normal"}
        rows = [r for r in rows if r["opened"] in complete]
    for name in ARMS[symbol]:
        if symbol == BTC:
            subset = [dict(opened=r["start"]*1000, net=r["net"][name],
                           stress=r["net"][name]-r["extra_cost"]) for r in rows]
        else:
            subset = [r for r in rows if r["variant"]==name and r["opened"]>s.get("reset",0)]
        stats,_ = summarize(subset)
        output[name] = dict(stats, wins=sum(r["net"]>0 for r in subset),
                            carry=sum(r.get("carry",0.) for r in subset))
    return output


def status():
    data = json.loads(FILE.read_text())
    if data["version"]!=VERSION or data["source"]!="demo_ticks":
        raise ValueError("wrong study")
    now=time.time()
    print("Paper study age",round(now-data["updated"],1))
    for sym,s in data["symbols"].items():
        label = s["status"] if sym==BTC else session.display_status(sym,s,now)
        gaps = s["gaps"] if isinstance(s["gaps"],int) else len(s["gaps"])
        print(sym,label,"gaps",gaps,"open",bool(s.get("position")) if sym==BTC else list(s["open"]),results(sym,s))


if __name__=="__main__":
    import sys
    if "--status" in sys.argv:
        status()
    else:
        from tools.research.risk_shadow import main
        main(FILE,VERSION,tuple(ARMS),observe)
