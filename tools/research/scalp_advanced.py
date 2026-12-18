"""M5 screen with completed hourly confirmation. Run python -m tools.research.scalp_advanced."""
import json
import sys
from pathlib import Path
import numpy as np
import pandas as pd
from .hourly_selection import root, bracket

CRYPTO = "--crypto-m15" in sys.argv
HOLD = 3 if CRYPTO else 6
MINUTES = 15 if CRYPTO else 5
OUT = Path("reports/crypto_m15" if CRYPTO else "reports/scalp_advanced")
OUT.mkdir(exist_ok=True)
DATES = pd.to_datetime(["2026-02-01","2026-09-01","2026-11-01","2026-12-18"], utc=True)


def returns(prices, spread, idx, direction, stop, target):
    """Columns are gross, quoted spread and doubled spread. Stop first on ambiguous bars."""
    mult = np.arange(3)[:, None]
    op, high, low = prices
    entry = op[idx] + mult * spread[idx] * (direction > 0)
    def mark(price, k):
        quote = price + mult * spread[idx+k] * (direction < 0)
        return direction * (quote-entry) / stop
    result = mark(op[idx+HOLD], HOLD)
    for k in reversed(range(HOLD)):
        at = mark(op[idx+k], k)
        a = mark(high[idx+k], k)
        b = mark(low[idx+k], k)
        result = np.select([at<=-1, at>=target, np.minimum(a,b)<=-1, np.maximum(a,b)>=target],
                           [at,target,-1,target], default=result)
    return result.T


def screen(path):
    meta = json.loads(path.with_suffix(".manifest.json").read_text())
    assert meta["quality"]["ok"] and not meta["synthetic"]
    info = meta["meta"]
    df = pd.read_parquet(path).set_index("time")
    t = df.index = pd.DatetimeIndex(pd.to_datetime(df.index,utc=True))
    assert t.is_unique and t.is_monotonic_increasing
    prices = [df[k].to_numpy() for k in ("open","high","low")]
    spread = np.where(df.spread>0,df.spread*info["point"],info["typical_spread_pips"]*info["pip_size"])
    c = df.close
    tr = np.maximum(df.high,c.shift()) - np.minimum(df.low,c.shift())
    atr = tr.rolling(20).mean()
    active = atr > atr.rolling(288).median()
    hourly = c.resample("1h",label="right",closed="left").last().dropna()
    trend = np.sign(hourly.diff(6)).reindex(t,method="ffill",tolerance=pd.Timedelta(minutes=59))
    high = df.high.shift().rolling(12).max()
    low = df.low.shift().rolling(12).min()
    breakout = (c>high).astype(int)-(c<low).astype(int)
    rejection = ((df.low<low)&(c>low)).astype(int)-((df.high>high)&(c<high)).astype(int)
    ema = c.ewm(span=20).mean()
    cross = (c>ema).astype(int).diff()
    rules = {"trend_break":breakout.where(active,0), "quiet_reversal":rejection.where(~active,0),
             "pullback":cross, "volume_break":breakout.where(df.tick_volume>df.tick_volume.rolling(36).median(),0)}
    fold = DATES.searchsorted(t,side="right")-1
    ny = t.tz_convert("America/New_York")
    valid = (fold>=0)&(fold<3)&(fold==np.roll(fold,-HOLD))&((ny.hour*60+ny.minute-1020)%1440+HOLD*MINUTES<1440)
    valid &= (t.to_series().shift(-HOLD)-t.to_series().shift(1)==pd.Timedelta(minutes=(HOLD+1)*MINUTES)).to_numpy()
    valid[:310] = False
    for name,raw in rules.items():
        side = raw.shift().fillna(0).to_numpy()
        ok = valid & (side!=0)
        if name!="quiet_reversal":
            ok &= side==trend.to_numpy()
        for width in (2,4):
            risk = width*atr.shift().to_numpy()
            for cap in (.08,.20):
                eligible = ok & (risk>0) & (np.roll(spread,1)<=risk*cap)
                for session,start,end in [("all",0,24),("EU",7,11),("US",13,17)]:
                    free = 0
                    indices = []
                    for i in np.flatnonzero(eligible & (t.hour>=start) & (t.hour<end)):
                        if i>=free:
                            indices.append(i)
                            free = i+HOLD
                    idx = np.asarray(indices,dtype=int)
                    for exit_name,target in [("fixed",2.),("adaptive",np.where(active.shift().to_numpy()[idx],1.5,.75))]:
                        r = returns(prices,spread,idx,side[idx],risk[idx],target)
                        if exit_name=="fixed" and len(idx):
                            i = idx[0]
                            assert np.isclose(r[0,1],bracket(side[i],risk[i],*[p[i:i+HOLD+1] for p in prices],spread[i:i+HOLD+1]))
                        row = [meta["symbol"],name,width,cap,session,exit_name]
                        for f in range(3):
                            x = r[fold[idx]==f]
                            row.extend([len(x),*x.sum(axis=0)])
                        yield row


columns = "symbol method stop_atr spread_cap session target".split()
columns += [f"{part}_{stat}" for part in ("train","check","final") for stat in ("n","gross","net","stress")]
paths = sorted(root.glob(f"*/*_M{MINUTES}_365d.parquet"))
if CRYPTO:
    paths = [p for p in paths if p.parent.name in {"BTCUSD","SOLUSD","ETHUSD","ETHBTC"}]
grid = pd.DataFrame((r for p in paths for r in screen(p)),columns=columns)
assert grid.symbol.nunique()==(4 if CRYPTO else 24)
grid.to_csv(OUT/"grid.csv",index=False)
eligible = grid[grid.train_n>=100].copy()
eligible["score"] = eligible.train_stress / eligible.train_n
selected = eligible.loc[eligible.groupby("symbol").score.idxmax()].copy()
selected["qualified"] = (selected.score>0)&(selected.check_n>=25)&(selected.check_stress>0)
summary = grid[["symbol"]].drop_duplicates().merge(selected,how="left")
summary.to_csv(OUT/"selection.csv",index=False)
print(len(grid),len(selected),sum(selected.score>0),sum(selected.qualified))
print(summary[["symbol","method","train_n","train_stress","check_stress","final_n","final_net","final_stress"]].round(2).to_string(index=False))
