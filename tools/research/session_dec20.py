"""Replay completed H1 momentum signals and audit ETHUSD historical costs."""
import json
from pathlib import Path
import numpy as np
import pandas as pd
from jarvis.forward_tests.gold_breakout_paper import bracket

out = Path("reports/session_dec20")
out.mkdir(exist_ok=True)
def load(symbol):
    path = Path(f"data/market/real/{symbol}/{symbol}_H1_365d.parquet")
    meta = json.loads(path.with_suffix(".manifest.json").read_text())
    assert meta["quality"]["ok"] and not meta["synthetic"]
    df = pd.read_parquet(path)
    t = pd.DatetimeIndex(pd.to_datetime(df.time, utc=True))
    assert t.is_unique and t.is_monotonic_increasing
    atr = (np.maximum(df.high,df.close.shift())-np.minimum(df.low,df.close.shift())).rolling(20).mean()
    return df,t,atr,df.spread.to_numpy()*meta["meta"]["point"]

d,t,atr,sp = load("ETHUSD")
from jarvis.backtesting.engine import bar_spread_pips
from jarvis.data.symbol_registry import resolve
spec = resolve("ETHUSD")
assert np.allclose([bar_spread_pips(b,spec,190)*spec.pip_size for b in d.to_dict("records")],sp)
for name,a,b in [("train","2026-01-10","2026-06-17"),("holdout","2026-06-19","2026-12-20")]:
    mask=(t>=a)&(t<b)
    print(name,mask.sum(),"spread, ATR20, cost/1.5ATR",np.median(sp[mask]),atr[mask].median(),np.median(((sp/atr+.02)/1.5)[mask]))
d,t,atr,sp=load("BTCUSD")
ny=t.tz_convert("America/New_York")
o,h,l=[d[k].to_numpy() for k in ("open","high","low")]
risk=1.5*atr.to_numpy()
move=d.close.diff(48).to_numpy()
splits=pd.to_datetime(["2025-12-20","2026-06-19","2026-08-19","2026-10-19","2026-12-20"],utc=True)
events=[]
for i in np.flatnonzero(abs(move)>risk)+1:
    j=i+8
    if j>=len(t) or (ny[i].hour-17)%24+8>=24 or t[j]-t[i-1]!=pd.Timedelta(hours=9):continue
    fold=splits.searchsorted(t[i],side="right")-1
    if fold<0 or fold>=4 or t[j]>=splits[fold+1]:continue
    r=risk[i-1]
    if min(sp[i-1:j+1])<=0 or max(sp[i-1],sp[i])>.25*r:continue
    side=int(np.sign(move[i-1]))
    def replay(mult):
        s=sp[i:j+1]*mult
        entry=o[i]+(s[0] if side>0 else 0)
        for k in range(8):
            off=s[k] if side<0 else 0
            low=(l[i+k]+off-entry)*side/r
            high=(h[i+k]+off-entry)*side/r
            if min(low,high)<=-1 or max(low,high)>=2:break
        return bracket(side,r,o[i:j+1],h[i:j+1],l[i:j+1],s),i+k+1
    events.append((i,fold,side,replay(1),replay(2)))
rows=[]
for start in (12,11,10,8,6,4,0):
    for cooldown in (8,6,4,2,1):
        for stress in (0,1):
            free=0
            for i,fold,side,normal,double in events:
                if i<free or not start<=t[i].hour<18:continue
                net,exit_index=double if stress else normal
                rows.append((start,cooldown,stress,fold,t[i],side,net-.02*stress))
                free=max(i+cooldown,exit_index)
x=pd.DataFrame(rows,columns="start cooldown stress fold time side net".split())
x.to_csv(out/"trades.csv",index=False)
g=x.groupby(["start","cooldown","stress","fold"]).net.agg(["size","sum","mean","max"]).reset_index()
g.to_csv(out/"folds.csv",index=False)
print(g.pivot(index=["start","cooldown"],columns=["stress","fold"],values="sum").round(2).to_string())
print(x.query("start==12 and cooldown==8 and stress==0").groupby("fold").net.agg(["size","sum"]))
