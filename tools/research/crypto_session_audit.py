"""Read-only data inputs. Independent session comparisons, not order signals."""
import json
import numpy as np
import pandas as pd

from tools.research.metal_btc_check import ROOT, FOLDS, outcome


def paths(symbol):
    folder = ROOT/"data/market/real"/symbol
    def read(tf):
        path = folder / f"{symbol}_{tf}_365d.parquet"
        meta = json.loads(path.with_suffix(".manifest.json").read_text())
        if meta["synthetic"] or meta["symbol"] != symbol:
            raise ValueError(symbol)
        frame = pd.read_parquet(path).set_index("time").sort_index()
        if not frame.index.is_unique:
            raise ValueError("duplicate prices")
        frame.spread = frame.spread * meta["meta"]["point"]
        return frame
    h, m = read("H1"), read("M5")
    prev = h.close.shift()
    risk = (np.maximum(h.high,prev)-np.minimum(h.low,prev)).rolling(20).mean()*1.5
    move = h.close.diff(48)
    med = h.tick_volume.groupby([h.index.hour,h.index.day_of_week>=5]).transform(
        lambda x: x.shift().rolling(20,min_periods=8).median())
    hist = m[["open","high","low","close","spread"]].to_numpy()
    index = m.index.to_numpy(dtype="datetime64[s]").astype("int64")
    hourly = h.index.to_numpy(dtype="datetime64[s]").astype("int64")
    for i in np.flatnonzero((move.abs()>risk).to_numpy()):
        start = h.index[i]+pd.Timedelta(hours=1)
        if start.year != 2026 or start.month==1 and start.day<10:
            continue
        if (start.tz_convert("America/New_York").hour-17)%24+8>=24:
            continue
        if hourly[i]-hourly[i-48]!=48*3600:
            continue
        j = int(np.searchsorted(index,hourly[i]+3600))
        if j+96>=len(index) or index[j]!=hourly[i]+3600 or index[j+96]-index[j]!=8*3600:
            continue
        rows=hist[j:j+97]
        dist=risk.iloc[i]
        if (not np.isfinite(rows).all() or rows[:,4].min()<=0 or
                not 0<h.spread.iloc[i]<=.25*dist or rows[0,4]>.25*dist):
            continue
        side=int(np.sign(move.iloc[i]))
        entry=rows[0,0]+(rows[0,4] if side>0 else 0)
        path=side*(rows[:,:4]+(rows[:,4:5] if side<0 else 0)-entry)/dist
        volume=h.tick_volume.iloc[i] >= med.iloc[i]
        trend=side*(h.close.iloc[i]-h.close.iloc[i-6])>0
        yield start, path, rows[0,4]/dist, volume, trend


def compare(symbol):
    busy, results = {}, []
    for start,path,cost,volume,trend in paths(symbol):
        exits={lock:outcome(path,lock) for lock in ("original","half","one")}
        for hour in (12,8,0):
            if not hour<=start.hour<18:
                continue
            for mode,accept in (("all",True),("same_hour_volume",volume),("volume_and_trend",volume and trend)):
                if not accept:
                    continue
                for lock,(ret,bars) in exits.items():
                    key=hour,mode,lock
                    if key in busy and busy[key]>start:
                        continue
                    busy[key]=start+pd.Timedelta(minutes=5*bars)
                    results.append(dict(symbol=symbol,start_utc=hour,rule=mode,lock=lock,
                        period=FOLDS[(start.month-1)//4],time=start,weekend=int(start.weekday()>=5),
                        net=ret-.02,stress=ret-.02-cost))
    return pd.DataFrame(results)


if __name__=="__main__":
    all_rows=pd.concat([compare(s) for s in ("BTCUSD","ETHUSD","SOLUSD","ETHBTC")])
    groups=["symbol","start_utc","rule","lock","period"]
    agg=all_rows.groupby(groups).agg(trades=("net","size"),weekends=("weekend","sum"),
        net=("net","sum"),stress=("stress","sum"),
        drawdown=("stress",lambda x:(x.cumsum().cummax().clip(lower=0)-x.cumsum()).max()))
    agg.round(4).to_csv(ROOT/"reports/crypto_session_audit_dec27.csv")
    print("covered",all_rows.groupby("symbol").time.agg(["min","max"]))
    print("BTCUSD baseline")
    print(agg.loc[("BTCUSD",slice(None),"all","original",slice(None)),:].round(2))
    print("positive after stress all periods with 30+ trades per period")
    good=agg.groupby(level=[0,1,2,3]).filter(lambda g:len(g)==3 and min(g.trades)>=30 and min(g.stress)>0)
    print(good.stress.unstack().round(2).head(18))
