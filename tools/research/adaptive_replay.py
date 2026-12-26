"""Paired paper overlays on archived HM scanner entries. No terminal calls."""
from collections import Counter
import json
from pathlib import Path

import pandas as pd
import numpy as np

from jarvis.execution.adaptive import Frame, MODES, advance, eligible

ROOT = Path(__file__).resolve().parents[2]
CELLS = ROOT / "reports/staging/cells/83ad02283d4b"
DATA = ROOT / "data/market/real"
OUT = ROOT / "reports/adaptive"
STYLES = {"SCALP": 12, "DAY_TRADING": 72, "SWING": 288, "H4_SWING": 576}


def stats(group):
    group = group.sort_values("time")
    def draw(x):
        line = np.r_[0., np.cumsum(x)]
        return float(max(np.maximum.accumulate(line) - line))
    paired = (group.stress - group.base_stress).groupby(group.time.str[:10]).sum()
    # Conservative screening only. Dependence across days still possible.
    lower = paired.mean() - 3.5 * paired.std() / np.sqrt(len(paired)) if len(paired) > 1 else 0
    return dict(n=len(group), days=len(paired), net=round(group.net.sum(), 3),
                base=round(group.base.sum(), 3), stress=round(group.stress.sum(), 3),
                lower=round(float(lower), 4), dd=round(draw(group.stress), 3),
                base_dd=round(draw(group.base_stress), 3),
                wins=int((group.net > 0).sum()))


def replay(t, style, bars, point):
    sign = 1 if t["type"] == "BUY" else -1
    entry = t["entry"]
    risk = sign * (entry - t["initial_sl"])
    target = sign * (t["tp"] - entry)
    if risk <= 0 or target <= 0 or not np.isfinite([risk, target, t["pnl_r"]]).all():
        return "geometry"
    start, end = [pd.Timestamp(t[k], tz="UTC").timestamp() for k in ("open_time", "exit_time")]
    i, j = bars[0].searchsorted([start, end])
    if i < 15 or j >= len(bars[0]) or bars[0][i] != start or bars[0][j] != end or j <= i:
        return "coverage"
    if (np.diff(bars[0][i:j+1]) != 300).any():
        return "gap"
    _, o, h, l, c, sp, atr = bars
    spread = sp[i:j] * point
    if min(spread) <= 0 or not np.isfinite(spread).all():
        return "spread"
    cost = max(.01, float(np.median(spread)) / risk)
    base = float(t["pnl_r"])
    book, peak, prices, states = {}, 0., [], {}
    # Exclude actual exit bar: its intrabar ordering is unknown.
    for n, k in enumerate(range(i, j)):
        shift = spread[n] if sign < 0 else 0
        op, hi, lo, close = [sign * (x[k] + shift - entry) / risk for x in (o, h, l, c)]
        if sign < 0:
            hi, lo = lo, hi
        if not np.isfinite([op, hi, lo, close, atr[k]]).all():
            return "bad_bar"
        peak = max(peak, hi)
        f = Frame(close, peak, atr[k] / risk, min(prices[-3:]) if len(prices)>=3 else -1.,
                  close-prices[-3] if len(prices)>=3 else 0., (n+1)/STYLES[style])
        advance(book, op, lo, hi, f, target/risk)
        prices.append(close)
        if "exit" in book["baseline"]:
            break
        bucket = ("red" if close < 0 else "green", "strong" if f.strong else "failed" if f.failed else "normal")
        states.setdefault(bucket, (close, (j-k-1)*5))
    rows = []
    for mode, v in book.items():
        hit = "exit" in v and v["exit"] != book["baseline"].get("exit")
        # One spread-equivalent reserve for early fills, then another under stress.
        net = v["exit"] - cost if hit else base
        rows.append(dict(mode=mode, base=base, net=net, stress=net-cost, base_stress=base-cost))
    return rows, states


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    records, samples, skips = [], [], Counter()
    symbols = sorted(p.name for p in DATA.iterdir() if p.is_dir())
    assert len(symbols) == 24
    for symbol in symbols:
        p = DATA/symbol/f"{symbol}_M5_365d.parquet"
        meta = json.loads(p.with_suffix(".manifest.json").read_text())
        assert meta["synthetic"] is False and meta["symbol"] == symbol
        df = pd.read_parquet(p).sort_values("time")
        assert not df.time.duplicated().any()
        prev = df.close.shift()
        atr = (np.maximum(df.high, prev)-np.minimum(df.low, prev)).rolling(14).mean()
        bars = [df.time.to_numpy(dtype="datetime64[s]").astype("int64"),
                *(df[k].to_numpy() for k in ("open","high","low","close","spread")), atr.to_numpy()]
        for split in ("train","holdout"):
            for path in sorted((CELLS/split).glob(symbol+"__*.json")):
                cell = json.loads(path.read_text())
                for t in cell["trades"]:
                    result = replay(t, cell["style"], bars, meta["meta"]["point"])
                    if isinstance(result,str):
                        skips[symbol, result] += 1
                        continue
                    common = dict(symbol=symbol, style=cell["style"], strategy=t["strategy"],
                                  side=t["type"], split=split, time=t["open_time"])
                    rows, states = result
                    records.extend({**common, **r} for r in rows)
                    for (zone, trend), (current, minutes) in states.items():
                        samples.append(dict(**common, zone=zone, trend=trend, minutes=minutes,
                                            win=int(t["pnl_r"]>0), target=int(t["result"] in ("TP","TAKE_PROFIT")),
                                            reversal=int(t["pnl_r"] < current), remaining=t["pnl_r"]-current))
    data = pd.DataFrame(records)
    data.to_csv(OUT/"pairs.csv.gz",index=False)
    summary = []
    for (symbol, split, mode), group in data.groupby(["symbol","split","mode"]):
        summary.append(dict(symbol=symbol, split=split, mode=mode, **stats(group)))
    pd.DataFrame(summary).to_csv(OUT/"summary.csv",index=False)
    models = {}
    for keys, group in data.groupby(["symbol","style","strategy","side","mode"]):
        if keys[-1]=="baseline" or len(group)<100:
            continue
        train = stats(group[group.split=="train"]) if (group.split=="train").any() else {}
        test = stats(group[group.split=="holdout"]) if (group.split=="holdout").any() else {}
        models["|".join(keys)] = dict(train=train, test=test, enabled=eligible(train,test,None))
    (OUT/"screens.json").write_text(json.dumps(models,indent=1))
    pd.DataFrame(samples).to_csv(OUT/"states.csv.gz",index=False)
    (OUT/"excluded.json").write_text(json.dumps({"|".join(k):v for k,v in skips.items()},indent=1))
    print("Replayed",len(data)//len(MODES),"excluded",sum(skips.values()),"symbols",data.symbol.nunique())
    print(data[data.split=="holdout"].groupby("mode").net.agg(["count","sum"]))
    print(data[data["mode"]=="baseline"].groupby(["symbol","split"]).size().unstack(fill_value=0))


if __name__ == "__main__":
    main()
