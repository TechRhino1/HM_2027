"""Secondary checks of the exploratory candidates. No change to order routing."""
from collections import defaultdict
import csv
import json
from statistics import mean
import numpy as np
import pandas as pd

from tools.research.fresh24 import OUT, ROOT
from jarvis.forward_tests.gold_breakout_paper import bracket

KEY = ("symbol", "tf", "rule", "filtered")
def key(r):
    return tuple(r[k] for k in KEY)


def check():
    with (OUT/"summary.csv").open() as f:
        by = {(*key(r),r["window"]):r for r in csv.DictReader(f)}
    selected = {k[:4] for k in by if all(
        (x:=by.get((*k[:4],w))) and int(x["n"])>=30 and float(x["stress"])>0
        for w in ("train","test"))}
    raw = defaultdict(list)
    with (OUT/"fills.csv").open() as f:
        for row in csv.DictReader(f):
            if key(row) in selected:
                raw[key(row)].append(row)
    seen = set()
    result = []
    for k, rows in sorted(raw.items()):
        sym,tf,rule,filtered = k
        signature = (sym,tf,rule,tuple((i["entry"],i["side"]) for i in rows))
        if signature in seen:
            continue
        seen.add(signature)
        path = ROOT/"data/market/real"/sym/f"{sym}_{tf}_365d"
        meta = json.loads(path.with_suffix(".manifest.json").read_text())["meta"]
        df = pd.read_parquet(path.with_suffix(".parquet"))
        idx = pd.DatetimeIndex(pd.to_datetime(df.time,utc=True)).tz_localize(None)
        risk = 1.5*(np.maximum(df.high,df.close.shift()) - np.minimum(df.low,df.close.shift())).rolling(20).mean()
        spread = (df.spread*meta["point"]).where(df.spread>0,meta["typical_spread_pips"]*meta["pip_size"])
        values = [v.to_numpy() for v in (df.open,df.high,df.low,spread)]
        for w in ("train","test"):
            pnl, stress, weeks = [], [], defaultdict(list)
            for row in rows:
                if row["window"] != w:
                    continue
                dt = pd.Timestamp(row["entry"])
                i = idx.get_loc(dt)
                for mult, series in ((1,pnl),(2,stress)):
                    prices = [v[i:i+13] for v in values]
                    prices[-1] = mult * prices[-1]
                    series.append(bracket(int(row["side"]),risk.iloc[i-1],*prices))
                weeks[dt.strftime("%G-%V")].append(stress[-1])
            best = max(weeks,key=lambda day:sum(weeks[day]))
            trimmed = [v for day in weeks if day!=best for v in weeks[day]]
            result.append(dict(zip(KEY,k),window=w,n=len(pnl),timed_stress=float(by[(*k,w)]["stress"]),
                protected=mean(pnl),protected_stress=mean(stress),without_best_week=mean(trimmed),
                positive_weeks=sum(sum(v)>0 for v in weeks.values()),weeks=len(weeks)))
    out = pd.DataFrame(result)
    out.to_csv(OUT/"brackets.csv",index=False)
    print(out.round(4).to_string(index=False))


if __name__ == "__main__":
    check()
