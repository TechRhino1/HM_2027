"""Offline H1 momentum study using M5 executable prices and calendar splits."""
from pathlib import Path
import json

import pandas as pd
import numpy as np

from jarvis.forward_tests.gold_momentum import BitcoinMomentum, GoldMomentum

ROOT = Path(__file__).resolve().parents[2]
FOLDS = ("Jan-Apr", "May-Aug", "Sep-Dec")
MODES = ("reference", "volume", "extension", "both", "confirm6")
LOCKS = ("original", "half", "one")


def candidates(cls):
    sym = cls.SYMBOLS[0]
    folder = ROOT / "data/market/real" / sym
    def read(tf):
        path = folder / f"{sym}_{tf}_365d.parquet"
        meta = json.loads(path.with_suffix(".manifest.json").read_text())
        assert meta["synthetic"] is False and meta["symbol"] == sym
        df = pd.read_parquet(path).set_index("time").sort_index()
        assert df.index.is_unique
        df.spread = df.spread * meta["meta"]["point"]
        return df

    h, m = read("H1"), read("M5")
    c = h.close
    tr = np.maximum(h.high, c.shift()) - np.minimum(h.low, c.shift())
    risk = 1.5 * tr.rolling(20).mean()
    volume = h.tick_volume / h.tick_volume.shift().rolling(20).median()
    move = c.diff(cls.LENGTH)
    ticks = m[["open","high","low","close","spread"]].to_numpy()
    horizon = cls.HOLD * 12
    times = m.index.to_numpy(dtype="datetime64[s]").astype("int64")
    for i in np.flatnonzero((move.abs() > risk).to_numpy()):
        start = h.index[i]+pd.Timedelta(hours=1)
        if start.year != 2026 or not cls.entry_hour(start):
            continue
        j = m.index.get_indexer([start])[0]
        if j<0 or j+horizon>=len(m) or times[j+horizon]-times[j] != horizon*300:
            continue
        rows = ticks[j:j+horizon+1]
        dist = risk.iloc[i]
        if (not np.isfinite(rows).all() or not (rows[:,4]>0).all() or
                not 0<h.spread.iloc[i]<=cls.CAP*dist or rows[0,4]>cls.CAP*dist):
            continue
        side = int(np.sign(move.iloc[i]))
        entry = rows[0,0]+(rows[0,4] if side>0 else 0.)
        path = side*(rows[:,:4]+(rows[:,4:5] if side<0 else 0.)-entry)/dist
        quality = volume.iloc[i]>=.8
        normal = side*(c.iloc[i]-c.iloc[i-1])/dist < 1
        modes = dict(reference=True, volume=quality, extension=normal, both=quality and normal,
                     confirm6=side*(c.iloc[i]-c.iloc[i-6])>0)
        yield start, side, path, modes, rows[0,4]/dist


def outcome(path, lock):
    stop = -1.
    for j,(op,hi,lo,close) in enumerate(path[:-1]):
        hi,lo = max(hi,lo), min(hi,lo)
        if op >= 2:
            return 2., j+1
        if lo <= stop:
            return min(op,stop),j+1
        if hi >= 2:
            return 2.,j+1
        # Only arm on completed bars, no backdated intrabar fills.
        if lock!="original" and hi >= (.5 if lock=="half" else 1):
            stop = .2 if lock=="half" else .5
            if close<=stop:
                return path[j+1,0],j+1
    return path[-1,0],len(path)-1


def study(cls):
    available = {}
    rows = []
    for start, side, path, modes, spread in candidates(cls):
        for mode in MODES:
            for lock in LOCKS:
                key = mode,lock
                if not modes[mode] or available.get(key,start)>start:
                    continue
                result, bars = outcome(path,lock)
                available[key] = start+pd.Timedelta(minutes=bars*5)
                rows.append(dict(symbol=cls.SYMBOLS[0],entry=start,fold=FOLDS[(start.month-1)//4],
                                 side=side,filter=mode,lock=lock,net=result-.02,stress=result-.02-spread))
    return pd.DataFrame(rows)


if __name__ == "__main__":
    data = pd.concat([study(GoldMomentum),study(BitcoinMomentum)])
    summary = data.groupby(["symbol","filter","lock","fold"],sort=False).agg(
        n=("net","size"),net=("net","sum"),stress=("stress","sum"),
        drawdown=("stress",lambda x: (x.cumsum().cummax().clip(lower=0)-x.cumsum()).max()))
    summary.round(3).to_csv(ROOT/"reports/gold_btc_momentum_dec26.csv")
    print(summary.stress.unstack().round(2).to_string())
    print(summary.loc[(slice(None),"reference","original",slice(None)),:].round(2))
