"""Offline comparison of momentum sizing and filters. No terminal access."""
import json
import numpy as np
import pandas as pd
from tools.research.metal_btc_check import ROOT, GoldMomentum, BitcoinMomentum
from jarvis.forward_tests.momentum_trials import tighten

RULES = ("reference", "paper", "cooler", "skip_shock", "active", "paper_cooler")


def read(symbol, tf):
    f = ROOT / "data/market/real" / symbol / f"{symbol}_{tf}_365d.parquet"
    meta = json.loads(f.with_suffix(".manifest.json").read_text())
    if meta["synthetic"] is not False or meta["symbol"] != symbol:
        raise ValueError(f)
    x = pd.read_parquet(f).set_index("time").sort_index()
    if not x.index.is_unique or x.index.tz is None:
        raise ValueError(f)
    x.spread *= meta["meta"]["point"]
    return x


def settle(path, minutes, lock):
    """Signed executable OHLC in R. Raise protection only after a completed M5."""
    stop, peak = -1., -np.inf
    for i, (op, hi, lo, close) in enumerate(path[:-1]):
        if op >= 2:
            return 2., i + 1
        if min(hi, lo) <= stop:
            return min(op, stop), i + 1
        if max(hi, lo) >= 2:
            return 2., i + 1
        peak = max(peak, hi, lo)
        if lock and (i + 1) * minutes % 5 == 0:
            stop = tighten(peak, path[i + 1, 0], stop)
    return min(2., path[-1, 0]), len(path) - 1


def simulate(cls, minutes):
    symbol = cls.SYMBOLS[0]
    h, m = read(symbol, "H1"), read(symbol, f"M{minutes}")
    c = h.close
    tr = np.maximum(h.high, c.shift()) - np.minimum(h.low, c.shift())
    risk = 1.5 * tr.rolling(20).mean()
    shock = risk / risk.shift().rolling(120).median()
    move = c.diff(cls.LENGTH)
    vol = h.tick_volume / h.tick_volume.shift().rolling(20).median()
    values = m[["open", "high", "low", "close", "spread"]].to_numpy()
    length = cls.HOLD * 60 // minutes
    valid = (m.index.to_series().diff() == pd.Timedelta(minutes=minutes)).astype(int).cumsum().to_numpy()
    busy, rows = {}, []
    for i in np.flatnonzero((move.abs() > risk).to_numpy()):
        start = h.index[i] + pd.Timedelta(hours=1)
        if start < pd.Timestamp("2026-01-10", tz="UTC") or not cls.entry_hour(start):
            continue
        j = m.index.get_indexer([start])[0]
        if j < 0 or j + length >= len(m) or valid[j + length] - valid[j] != length:
            continue
        a, r = values[j:j + length + 1], risk.iloc[i]
        if (not np.isfinite(a).all() or not np.isfinite(shock.iloc[i]) or
                not 0 < h.spread.iloc[i] <= cls.CAP * r or
                a[:, 4].min() <= 0 or a[0, 4] > cls.CAP * r):
            continue
        side = int(np.sign(move.iloc[i]))
        entry = a[0, 0] + (a[0, 4] if side > 0 else 0)
        path = side * (a[:, :4] + (a[:, 4:5] if side < 0 else 0) - entry) / r
        paper = (side * (c.iloc[i] - c.iloc[i-6]) > 0 if cls is GoldMomentum else
                 vol.iloc[i] >= .8 and side * (c.iloc[i] - c.iloc[i-1]) < r)
        size = min(1., 1 / shock.iloc[i])
        weights = (1., float(paper), size, float(shock.iloc[i] <= 1.5),
                   float(vol.iloc[i] >= 1), size * paper)
        exits = [settle(path, minutes, lock) for lock in (False, True)]
        for rule, weight in zip(RULES, weights):
            if not weight or busy.get(rule, start) > start:
                continue
            ret, bars = exits[int(rule.startswith("paper"))]
            busy[rule] = start + pd.Timedelta(minutes=bars * minutes)
            rows.append(dict(rule=rule, time=start, net=(ret-.02)*weight,
                             stress=(ret-.02-a[0, 4]/r)*weight, weight=weight))
    return pd.DataFrame(rows)


def summary(frame, symbol, sample):
    daily = frame.groupby([frame.time.dt.normalize(), "rule"]).stress.sum().unstack(fill_value=0)
    daily = daily.reindex(pd.date_range(daily.index.min(), daily.index.max()), fill_value=0)
    weeks = daily.resample("W").sum()
    draws = np.random.default_rng(27).integers(len(weeks), size=(5000, len(weeks)))
    for name, group in frame.groupby("rule"):
        curve = group.stress.cumsum()
        delta = (weeks[name] - weeks.reference).to_numpy()[draws].sum(axis=1)
        yield dict(symbol=symbol, sample=sample, rule=name, n=len(group),
                   net=group.net.sum(), stress=group.stress.sum(),
                   drawdown=(curve.cummax().clip(lower=0)-curve).max(),
                   mean_size=group.weight.mean(), delta_low=np.quantile(delta, .025),
                   delta_high=np.quantile(delta, .975))


def main():
    rows = []
    for cls in (GoldMomentum, BitcoinMomentum):
        one, five = simulate(cls, 1), simulate(cls, 5)
        symbol = cls.SYMBOLS[0]
        split = pd.Timestamp("2026-10-13", tz="UTC")
        for start, end, label in [("2026-01-10","2026-05-01","early"),
                                  ("2026-05-01","2026-10-13","middle"),
                                  ("2026-10-13","2026-12-21","late")]:
            a, b = pd.Timestamp(start, tz="UTC"), pd.Timestamp(end, tz="UTC")
            rows.extend(summary(five[(five.time >= a) & (five.time < b)], symbol, label))
        rows.extend(summary(five, symbol, "full_M5"))
        rows.extend(summary(one[one.time >= split], symbol, "late_M1"))
    out = pd.DataFrame(rows).round(3)
    out.to_csv(ROOT/"reports/risk_review_dec27.csv", index=False)
    print(out[out["sample"].isin(["full_M5", "late_M1"])].to_string(index=False))
    print(out.pivot(index=["symbol","rule"], columns="sample", values="stress"))


if __name__ == "__main__":
    main()
