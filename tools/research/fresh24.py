"""Offline, fixed-rule comparisons. Never writes deployment evidence."""
from pathlib import Path
import json
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "reports/fresh24"
PERIODS = {"train": ("2025-12-19", "2026-06-14"),
           "test": ("2026-06-17", "2026-12-18")}


def simulate(df, point, fallback, tf, symbol):
    ts = pd.to_datetime(df.time, utc=True).dt.tz_localize(None)
    if not ts.is_monotonic_increasing or not ts.is_unique:
        raise ValueError(symbol)
    close = df.close
    high, low = df.high, df.low
    atr = (np.maximum(high, close.shift()) - np.minimum(low, close.shift())).rolling(20).mean()
    slow = close.ewm(span=100, adjust=False).mean()
    fast = close.ewm(span=20, adjust=False).mean()
    rules = {
        "breakout": (close > high.shift().rolling(20).max()).astype(int)
                    - (close < low.shift().rolling(20).min()).astype(int),
        "pullback": ((fast > slow) & (close.shift() <= fast.shift()) & (close > fast)).astype(int)
                    - ((fast < slow) & (close.shift() >= fast.shift()) & (close < fast)).astype(int)
    }
    spread = (df.spread * point).where(df.spread > 0, fallback).to_numpy()
    prices = df.open.to_numpy()
    risk = (1.5 * atr).to_numpy()
    for window, (a, b) in PERIODS.items():
        eligible = np.flatnonzero((ts >= a) & (ts < b))
        if len(eligible) < 114:
            continue
        for name, signals in rules.items():
            sig = signals.to_numpy()
            for filtered in (False, True):
                free = max(101, eligible[0])
                for i in np.flatnonzero(sig) + 1:
                    if i < free or i + 12 > eligible[-1]:
                        continue
                    r = risk[i-1]
                    if not np.isfinite(r) or r <= 0 or (filtered and spread[i-1] > 0.08*r):
                        continue
                    # Fixed 12-bar holding period. Bid bars, buy at ask and sell at bid.
                    direction = sig[i-1]
                    gross = direction*(prices[i+12]-prices[i])/r
                    cost = spread[i if direction == 1 else i+12]/r
                    yield dict(symbol=symbol, tf=tf, rule=name, filtered=filtered,
                               window=window, entry=ts.iloc[i], exit=ts.iloc[i+12],
                               side=direction, gross=gross, cost=cost, net=gross-cost,
                               stress=gross-2*cost)
                    free = i+12


def main():
    from jarvis.data.symbol_registry import all_symbols
    OUT.mkdir(exist_ok=True, parents=True)
    rows = []
    for spec in all_symbols():
        sym = spec.canonical
        for tf in ("M5", "M15", "H1", "H4"):
            base = ROOT / "data/market/real" / sym / f"{sym}_{tf}_365d"
            meta = json.loads(base.with_suffix(".manifest.json").read_text())
            if meta["synthetic"] or not meta["quality"]["ok"] or meta["requested_symbol"] != sym:
                raise ValueError(sym)
            m = meta["meta"]
            rows.extend(simulate(pd.read_parquet(base.with_suffix(".parquet")), m["point"],
                                 m["typical_spread_pips"]*m["pip_size"], tf, sym))
    trades = pd.DataFrame(rows)
    trades.to_csv(OUT / "fills.csv", index=False)
    key = ["symbol","tf","rule","filtered","window"]
    summary = trades.groupby(key).agg(n=("net","size"),gross=("gross","mean"),cost=("cost","mean"),
        net=("net","mean"),stress=("stress","mean"),win=("net",lambda x:(x>0).mean()),
        dd=("net",lambda x: (x.cumsum().cummax().clip(lower=0)-x.cumsum()).max()))
    summary.to_csv(OUT / "summary.csv")
    print(summary.groupby(["window","filtered","tf"])[["gross","cost","net","stress"]].mean())
    print("Symbols",trades.symbol.nunique(), "rows",len(summary))


if __name__ == "__main__":
    main()
