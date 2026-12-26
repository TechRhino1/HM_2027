"""Independent MT5 demo quote reader. No trading functions or synthetic fallback."""
import argparse
import json
import math
import time
from datetime import datetime, timezone

import pandas as pd

from jarvis.data.broker_time import broker_utc_offset
from jarvis.forward_tests.gold_momentum import GoldMomentum, BitcoinMomentum, signal
from jarvis.forward_tests.momentum_trials import (
    VERSION, PATH, identity, confirms, advance, verdict
)
from tools.research.adaptive_forward import atomic

MARKETS = {"XAUUSD": (GoldMomentum, "GOLD.i#"), "BTCUSD": (BitcoinMomentum, "BTCUSD#")}


def blank():
    return dict(open={}, closed=[], gaps=[], fresh=0, healthy=False, bar=0, status="waiting")


def invalidate(s, now, why):
    if s["open"]:
        s["gaps"].append(dict(time=now, reason=why, positions=s["open"]))
        s["reset"] = now*1000
        s["open"] = {}
    s.update(healthy=False, status=why)


def settle(s, ticks, now):
    for stamp, bid, ask in ticks:
        for name, p in list(s["open"].items()):
            result = advance(p, stamp, bid, ask)
            if result == "gap":
                invalidate(s, now, "tick gap")
                return False
            if result:
                s["closed"].append(result)
                del s["open"][name]
    return True


def enter(s, symbol, hour, quotes, bars, point, *, research_filter=None):
    cls, _ = MARKETS[symbol]
    stamp, bid, ask = quotes
    if s["bar"] >= hour or not 0 <= stamp/1000-hour < cls.ENTRY_SECONDS:
        return
    if len(bars) < cls.LENGTH+1 or len(bars) < 21 or bars.time.iloc[-1] != hour-3600:
        s.update(status="missing completed H1", healthy=False)
        return
    if not bars.time.is_monotonic_increasing or not bars.time.is_unique:
        s.update(status="unordered H1", healthy=False)
        return
    side, risk = signal(bars, cls.LENGTH)
    if not side:
        s.update(bar=hour, status="no H1 signal")
        return
    if not (0 < bid < ask and 0 < bars.spread.iloc[-1]*point <= cls.CAP*risk
            and ask-bid <= cls.CAP*risk):
        s["status"] = "spread blocked"
        return
    ok = (confirms(symbol, bars, side, risk) if research_filter is None
          else research_filter(symbol, bars, risk))
    s.update(bar=hour, status="candidate confirmed" if ok else "candidate filtered",
             signal=dict(hour=hour, side=side, confirmed=ok, risk=risk))
    # Only the existing candidate uses the M5 lock in advance().
    for variant in ("reference", "candidate" if research_filter is None else "filtered"):
        if variant in s["open"] or (variant!="reference" and not ok):
            continue
        s["open"][variant] = dict(variant=variant, side=side, opened=stamp, last=stamp,
            deadline=(hour+cls.HOLD*3600)*1000, entry=ask if side>0 else bid, risk=risk,
            spread_r=(ask-bid)/risk, peak=0., worst=0., stop=-1.)


def observe(mt, s, symbol, now, offset, *, research_filter=None):
    cls, broker = MARKETS[symbol]
    tick = mt.symbol_info_tick(broker)
    s["healthy"] = False
    if not tick or not 0 < tick.bid < tick.ask or not math.isfinite(tick.ask):
        s["status"] = "missing quote"
        return
    stamp = int(tick.time_msc)-offset*1000
    if not 0 <= now-stamp/1000 <= 10:
        s["status"] = "closed or stale"
        return
    if s["open"]:
        start = min(p["last"] for p in s["open"].values())
        if stamp-start>60000:
            invalidate(s, now, "observer interruption")
            return
        if stamp>start:
            def utc(ms):
                return datetime.fromtimestamp(ms/1000+offset,timezone.utc)
            batch = mt.copy_ticks_range(broker, utc(start-1000), utc(stamp+1000), mt.COPY_TICKS_ALL)
            if batch is None or not len(batch):
                s["status"] = "missing tick history"
                return
            ticks = [(int(t["time_msc"])-offset*1000, float(t["bid"]), float(t["ask"]))
                     for t in batch if start < int(t["time_msc"])-offset*1000 <= stamp]
            if not ticks or ticks[-1][0] != stamp or any(x[0]>y[0] for x,y in zip(ticks,ticks[1:])):
                s["status"] = "incomplete tick history"
                return
            if not settle(s,ticks,now):
                return
    s.update(fresh=stamp/1000, healthy=True)
    hour = int(now//3600)*3600
    if not cls.entry_hour(pd.Timestamp(hour,unit="s",tz="UTC")):
        s["status"] = "outside entry session"
        return
    if now-hour >= cls.ENTRY_SECONDS or s["bar"] >= hour or stamp < hour*1000:
        return
    count = 150 if research_filter is not None else 60
    raw = mt.copy_rates_from_pos(broker,mt.TIMEFRAME_H1,1,count)
    spec = mt.symbol_info(broker)
    if raw is None or len(raw)<count or not spec:
        s.update(status="missing H1 data",healthy=False)
        return
    bars = pd.DataFrame(raw)
    bars.time -= offset
    enter(s,symbol,hour,(stamp,tick.bid,tick.ask),bars,spec.point,research_filter=research_filter)


def run(mt, watch):
    account = mt.account_info()
    if not account or account.trade_mode != mt.ACCOUNT_TRADE_MODE_DEMO:
        raise RuntimeError("Demo required")
    data = json.loads(PATH.read_text()) if PATH.exists() else dict(version=VERSION,
        source="demo_ticks",account=identity(account),symbols={x:blank() for x in MARKETS})
    if data["version"]!=VERSION or data["account"]!=identity(account) or data["source"]!="demo_ticks":
        raise RuntimeError("Different trial version or account")
    def check():
        current = mt.account_info()
        if not current or current.trade_mode!=mt.ACCOUNT_TRADE_MODE_DEMO or identity(current)!=data["account"]:
            raise RuntimeError("Demo unavailable or changed")
    while True:
        check()
        terminal = mt.terminal_info()
        offset = broker_utc_offset(mt,symbols=["BTCUSD#"]) if terminal and terminal.connected else None
        for sym,s in data["symbols"].items():
            if offset is None:
                s.update(healthy=False,status="offline")
            else:
                try:
                    observe(mt,s,sym,time.time(),offset)
                except (ValueError,TypeError,RuntimeError,AttributeError,KeyError,IndexError) as exc:
                    s.update(healthy=False,status="feed error "+type(exc).__name__)
            s["summary"] = verdict(s)
        check()
        data["updated"] = time.time()
        try:
            atomic(PATH,data)
        except PermissionError:
            if not watch:
                raise
        if not watch:
            return
        time.sleep(4)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--watch",action="store_true")
    parser.add_argument("--status",action="store_true")
    args = parser.parse_args()
    if args.status:
        data = json.loads(PATH.read_text())
        print("Age seconds",round(time.time()-data["updated"]))
        for symbol,s in data["symbols"].items():
            print(symbol,s["status"],"open",s["open"],"gaps",len(s["gaps"]),verdict(s))
        from tools.research.risk_shadow import status
        status()
        return
    import MetaTrader5 as mt
    import msvcrt
    PATH.parent.mkdir(exist_ok=True,parents=True)
    with PATH.with_suffix(".lock").open("a+b") as lock:
        lock.seek(0)
        try:
            msvcrt.locking(lock.fileno(),msvcrt.LK_NBLCK,1)
        except OSError:
            return
        if not mt.initialize(timeout=10000):
            raise RuntimeError("Terminal unavailable")
        try:
            run(mt,args.watch)
        finally:
            mt.shutdown()


if __name__=="__main__":
    main()
