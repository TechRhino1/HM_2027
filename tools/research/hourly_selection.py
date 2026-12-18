"""Offline hourly walk-forward comparison on the December 2026 broker snapshot."""
from pathlib import Path
import json
import numpy as np
import pandas as pd
from jarvis.forward_tests.gold_breakout_paper import bracket

root = Path("data/market/real")
out = Path("reports/hourly_selection")
out.mkdir(exist_ok=True)
periods = pd.to_datetime(["2025-12-19","2026-06-17","2026-08-17","2026-10-17","2026-12-18"],utc=True)

def simulate(path, lengths=(12,36), horizons=(3,6), caps=(0.05,0.15)):
    meta=json.loads(path.with_suffix(".manifest.json").read_text())
    assert meta["quality"]["ok"] and not meta["synthetic"]
    symbol=meta["symbol"]
    info=meta["meta"]
    df=pd.read_parquet(path)
    t=pd.DatetimeIndex(pd.to_datetime(df.time,utc=True))
    assert t.is_unique and t.is_monotonic_increasing
    ny=t.tz_convert("America/New_York")
    c=df.close
    risk=(1.5*(np.maximum(df.high,c.shift())-np.minimum(df.low,c.shift())).rolling(20).mean()).to_numpy()
    spread=np.where(df.spread>0,df.spread*info["point"],info["typical_spread_pips"]*info["pip_size"])
    prices=[df[k].to_numpy() for k in ("open","high","low")]
    for length in lengths:
        z=(c-c.rolling(length).mean())/c.rolling(length).std()
        rules={"fade": -np.sign(z)*(abs(z)>1.8),
               "channel": (c>df.high.shift().rolling(length).max()).astype(int)-(c<df.low.shift().rolling(length).min()).astype(int),
               "momentum": np.sign(c.diff(length))*(abs(c.diff(length))>risk)}
        for name,signal in rules.items():
            values=signal.fillna(0).to_numpy()
            candidates=np.flatnonzero(values)+1
            for horizon in horizons:
                for cap in caps:
                    free=40
                    for i in candidates:
                        j=i+horizon
                        if i<free or j>=len(t) or not risk[i-1]>0 or spread[i-1]>cap*risk[i-1]:
                            continue
                        if (ny[i].hour-17)%24+horizon>=24 or t[i]-t[i-1]!=pd.Timedelta(hours=1):
                            continue
                        period=periods.searchsorted(t[i],side="right")-1
                        if period<0 or period>=4 or t[j]>=periods[period+1]:
                            continue
                        # Include actual gaps in fills. Flag gaps for sensitivity checks.
                        gap=t[j]-t[i]!=pd.Timedelta(hours=horizon)
                        bars=[p[i:j+1] for p in prices]
                        returns=[bracket(values[i-1],risk[i-1],*bars,spread[i:j+1]*k) for k in (0,1,2)]
                        yield (symbol,f"{name}-{length}-{horizon}-{cap}",period,t[i],gap,*returns)
                        free=j

def main(crypto=False):
    out = Path('reports/crypto_long' if crypto else 'reports/hourly_selection')
    out.mkdir(exist_ok=True)
    args=((24,72),(8,12),(0.1,0.25)) if crypto else ()
    trades=pd.DataFrame((r for path in sorted(root.glob("*/*_H1_365d.parquet")) if not crypto or path.parent.name in {'BTCUSD','ETHUSD','SOLUSD','ETHBTC'} for r in simulate(path,*args)),
        columns="symbol rule period entry gap gross net stress".split())
    trades.to_csv(out/"trades.csv",index=False)
    grid=trades.groupby(["symbol","rule","period"]).agg(n=("net","size"),gross=("gross","mean"),net=("net","mean"),stress=("stress","mean"))
    grid.to_csv(out/"grid.csv")
    rows=[]
    for symbol,group in trades.groupby("symbol"):
        for period in (1,2,3):
            train=group[group.period<period].groupby("rule").stress.agg(["size","mean","std"])
            score=train["mean"]-train["std"]/np.sqrt(train["size"])
            valid=score[train["size"]>=40]
            if valid.empty:
                rows.append((symbol,period,"none",False,0,0,0,0,0,0))
                continue
            rule=valid.idxmax()
            test=group[(group.rule==rule)&(group.period==period)]
            rows.append((symbol,period,rule,valid.max()>0,len(test),test.net.sum(),test.stress.sum(),test.gross.sum(),test.gap.sum(),test.loc[~test.gap,"stress"].sum()))
    folds=pd.DataFrame(rows,columns="symbol fold rule qualified n net stress gross gaps continuous_stress".split())
    folds.to_csv(out/"folds.csv",index=False)
    print(folds[folds.qualified].round(3).to_string(index=False))
    print(trades.symbol.nunique(),len(trades),trades.groupby(["symbol","rule"]).ngroups)
    print(folds.groupby("qualified")[["n","gross","net","stress","gaps"]].sum())
if __name__=="__main__":
    import sys
    main('--crypto' in sys.argv)
