"""Forward-only, demo quotes. Independent of all order APIs."""
import json
import math
import time
from datetime import datetime, timezone

import pandas as pd

from jarvis.forward_tests import gold_asia as gold, solusd_h4_trend as sol
from jarvis.forward_tests.session_trials import (
    GOLD, SOL, FILE, VERSION, financing, sol_filter, sol_screen, score,
)
from tools.research.momentum_forward import invalidate


def clock(stamp):
    return gold.broker_time(datetime.fromtimestamp(stamp/1000, timezone.utc))


def settle(s, symbol, ticks, now, spec):
    for stamp, bid, ask in ticks:
        for name, p in list(s["open"].items()):
            if stamp <= p["last"]:
                continue
            if stamp-p["last"] > 60000 or not (0 < bid < ask and math.isfinite(ask)):
                invalidate(s, now, "tick gap")
                return
            side = p["side"]
            if stamp >= p["midnight"]:
                if symbol == SOL:
                    p["carry"] += financing(spec, side)/p["risk"]
                p["midnight"] += 86400000
            p["last"] = stamp
            gross = side*((bid if side == 1 else ask)-p["entry"])/p["risk"]
            reason = "stop" if gross <= -1 else None
            if symbol == SOL and gross >= p.get("target", sol.TP_RR):
                reason, gross = "target", p.get("target", sol.TP_RR)
            if symbol == SOL and p.get("deadline") and stamp >= p["deadline"] and not reason:
                reason = "time"
            if symbol == GOLD and stamp >= p["deadline"] and not reason:
                reason = "time"
            if reason:
                net = gross-.02-p["carry"]
                s["closed"].append(dict(p, reason=reason, gross=gross, net=net,
                    stress=net-p["spread_r"], pct=gross*p["risk"]/p["entry"]*100))
                del s["open"][name]


def enter(mt, s, symbol, stamp, bid, ask, spec, offset, *, compare_spreads=False, study=False):
    if compare_spreads and symbol != SOL:
        raise ValueError("SOL only")
    bt = clock(stamp)
    day = bt.date().isoformat()
    seconds = bt.hour*3600 + bt.minute*60 + bt.second
    midnight = stamp-stamp%1000+(86400-seconds)*1000
    spread = ask-bid
    if symbol == GOLD:
        if gold.action(bt, None, s.get("day")) != "BUY" or s["open"]:
            return
        risk = ask*gold.stop_pct_for_equity(mt.account_info().equity, ask, spec._asdict())
        if risk <= spread:
            s["status"] = "risk blocked"
            return
        if study:
            from tools.research.exit_trials_dec27 import gold_regime
            ratio = gold_regime(mt, symbol, stamp, offset)
            if ratio is None:
                s.update(healthy=False, status="waiting for completed gold H1")
                return
            s["volatility_ratio"] = ratio
        side, ok, s["day"] = 1, True, day
    else:
        if seconds % 14400 >= sol.ENTRY_WINDOW.total_seconds():
            return
        hour = stamp//1000-seconds%14400
        if hour <= s["bar"]:
            return
        raw = mt.copy_rates_from_pos(symbol, mt.TIMEFRAME_H4, 1, 250)
        bars = pd.DataFrame(raw)
        if (len(bars) != 250 or bars.time.iloc[-1]-offset+14400 != hour
                or not bars.time.is_monotonic_increasing or not bars.time.is_unique):
            s.update(healthy=False, status="missing H4")
            return
        signal = sol.evaluate(bars)
        side = signal["entry"]
        if not side:
            s.update(bar=hour, status="no crossover")
            return
        from jarvis.data.symbol_registry import resolve
        reg = resolve(sol.SYMBOL)
        if spread > reg.max_spread_pips * reg.pip_size > 0:
            s["status"] = "spread blocked"
            return
        risk = min(sol.STOP_ATR*signal["atr"], (ask if side == 1 else bid)*sol.SL_CAP_PCT)+spread
        if not math.isfinite(risk) or risk <= spread:
            raise ValueError("invalid risk")
        daily = financing(spec, side)
        ok = sol_filter(bars, side, risk, spread, daily)
        s["bar"] = hour
    s["status"] = "accepted" if ok else "candidate filtered"
    allowed = {"reference": True, "candidate": ok}
    hours = {"candidate": 3, "reference": 10}
    if study and symbol == GOLD:
        hours = {"early": 3, "normal": 10, "volatility": 3 if ratio >= 1 else 10}
        allowed = dict.fromkeys(hours, True)
    if compare_spreads or (study and symbol == SOL):
        if study:
            allowed = {f"cap{cap}_d{days}": sol_screen(bars, side, risk, spread, daily, cap/100, days=days)
                       for cap in (10, 15) for days in (1, 5)}
            for variant in ("cap15_d1_120h_3R", "cap15_d1_120h_4.5R"):
                allowed[variant] = allowed["cap15_d1"]
        else:
            allowed = {"cap10": ok, "cap15": sol_screen(bars, side, risk, spread, daily, .15)}
        decision = {k: "occupied" if k in s["open"] else "entered" if v else "filtered"
                    for k,v in allowed.items()}
        s.setdefault("signals", []).append(dict(hour=hour, side=side, spread_r=spread/risk,
            cost_r=(spread+5*daily)/risk, one_day_r=(spread+daily)/risk, decision=decision))
        s["status"] = "spread comparison evaluated"
    for name, accepted in allowed.items():
        if name in s["open"] or not accepted:
            continue
        deadline = midnight - (24-hours[name])*3600000 if symbol == GOLD else None
        s["open"][name] = dict(variant=name, opened=stamp, last=stamp,
            entry=ask if side == 1 else bid, side=side, risk=risk, carry=0.,
            midnight=midnight, deadline=deadline, spread_r=spread/risk)
        if study and symbol == GOLD:
            s["open"][name].update(volatility_ratio=ratio, exit_hour=hours[name])
        if study and symbol == SOL and "_120h_" in name:
            s["open"][name].update(deadline=stamp+120*3600000,
                                  target=3. if name.endswith("_3R") else 4.5)


def observe(mt, s, symbol, now, offset, *, compare_spreads=False, study=False):
    s["healthy"] = False
    tick = mt.symbol_info_tick(symbol)
    if not tick or not 0 < tick.bid < tick.ask or not math.isfinite(tick.ask):
        s["status"] = "missing book"
        return
    stamp = int(tick.time_msc)-offset*1000
    if not 0 <= now-stamp/1000 <= 10:
        s["status"] = "closed or stale"
        return
    spec = mt.symbol_info(symbol)
    if s["open"]:
        start = min(p["last"] for p in s["open"].values())
        if stamp-start > 60000:
            invalidate(s, now, "observer interruption")
            return
        if stamp > start:
            def utc(x):
                return datetime.fromtimestamp(x/1000+offset, timezone.utc)
            raw = mt.copy_ticks_range(symbol, utc(start-1000), utc(stamp+1000), mt.COPY_TICKS_ALL)
            if raw is None:
                s["status"] = "missing ticks"
                return
            ticks = [(int(t["time_msc"])-offset*1000, float(t["bid"]), float(t["ask"]))
                     for t in raw if start < int(t["time_msc"])-offset*1000 <= stamp]
            if not ticks or ticks[-1][0]!=stamp or any(a[0]>b[0] for a,b in zip(ticks,ticks[1:])):
                s["status"] = "incomplete ticks"
                return
            if any(b[0]-a[0]>60000 for a,b in zip(ticks,ticks[1:])):
                invalidate(s, now, "tick gap")
                return
            gaps = len(s["gaps"])
            settle(s, symbol, ticks, now, spec)
            if len(s["gaps"]) != gaps:
                return
    enter(mt, s, symbol, stamp, tick.bid, tick.ask, spec, offset,
          compare_spreads=compare_spreads, study=study)
    if study and s["status"] == "waiting for completed gold H1" and not s["open"]:
        return
    s.update(healthy=True, fresh=stamp/1000)


def display_status(symbol, s, now):
    if not s["healthy"]:
        return s["status"]
    if not 0 <= now-s["fresh"] <= 15:
        return "quote stale"
    if s["open"]:
        return "tracking paper position"
    bt = clock(s["fresh"]*1000)
    if symbol == SOL and (bt.hour % 4 or bt.minute >= 3):
        return "waiting for H4 close"
    if symbol == GOLD and gold.action(bt, None, s.get("day")) != "BUY":
        return "outside Asia entry window"
    return "waiting for signal" if s["status"] == "closed or stale" else s["status"]


def status():
    try:
        data = json.loads(FILE.read_text())
        now = time.time()
        print("Asia/SOL age seconds", round(now-data["updated"]))
        for symbol, s in data["symbols"].items():
            age = round(now-s["fresh"],1) if s["fresh"] else None
            print(symbol, display_status(symbol,s,now), "last fresh quote age (s)", age,
                  "open", list(s["open"]), "gaps", len(s["gaps"]), score(symbol,s,now))
    except (OSError, ValueError, LookupError, TypeError, ArithmeticError):
        print("Asia/SOL evidence unavailable")


if __name__ == "__main__":
    import sys
    if "--status" in sys.argv:
        status()
    else:
        from tools.research.risk_shadow import main
        main(FILE, VERSION, (GOLD, SOL), observe)
