"""Point-in-time features and exploratory chronological comparisons. Never promote bar fills."""
from collections import defaultdict
from datetime import datetime
from statistics import mean, median
import math
from .data.nse import IST
from .india_validation import charges


def setups(bars, now):
    by_day = defaultdict(list)
    slots = defaultdict(list)
    for b in sorted(bars, key=lambda a: a["time"]):
        t = datetime.fromtimestamp(b["time"], IST)
        if b["time"] + 300 <= now and 555 <= t.hour*60+t.minute < 930 and b["volume"] >= 0:
            by_day[t.date()].append(b)
    for day, group in by_day.items():
        vol = value = 0.
        ranges = []
        for i, b in enumerate(group):
            t = datetime.fromtimestamp(b["time"], IST)
            minute = t.hour * 60 + t.minute
            prev = group[i-1]["close"] if i else b["open"]
            px = b["close"]
            ranges.append(max(b["high"], prev)-min(b["low"], prev))
            vol += b["volume"]
            value += (b["high"]+b["low"]+px)/3 * b["volume"]
            if not vol or not b["volume"]:
                continue  # retain opening OHLC and slot alignment without inventing volume
            vwap = value / vol
            ref = slots[minute][-20:]
            rv = b["volume"]/median(ref) if ref else 0.
            slots[minute].append(b["volume"])
            if i < 3 or len(ref) < 3 or minute >= 885 or px <= 0:
                continue
            if group[0]["time"] != b["time"] - (minute-555)*60 or minute != 555 + 5*i:
                continue
            atr = mean(ranges[-14:])
            if atr <= 0:
                continue
            high = max(a["high"] for a in group[:3])
            change = (px - group[i-3]["close"]) / atr
            rule = ("Opening breakout" if prev <= high < px and rv >= 1.2 and px > vwap else
                    "VWAP reclaim" if b["low"] <= vwap < px and px > prev and rv >= 1 else
                    "Momentum" if change >= 1.5 and px > vwap and rv >= 1 else None)
            if rule:
                yield dict(rule=rule, time=b["time"]+300, entry=px, atr=atr, rvol=rv,
                           day=day.isoformat(), vwap=vwap, regime="trend" if change >= 1.5 else "range",
                           features=[change, rv, (px-vwap)/atr, atr/px, minute/930])


def replay(bars, now):
    index = {b["time"]: b for b in bars if b["time"]+300 <= now}
    trades, until = [], {}
    for s in setups(bars, now):
        start = s["time"]
        if start not in index:
            continue
        for horizon in ("30m", "close"):
            key = s["rule"], horizon
            if until.get(key, 0) > start:
                continue
            tm = datetime.fromtimestamp(start, IST)
            count = 6 if horizon == "30m" else (920 - tm.hour*60-tm.minute)//5
            entry = index[start]["open"]
            risk = 1.5*s["atr"]
            qty = math.floor(1000/risk)
            if not qty or count <= 0:
                continue
            for j in range(count):
                b = index.get(start+j*300)
                if not b:
                    break
                if b["low"] <= entry-risk:
                    exit_px = min(b["open"], entry-risk)
                elif b["high"] >= entry+2*risk:
                    exit_px = entry+2*risk
                elif j == count-1:
                    exit_px = b["close"]
                else:
                    continue
                fees = charges(entry*qty, True, False)+charges(exit_px*qty, False, False)
                friction = (exit_px+entry)*qty*.001
                net = (exit_px-entry)*qty-fees-friction
                until[key] = start+(j+1)*300
                trades.append(dict(**s, horizon=horizon, end=until[key], net=net, r=net/(risk*qty),
                                   stress=(net-friction*.5)/(risk*qty)))
                break
    return trades


def compare(rows):
    import numpy as np
    from sklearn.linear_model import LogisticRegression
    from sklearn.ensemble import HistGradientBoostingClassifier
    from threadpoolctl import threadpool_limits
    models = {"Logistic": LogisticRegression(max_iter=500),
              "Gradient boost": HistGradientBoostingClassifier(max_iter=35, max_leaf_nodes=5,
                                                              early_stopping=False, random_state=42)}
    try:
        from xgboost import XGBClassifier
        models["XGBoost"] = XGBClassifier(max_depth=3, n_estimators=35, n_jobs=1, random_state=42)
    except ImportError:
        pass
    try:
        from lightgbm import LGBMClassifier
        models["LightGBM"] = LGBMClassifier(n_estimators=35, max_depth=3, n_jobs=1, verbosity=-1)
    except ImportError:
        pass
    dates = sorted({r["day"] for r in rows})
    if len(dates) < 12:
        return []
    scores = defaultdict(list)
    with threadpool_limits(limits=1):
        for fold, days in enumerate(np.array_split(dates[len(dates)//2:], 4)):
            train_days = dates[:dates.index(days[0])-1]
            train = [r for r in rows if r["day"] in train_days]
            test = [r for r in rows if r["day"] in days]
            x = [r["features"] for r in train]
            y = [int(r["net"] > 0) for r in train]
            if len(set(y)) != 2 or len(y) < 30 or not test:
                continue
            for name, model in models.items():
                probs = model.fit(x,y).predict_proba([r["features"] for r in test])[:,1]
                for p,r in zip(probs,test):
                    win = int(r["net"] > 0)
                    scores[name].append((fold, (float(p)-win)**2, (mean(y)-win)**2, float(p), win))
    return [dict(name=k, n=len(v), brier=mean(x[1] for x in v), baseline=mean(x[2] for x in v),
                 final_n=sum(x[0]==3 for x in v),
                 bands=[dict(n=len(bucket), forecast=mean(x[3] for x in bucket), actual=mean(x[4] for x in bucket))
                        for i in range(5) if (bucket:=[x for x in v if min(4,int(x[3]*5))==i])])
            for k,v in scores.items()]
