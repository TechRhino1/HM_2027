"""Offline M5 scalping screen. Run with python -m tools.research.scalp_screen."""
import json
import numpy as np
import pandas as pd
from .hourly_selection import root, bracket

rows = []
for path in sorted(root.glob("*/*_M5_365d.parquet")):
    meta = json.loads(path.with_suffix(".manifest.json").read_text())
    assert meta["quality"]["ok"] and not meta["synthetic"]
    cfg = meta["meta"]
    df = pd.read_parquet(path)
    t = pd.DatetimeIndex(pd.to_datetime(df.time, utc=True))
    assert t.is_unique and t.is_monotonic_increasing
    c = df.close
    risk = (2*(np.maximum(df.high,c.shift())-np.minimum(df.low,c.shift())).rolling(20).mean()).to_numpy()
    spread = np.where(df.spread>0,df.spread*cfg["point"],cfg["typical_spread_pips"]*cfg["pip_size"])
    prices = [df[k].to_numpy() for k in ("open","high","low")]
    channel = (c>df.high.shift().rolling(12).max()).astype(int)-(c<df.low.shift().rolling(12).min()).astype(int)
    trend = c.ewm(span=36).mean()
    cross = (c>trend).astype(int).diff().fillna(0)
    rules = {"breakout":channel,"fade":-channel,"ema_cross":cross}
    fold = np.searchsorted(pd.to_datetime(["2026-02-01","2026-09-01","2026-12-18"],utc=True),t,side="right")-1
    ny = t.tz_convert("America/New_York")
    minutes = (ny.hour*60+ny.minute-1020)%1440
    for h in (3,6):
        valid = (fold>=0)&(fold<2)&(fold==np.roll(fold,-h))&(minutes+h*5<1440)
        valid &= (pd.DatetimeIndex(np.roll(t,-h))-pd.DatetimeIndex(np.roll(t,1))==pd.Timedelta(minutes=5*(h+1)))
        for name,signal in rules.items():
            side = np.roll(signal.to_numpy(),1)
            for cap in (.05,.15):
                free = 21
                result = [[],[]]
                for i in np.flatnonzero(valid & (side!=0) & np.roll((risk>0)&(spread<=risk*cap),1)):
                    if i<free:
                        continue
                    j=i+h
                    result[fold[i]].append([bracket(side[i],risk[i-1],*[p[i:j+1] for p in prices],spread[i:j+1]*k) for k in (1,2)])
                    free=j
                rows.append([meta["symbol"],name,h,cap,*[v for x in result for v in (len(x),*np.array(x).reshape(-1,2).sum(axis=0))]])
a=pd.DataFrame(rows,columns="symbol rule bars cap train_n train_net train_stress test_n test_net test_stress".split())
a.to_csv("reports/scalp_screen_20261219.csv",index=False)
b=a[a.train_n>=100].copy()
b["score"]=b.train_stress/b.train_n
best=b.loc[b.groupby("symbol").score.idxmax()]
print(len(a),len(best),best[best.score>0].round(3).to_string(index=False))
print(best[best.symbol.isin(["BTCUSD","ETHUSD","SOLUSD","ETHBTC","XAUUSD","USDCAD"])].round(2).to_string(index=False))
