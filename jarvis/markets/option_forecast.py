"""As-of features and walk-forward probability models for manual India options."""

import math
from statistics import mean
import numpy as np

EVENTS = ("direction", "premium", "tp1", "tp2", "tp3", "stop", "profit")
FEATURES = (
    "momentum",
    "trend",
    "rv",
    "volatility",
    "pressure",
    "oi",
    "volume",
    "iv",
    "skew",
    "spread",
    "institutional",
    "news",
    "breakout",
    "delta",
    "minutes",
)


def features(series, side, horizon):
    """A series contains only observations available at the decision, oldest first."""
    q = series[-1]
    sign = 1 if side == "CE" else -1
    prices = np.array([s["spot"] for s in series])
    moves = np.diff(np.log(prices))
    dt = np.maximum(1, np.diff([s["ts"] for s in series]))
    rate = moves / np.sqrt(dt)
    rv = float(np.mean(rate**2))
    # Fixed GARCH(1,1) benchmark, plus short and long realised-variance components.
    var = rv
    for value in rate:
        var = 0.02 * rv + 0.10 * value**2 + 0.88 * var
    forecast = math.sqrt((var + rv + float(np.mean(rate[-3:] ** 2))) / 3 * horizon)
    trend = float((prices[-1] - prices[0]) / max(0.01, sum(abs(np.diff(prices)))))
    direction = "up" if trend > 0.45 else "down" if trend < -0.45 else "range"
    regime = "volatile" if var > 2 * max(rv, 1e-12) else direction
    pressure = (q["bq"] - q["aq"]) / (q["bq"] + q["aq"])
    boundary = max(prices[:-1]) if sign > 0 else min(prices[:-1])
    breakout = sign * (prices[-1] - boundary)
    iv = q["iv"] / 100
    sigma = max(0.0001, iv * math.sqrt(q["remaining"] / 31536000))
    delta = 0.5 * (
        1
        + math.erf(
            sign
            * (math.log(q["spot"] / q["strike"]) / sigma + sigma / 2)
            / math.sqrt(2)
        )
    )
    x = [
        sign * sum(moves[-3:]),
        sign * trend,
        math.sqrt(rv),
        forecast,
        pressure,
        (q["oi"] - series[0]["oi"]) / max(1, series[0]["oi"]),
        (q["volume"] - series[-2]["volume"]) / max(1, q["volume"]),
        iv,
        q["skew"],
        (q["ask"] - q["bid"]) / q["bid"],
        sign * q.get("flow", 0),
        sign * q.get("news", 0),
        float(breakout / q["spot"]),
        delta,
        horizon / 60,
    ]
    # Two-state Gaussian volatility filter, no retrospective smoothing.
    belief = 0.5
    for value in rate:
        prior = 0.06 + 0.88 * belief
        z = min(8.0, abs(value) / max(1e-9, math.sqrt(rv)))
        high = prior * math.exp(-0.5 * (z / 1.65) ** 2) / 1.65
        low = (1 - prior) * math.exp(-0.5 * (z / 0.6) ** 2) / 0.6
        belief = high / (high + low)
    if belief > 0.85:
        regime = "volatile"
    elif abs(trend) < 0.15 and 0.35 < belief < 0.65:
        regime = "uncertain"
    # Causal temporal filters compare recent returns to the preceding window.
    lags = np.pad(rate[-8:], (max(0, 8 - len(rate)), 0))
    impulse = float(np.dot(lags, [-1, -1, -1, -1, 1, 1, 1, 1])) / 4
    return (
        dict(
            zip(FEATURES, map(float, x)),
            high_vol=belief,
            positioning=sign * q.get("positioning", 0),
            basis=sign * q.get("basis", 0),
            impulse=sign * impulse,
        ),
        regime,
        float(boundary),
    )


def score(rows, x):
    """Train, calibrate, then compare calibrated predictions on separate later days."""
    probs, baseline, methods, counts = {}, {}, {}, {}
    importances = {}
    for event in EVENTS:
        valid = sorted((r for r in rows if r["labels"].get(event) is not None),
                       key=lambda r: (r["day"], r.get("end", 0)))
        counts[event] = len(valid)
        if len(valid) < 30:
            continue
        labels = np.array([int(r["labels"][event]) for r in valid])
        p = (sum(labels) + 1) / (len(labels) + 2)
        baseline[event] = float(p)
        days = sorted({r["day"] for r in valid})
        method = "base rate"
        if len(valid) >= 100 and len(days) >= 8:
            from sklearn.linear_model import LogisticRegression
            from sklearn.preprocessing import StandardScaler
            from sklearn.pipeline import make_pipeline
            from sklearn.ensemble import GradientBoostingClassifier

            keys = (*FEATURES, "high_vol", "positioning", "basis", "impulse")
            matrix = np.array([[r["x"].get(k, 0) for k in keys] for r in valid])
            point = [[x.get(k, 0) for k in keys]]
            block = max(2, len(days) // 5)
            # A partial latest session can leave a two-day holdout below 20.
            # Extend backwards by whole sessions, never split one across cohorts.
            def boundary(end):
                sessions = sorted({r["day"] for r in valid[:end]})
                if len(sessions) < block or end < 20:
                    return 0
                first = min(sessions[-block], valid[end-20]["day"])
                return next(i for i, r in enumerate(valid) if r["day"] >= first)
            check = boundary(len(valid))
            split = boundary(check)
            y, cal, test = labels[:split], labels[split:check], labels[check:]
            if (min(len(set(y)), len(set(cal)), len(set(test))) == 2
                    and len(y) >= 40 and min(len(cal),len(test)) >= 20):
                candidates = [
                    (
                        "logistic",
                        make_pipeline(
                            StandardScaler(), LogisticRegression(C=0.2, max_iter=300)
                        ),
                    ),
                    (
                        "boosted",
                        GradientBoostingClassifier(
                            n_estimators=32, max_depth=2, random_state=17
                        ),
                    ),
                ]
                best = float(np.mean((labels[:check].mean() - test) ** 2))
                for name, model in candidates:
                    model.fit(matrix[:split], y)
                    calibrated = model.predict_proba(matrix[split:check])[:, 1:]
                    link = LogisticRegression(C=2).fit(calibrated, cal)
                    if link.coef_[0, 0] <= 0:
                        continue
                    pred = link.predict_proba(model.predict_proba(matrix[check:])[:, 1:])[:, 1]
                    loss = float(np.mean((pred - test) ** 2))
                    if loss >= best:
                        continue
                    best, method = loss, name
                    p = link.predict_proba(model.predict_proba(point)[:, 1:])[0, 1]
                    if event == "profit":
                        weights = (
                            model.feature_importances_
                            if name == "boosted"
                            else abs(model[-1].coef_[0])
                        )
                        importances = dict(zip(keys, map(float, weights)))
        probs[event], methods[event] = round(float(p), 5), method
    for a, b in (("tp1", "tp2"), ("tp2", "tp3")):
        if a in probs and b in probs:
            probs[b] = min(probs[a], probs[b])
    similar = sorted(
        rows,
        key=lambda r: sum(
            ((r["x"].get(k, 0) - v) / (abs(v) + 0.001)) ** 2 for k, v in x.items()
        ),
    )[:30]
    return dict(
        prob=probs,
        base=baseline,
        methods=methods,
        counts=counts,
        important=sorted(importances, key=importances.get, reverse=True)[:3],
        expected=round(mean(r["net"] for r in similar), 2)
        if len(similar) >= 20 and "net" in similar[0]
        else None,
        comparable=len(similar),
    )


def metrics(rows):
    result = {}
    for event in EVENTS:
        pairs = [
            (r["prob"][event], r["labels"][event], r["base"][event])
            for r in rows
            if event in r["prob"] and r["labels"].get(event) is not None
        ]
        if pairs:
            error = mean((p - y) ** 2 for p, y, b in pairs)
            result[event] = dict(
                n=len(pairs),
                predicted=mean(p for p, y, b in pairs),
                observed=mean(y for p, y, b in pairs),
                brier=error,
                gain=mean((b - y) ** 2 for p, y, b in pairs) - error,
                bands=[
                    dict(at=i, n=len(group), actual=mean(group))
                    for i in range(10)
                    if (group := [y for p, y, b in pairs if min(9, int(p * 10)) == i])
                ],
            )
    return result
