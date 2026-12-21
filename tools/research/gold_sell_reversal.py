"""Read-only GOLD.i# short study. Broker clock. No order API or engine integration."""
import datetime as dt
import numpy as np
import pandas as pd
import MetaTrader5 as mt

EVENT = dt.date(2026, 12, 21)
RULES = ("flat", "failed_high", "break_low", "below_mean")


def session(frame, tf, fine=None):
    # Enter long on first full bar after 01:00, approximate incident risk width.
    # Use existing stop before bar high. Earliest short is next bar after confirmation.
    o, h, l, c, s = frame.to_numpy().T
    entry = o[0] + s[0]
    stop = entry * (1 - 32.02 / 3661.20)
    d = entry * .0042
    k = 60 // tf
    ratio = tf if fine is not None else 1
    opening, high, low, _, spread = (fine if fine is not None else frame).to_numpy().T
    for z in range(min(len(opening), (9*k-1)*ratio)):
        if low[z] <= stop:
            if min(stop, opening[z]) <= entry:
                return
            i = z // ratio
            break
        if high[z] >= entry + d:
            stop = max(stop, high[z] - .7*d)
    else:
        return
    pending = set(RULES)
    for j in range(max(i, k), min(len(o)-1, 9*k-1)):
        ref = slice(j-k, j)
        top = max(h[ref])
        flags = (True, h[j] > top and c[j] < top and c[j] < o[j],
                 c[j] < min(l[ref]), c[j] < np.mean(c[ref]) and c[j] < o[j])
        for name, trigger in zip(RULES, flags):
            if not trigger or name not in pending:
                continue
            pending.remove(name)
            t = j + 1
            risk = 2 * np.mean(np.maximum(h[t-k:t], c[j-k:j]) - np.minimum(l[t-k:t], c[j-k:j]))
            if risk <= 0 or s[t] > risk * .2:
                continue
            for hours in (1, 3):
                for stress in (1, 2):
                    # Sell at bid, cover at approximate ask. Stop first for ambiguous bars.
                    bid = o[t]
                    sl, tp = bid + risk, bid - 2*risk
                    end = (t + hours*k)*ratio
                    for x in range(t*ratio, min(end, len(opening))):
                        cost = spread[x]*stress
                        if high[x]+cost >= sl:
                            cover = max(sl, opening[x]+cost)
                            break
                        if low[x]+cost <= tp:
                            cover = tp
                            break
                    else:
                        if end >= len(opening):
                            continue
                        cover = opening[end]+spread[end]*stress
                    yield name, hours, stress, frame.index[t], bid, cover, (bid-cover-.10*stress)/risk


def study(tf, minute=False):
    rates = mt.copy_rates_from_pos("GOLD.i#", 1 if minute else tf, 1, 99999)
    b = pd.DataFrame(rates)
    b.index = pd.to_datetime(b.time, unit="s")
    b = b[["open","high","low","close","spread"]]
    b["spread"] = b.spread * mt.symbol_info("GOLD.i#").point
    if minute:
        raw = b
        b = raw.resample("5min").agg(dict(open="first", high="max", low="min", close="last", spread="first")).dropna()
        b = b[b.index + pd.Timedelta(minutes=tf-1) <= raw.index[-1]]
    rows, days = [], []
    for day, f in b.between_time("01:00","13:00",inclusive="right").groupby(lambda x:x.date()):
        if day > EVENT or f.index[0].minute != tf or f.index[0].hour != 1:
            continue
        if (f.spread <= 0).any() or not (f.index.diff()[1:] == pd.Timedelta(minutes=tf)).all():
            continue
        fine = None
        if minute:
            fine = raw.loc[f.index[0]:f.index[-1]+pd.Timedelta(minutes=tf-1)]
            if len(fine) != len(f)*tf or (fine.spread<=0).any():
                continue
        if day < EVENT:
            if len(f) != 720//tf:
                continue
            days.append(day)
        rows.extend(session(f, tf, fine))
    trades = pd.DataFrame(rows,columns=["rule","hours","cost","time","bid","cover","R"])
    cut = days[int(len(days)*.7)]
    print(tf, "minute fills" if minute else "native fills", len(days), days[0], cut, days[-1])
    for key, group in trades[trades.time.dt.date < EVENT].groupby(["rule","hours"]):
        base = group[group.cost==1]
        train = base[base.time.dt.date < cut].R
        test = base[base.time.dt.date >= cut].R
        double = group[(group.cost==2)&(group.time.dt.date >= cut)].R
        print(*key, len(train), round(train.sum(),2), len(test), round(test.sum(),2),
              round(double.sum(),2), "wins", int((test>0).sum()), "total", round(base.R.sum(),2),
              "DD", round((test.cumsum().cummax().clip(lower=0)-test.cumsum()).max(),2))
    print(trades[(trades.time.dt.date==EVENT)&(trades.cost==1)].to_string(index=False, float_format="%.3f"))


if __name__ == "__main__":
    try:
        if not mt.initialize() or mt.account_info().trade_mode != mt.ACCOUNT_TRADE_MODE_DEMO:
            raise RuntimeError("Requires a connected demo terminal")
        for interval in (15, 5):
            study(interval)
        study(5, minute=True)
    finally:
        mt.shutdown()
