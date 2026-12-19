"""BTCUSD H1 failed breakout. Market data in, paper journal out. No order interface."""
import json
import logging
import os
from pathlib import Path
import time

import numpy as np
import pandas as pd

from jarvis.data.broker_time import broker_utc_offset
from jarvis.data.symbol_registry import resolve
from jarvis.forward_tests.gold_breakout_paper import bracket

NAME = "btc_failed_break_12h"
HOUR = pd.Timedelta(hours=1)
LOG = logging.getLogger("JARVIS_ForwardTest")
POINT = 10.0 ** -resolve("BTCUSD").digits


def signal(closed):
    if len(closed) < 49:
        return None
    x = closed.tail(49)
    o,h,l,c,v = (x[k].to_numpy(float) for k in ("open","high","low","close","volume"))
    if not np.isfinite([o,h,l,c,v]).all() or min(l)<=0 or (h<l).any():
        return None
    if v[-1] <= np.quantile(v[:-1], .75):
        return None
    lo, hi = min(l[-25:-1]), max(h[-25:-1])
    side = 1 if l[-1]<lo<c[-1] and c[-1]>o[-1] else (
        -1 if h[-1]>hi>c[-1] and c[-1]<o[-1] else 0)
    risk = 2 * (np.maximum(h[-20:],c[-21:-1])-np.minimum(l[-20:],c[-21:-1])).mean()
    if side and 0 < float(x.spread.iloc[-1])*POINT <= .06*risk:
        return side, float(risk)


class BitcoinFailedBreakPaper:
    def __init__(self, orch, state_dir):
        self.orch = orch
        self.path = Path(state_dir) / f"lab_{NAME}_shadow.jsonl"
        self.state = self.path.with_suffix(".state.json")
        self.next_check = 0.
        LOG.info("FT_LAB %s registered for paper only", NAME)

    def step(self):
        from jarvis.forward_tests.base import forward_test_enabled
        if self.orch.mode != "demo" or time.monotonic() < self.next_check:
            return
        self.next_check = time.monotonic()+30
        try:
            if not forward_test_enabled(self.orch):
                return
            # The forming candle supplies only its open and spread for pricing.
            frame = self.orch.data_feed.fetch_rates("BTCUSD", timeframe="H1", num_bars=200,
                                                    include_current_bar=True)
            if frame is None or frame.attrs.get("data_source") != "LIVE_MT5":
                return
            now = pd.Timestamp.now(tz="UTC")
            offset = broker_utc_offset(symbols=["BTCUSD"])
            self.record(frame, now, offset)
        except Exception:
            LOG.exception("FT_LAB BTC failed breakout paper check skipped")

    def record(self, frame, now, offset):
        ts = pd.DatetimeIndex(pd.to_datetime(frame.time, utc=True))
        if len(ts)<50 or not ts.is_unique or not ts.is_monotonic_increasing:
            return
        bar = ts[-1]
        if not pd.Timedelta(0) <= now-bar < HOUR:
            return
        self.path.parent.mkdir(parents=True,exist_ok=True)
        state = json.loads(self.state.read_text()) if self.state.exists() else {}
        if state.get("last","") >= bar.isoformat():
            return
        p = state.get("pending")
        if p:
            start = pd.Timestamp(p["entry_utc"])
            if bar < start+12*HOUR:
                return
            i = ts.get_indexer([start])[0]
            if i<0 or not ts[i:i+13].equals(pd.date_range(start,periods=13,freq="h")):
                LOG.warning("FT_LAB %s missing hourly history; excluded %s", NAME, start)
                state["excluded"] = p
            else:
                x = frame.iloc[i:i+13]
                o,h,l,s = (x[k].to_numpy(float,copy=True) for k in ("open","high","low","spread"))
                s *= POINT
                o[0],s[0] = p["bid"],p["spread"]
                if not np.isfinite([o,h,l,s]).all() or min(s)<=0 or min(l)<=0 or (h<l).any():
                    LOG.warning("FT_LAB %s invalid quotes; excluded %s", NAME, start)
                    state["excluded"] = p
                else:
                    side,r = p["side"],p["risk"]
                    net = bracket(side,r,o,h,l,s)
                    row = dict(p,rule=NAME,symbol="BTCUSD",scored_utc=now.isoformat(),
                               net_r=net,stress_r=bracket(side,r,o,h,l,2*s)-.02,
                               net_pct=100*net*r/p["entry"])
                    if not self.path.exists() or json.loads(self.path.read_text().splitlines()[-1])["entry_utc"]!=p["entry_utc"]:
                        with self.path.open("a",encoding="utf8") as f:
                            f.write(json.dumps(row)+"\n")
                        LOG.info("FT_LAB %s paper result %.3fR", NAME, net)
            del state["pending"]
        state["last"] = bar.isoformat()
        state["status"] = "no signal"
        broker = bar+pd.Timedelta(seconds=offset)
        if now-bar >= pd.Timedelta(minutes=3):
            state["status"] = "late"
        elif not offset or broker.hour>=12:
            state["status"] = "offset unknown or crosses rollover"
        elif ts[-2] == bar-HOUR:
            pick = signal(frame.iloc[:-1])
            bid,spread = float(frame.open.iloc[-1]),float(frame.spread.iloc[-1])*POINT
            if pick and np.isfinite([bid,spread]).all() and bid>0 and spread>0:
                side,r = pick
                entry = bid+(spread if side>0 else 0)
                state["pending"] = dict(entry_utc=bar.isoformat(),side=side,risk=r,bid=bid,
                                        spread=spread,entry=entry,stop=entry-side*r,target=entry+side*2*r)
                state["status"] = "paper pending"
                LOG.info("FT_LAB %s paper entry %s", NAME, state["pending"])
        tmp = self.state.with_suffix(".tmp")
        tmp.write_text(json.dumps(state,allow_nan=False))
        os.replace(tmp,self.state)

