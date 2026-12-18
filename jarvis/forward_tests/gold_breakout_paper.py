"""Demo-only shadow test of the frozen December 18 gold breakout. No order path.

Score only closed MT5 bars. Wait for the full 12-bar horizon even on early exits,
so neither a stop nor a restart creates extra entries. Bar spread approximates ask.
"""
import json
import logging
import os
import time
from pathlib import Path

import numpy as np
import pandas as pd

NAME = "gold_h1_breakout_20"
LOG = logging.getLogger("JARVIS_ForwardTest")


def signal(bars):
    if len(bars) < 21:
        return None
    x = bars.iloc[-21:]
    h, l, c = (x[k].to_numpy(dtype=float) for k in ("high", "low", "close"))
    if not np.isfinite([h,l,c]).all() or (h < l).any() or (l <= 0).any():
        return None
    side = 1 if c[-1] > h[:-1].max() else -1 if c[-1] < l[:-1].min() else 0
    risk = 1.5 * (np.maximum(h[1:], c[:-1]) - np.minimum(l[1:], c[:-1])).mean()
    if side and risk > 0:
        return side, float(risk)


def bracket(direction, r, opens, highs, lows, spreads):
    """One risk unit stop, two unit target. Pessimistic when both touched."""
    entry = opens[0] + (spreads[0] if direction > 0 else 0)
    for i in range(len(opens)-1):
        offset = spreads[i] if direction < 0 else 0
        at_open = (opens[i] + offset - entry)*direction/r
        worst = ((lows[i] if direction > 0 else highs[i]) + offset - entry)*direction/r
        best = ((highs[i] if direction > 0 else lows[i]) + offset - entry)*direction/r
        if at_open <= -1:
            return at_open
        if at_open >= 2:
            return 2.
        if worst <= -1:
            return -1.
        if best >= 2:
            return 2.
    return (opens[-1] + (spreads[-1] if direction < 0 else 0) - entry)*direction/r


class GoldBreakoutPaper:
    def __init__(self, orch, state_dir):
        self.orch = orch
        self.path = Path(state_dir) / f"lab_{NAME}_shadow.jsonl"
        self.state_path = self.path.with_suffix(".state.json")
        self.last_check = 0.

    def step(self):
        from jarvis.forward_tests.research_leads import forward_test_enabled
        if str(self.orch.mode).lower() != "demo" or not forward_test_enabled(self.orch):
            return
        now = time.time()
        if now - self.last_check < 120:
            return
        self.last_check = now
        try:
            df = self.orch.data_feed.fetch_rates("XAUUSD", timeframe="H1", num_bars=120,
                                                 include_current_bar=False)
            if df is None or df.attrs.get("data_source") != "LIVE_MT5" or len(df) < 21:
                return
            self.record(df, pd.Timestamp(now, unit="s", tz="UTC"))
        except Exception:
            LOG.exception("Gold breakout shadow journal skipped")

    def record(self, df, now):
        ts = pd.DatetimeIndex(pd.to_datetime(df.time, utc=True))
        if not ts.is_unique or not ts.is_monotonic_increasing:
            return
        if not pd.Timedelta(hours=1) <= now-ts[-1] < pd.Timedelta(minutes=70):
            return
        self.path.parent.mkdir(parents=True, exist_ok=True)
        state = json.loads(self.state_path.read_text()) if self.state_path.exists() else {}
        stamp = ts[-1].isoformat()
        if state.get("last", "") >= stamp:
            return
        if "pending" in state:
            p = state["pending"]
            if pd.Timestamp(p["signal"]) not in ts:
                LOG.warning("Gold paper history gap, discarding unscorable signal")
                del state["pending"]
            else:
                start = ts.get_loc(pd.Timestamp(p["signal"])) + 1
                if len(ts)-start < 13:
                    return
                x = df.iloc[start:start+13]
                o,h,l,s = (x[k].to_numpy(dtype=float) for k in ("open","high","low","spread"))
                if np.isfinite([o,h,l,s]).all() and (s>0).all() and (l>0).all() and (h>=l).all():
                    from jarvis.data.symbol_registry import resolve
                    s = s * 10.**(-resolve("XAUUSD").digits)
                    side,r = p["side"],p["risk"]
                    net = bracket(side,r,o,h,l,s)
                    row = dict(p, rule=NAME, symbol="XAUUSD", entry_utc=ts[start].isoformat(),
                               scored_utc=now.isoformat(), net_r=net, stress_r=bracket(side,r,o,h,l,s*2),
                               net_pct=100*net*r/(o[0]+(s[0] if side>0 else 0)))
                    if not self.path.exists() or json.loads(self.path.read_text().splitlines()[-1])["signal"] != p["signal"]:
                        with self.path.open("a", encoding="utf8") as f:
                            f.write(json.dumps(row)+"\n")
                else:
                    LOG.warning("Gold paper sample excluded for incomplete quotes")
                del state["pending"]
        pick = signal(df)
        if pick:
            state["pending"] = dict(signal=stamp,side=pick[0],risk=pick[1])
        state["last"] = stamp
        tmp = self.state_path.with_suffix(".tmp")
        tmp.write_text(json.dumps(state))
        os.replace(tmp,self.state_path)
