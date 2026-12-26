"""Historical H1 sensitivity study. Local demo data, no trading functions."""
from pathlib import Path

import numpy as np
import pandas as pd


def replay(h, symbol, point):
    if not h.index.is_monotonic_increasing or not h.index.is_unique:
        raise ValueError("bad bar order")
    prev = h.close.shift()
    atr = (np.maximum(h.high,prev)-np.minimum(h.low,prev)).rolling(20).mean()
    trend = h.close.ewm(span=100, adjust=False).mean()
    volume = h.tick_volume.shift().rolling(24).median()
    impulse = h.close.diff(12)
    past_high = h.high.shift().rolling(12).max()
    past_low = h.low.shift().rolling(12).min()
    spread = h.spread.to_numpy()*point
    bars = h[["open","high","low","close"]].to_numpy()
    free = {}
    for j in range(121,len(h)-6):
        t = h.index[j]
        # Broker clock. All positions exit before midnight.
        if not 2022 <= t.year <= 2026 or t.hour>=18 or t-h.index[j-24]!=pd.Timedelta(hours=24):
            continue
        if h.index[j+6]-t!=pd.Timedelta(hours=6):
            continue
        i = j-1
        r = 2*atr.iloc[i]
        if not np.isfinite(r) or r<=0 or not 0<spread[j]<=.15*r or min(spread[j:j+7])<=0:
            continue
        direction = int(np.sign(impulse.iloc[i]))
        failed_up = bars[i,1]>past_high.iloc[i] and bars[i,3]<past_high.iloc[i] and bars[i,3]<bars[i,0]
        failed_down = bars[i,2]<past_low.iloc[i] and bars[i,3]>past_low.iloc[i] and bars[i,3]>bars[i,0]
        active = h.tick_volume.iloc[i] >= volume.iloc[i]
        for rule,side in (("momentum",direction if abs(impulse.iloc[i])>r else 0),
                          ("reversal",int(failed_down)-int(failed_up))):
            if not side:
                continue
            for mode in ("plain","trend_volume"):
                key=rule,mode
                if j<free.get(key,0) or (mode=="trend_volume" and
                        (not active or side*(bars[i,3]-trend.iloc[i])<=0)):
                    continue
                entry=bars[j,0]+(spread[j] if side==1 else 0)
                for k in range(j,j+7):
                    op,hi,lo,_ = side*(bars[k]+(spread[k] if side<0 else 0)-entry)/r
                    if op>=2:
                        ret=2.
                    elif k==j+6:
                        ret=op
                    elif min(lo,hi)<=-1:
                        ret=min(op,-1.)
                    elif max(hi,lo)>=2:
                        ret=2.
                    else:
                        continue
                    free[key]=k+1
                    yield dict(symbol=symbol,rule=rule,mode=mode,year=t.year,
                               net=ret-.02,stress=ret-.02-spread[j]/r)
                    break


def main():
    import MetaTrader5 as mt
    if not mt.initialize(timeout=8000):
        raise RuntimeError("terminal unavailable")
    inputs=[]
    try:
        for sym in ("ETCUSD#", "SOLUSD#"):
            if mt.account_info().trade_mode!=mt.ACCOUNT_TRADE_MODE_DEMO:
                raise RuntimeError("demo required")
            bars=pd.DataFrame(mt.copy_rates_from_pos(sym,mt.TIMEFRAME_H1,1,45000))
            bars.time=pd.to_datetime(bars.time,unit="s")
            inputs.append((bars.set_index("time"),sym,mt.symbol_info(sym).point))
            print(sym,len(bars),bars.time.iloc[0],bars.time.iloc[-1],flush=True)
    finally:
        mt.shutdown()
    rows=pd.DataFrame([x for args in inputs for x in replay(*args)])
    keys=["symbol","rule","mode"]
    def report(g):
        return g.agg(n=("stress","size"),net=("net","sum"),stress=("stress","sum"),
                     without_best=("stress",lambda x:x.sum()-x.max()),
                     drawdown=("stress",lambda x:(x.cumsum().cummax().clip(lower=0)-x.cumsum()).max()))
    yearly=report(rows.groupby(keys+["year"]))
    print(yearly.stress.unstack().round(2))
    print(report(rows.groupby(keys)).round(2))
    yearly.round(4).to_csv(Path(__file__).resolve().parents[2]/"reports/crypto_intraday_dec27.csv")


if __name__=="__main__":
    main()
