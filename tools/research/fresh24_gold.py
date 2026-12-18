"""Cost and rollover sensitivity of gold breakout using smaller M5 fills."""
import csv
import json
from collections import Counter
from datetime import timedelta
import numpy as np
import pandas as pd
from jarvis.forward_tests.gold_breakout_paper import bracket
from jarvis.market.sessions import SessionEngine, next_rollover, ROLLOVER_FLATTEN_MIN, ROLLOVER_ENTRY_CUTOFF_MIN
from tools.research.fresh24 import OUT, ROOT


def main():
    base = ROOT/"data/market/real/XAUUSD"
    bars = {}
    for tf in ("M5","H1"):
        bars[tf] = pd.read_parquet(base/f"XAUUSD_{tf}_365d.parquet").set_index("time")
        bars[tf].index = pd.to_datetime(bars[tf].index, utc=True)
    m = bars["M5"]
    h = bars["H1"]
    info = json.loads((base/"XAUUSD_M5_365d.manifest.json").read_text())["meta"]
    risk = 1.5*(np.maximum(h.high,h.close.shift())-np.minimum(h.low,h.close.shift())).rolling(20).mean()
    skipped = Counter()
    scored = []
    with (OUT/"fills.csv").open() as file:
        signals = [r for r in csv.DictReader(file) if (r["symbol"],r["rule"],r["tf"],r["filtered"]) ==
                   ("XAUUSD","breakout","H1","False")]
    for row in signals:
        t = pd.Timestamp(row["entry"],tz="UTC")
        end = pd.Timestamp(row["exit"],tz="UTC")
        roll = next_rollover(t.to_pydatetime())
        weekend = SessionEngine.minutes_to_week_close("XAUUSD",t.to_pydatetime())
        if roll-t <= timedelta(minutes=ROLLOVER_ENTRY_CUTOFF_MIN) or (weekend is not None and weekend <= 240):
            skipped["entry cutoff"] += 1
            continue
        flat = min(end,roll-timedelta(minutes=ROLLOVER_FLATTEN_MIN))
        if weekend is not None:
            flat = min(flat,t+timedelta(minutes=weekend-30))
        x = m.loc[t:flat]
        if len(x)<2 or x.index[0]!=t or x.index[-1]!=flat or (x.index.to_series().diff()>pd.Timedelta(minutes=5)).any():
            skipped["missing M5 coverage"] += 1
            continue
        o,hi,lo,s = [x[k].to_numpy(dtype=float) for k in ("open","high","low","spread")]
        spread = np.where(s>0,s*info["point"],info["typical_spread_pips"]*info["pip_size"])
        r = risk.iloc[h.index.get_loc(t)-1]
        vals = [bracket(int(row["side"]),r,o,hi,lo,spread*j) for j in (1,2)]
        scored.append(dict(window=row["window"],entry=t,deadline=flat,cut_short=flat<end,
                           net=vals[0],stress=vals[1],week=t.strftime("%G-%V")))
    out = pd.DataFrame(scored)
    out.to_csv(OUT/"gold_rollover.csv",index=False)
    print(skipped)
    for name,g in out.groupby("window"):
        weekly = g.groupby("week").stress.sum()
        print(name,len(g),g.cut_short.sum(),g.net.mean(),g.stress.mean(),g[g.week!=weekly.idxmax()].stress.mean())


if __name__ == "__main__":
    main()
