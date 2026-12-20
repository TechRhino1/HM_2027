"""Qualification is per frozen rule, horizon, segment and liquidity class. No order interfaces."""
from collections import defaultdict
from statistics import mean
import math
import numpy as np

VERSION = "in-1"
# Family bound includes both stock horizons and all structures plus challenger models.
FAMILY = 64


def charges(amount, buy, option, bse=False):
    """Estimated per executed order, INR, Dec 2026 Zerodha intraday schedule. No exercise."""
    brokerage = 20 if option else min(20, amount * .0003)
    exchange = (.000325 if bse else .0003553) if option else (.0000375 if bse else .0000307)
    tax = (.00003 if buy else (.0015 if option else .00025))
    return (brokerage + amount * (exchange + .000001)) * 1.18 + tax * amount


def execution(legs, books, now, opening, option, bse=False):
    """All legs must be simultaneously executable. Return cash after friction and stress penalty."""
    cash = stress = fees = 0.
    stamps = []
    for leg in legs:
        q = books.get(leg["key"]) or {}
        buy = (leg["side"] == "BUY") == opening
        size = leg["qty"]
        try:
            bid, ask, ts, depth = (float(q[k]) for k in
                                    ("bid", "ask", "ts", "ask_qty" if buy else "bid_qty"))
        except (KeyError, ValueError, TypeError):
            return None
        if not all(map(math.isfinite, (bid, ask, ts, depth, size))) or not (0 < size <= depth and 0 < bid < ask):
            return None
        if q.get("kind") != "live" or q.get("delay_sec") or not 0 <= now - ts <= (10 if option else 30):
            return None
        if opening and (ask-bid)/bid > leg.get("spread_limit", .002):
            return None
        stamps.append(ts)
        slip = (ask if buy else bid) * .0005
        amount = ((ask + slip) if buy else (bid - slip)) * size
        fee = charges(amount, buy, option, bse)
        fees += fee
        cash += (-amount if buy else amount) - fee
        stress += ((ask-bid)/2 + slip) * size * .5
    if not stamps or max(stamps) - min(stamps) > 5:
        return None
    return dict(cash=cash, penalty=stress, fees=fees, ts=min(stamps))


def lower_bound(rows, variants=FAMILY):
    # Cluster correlated symbol returns by session. Apply a simultaneous one-sided bound.
    days = defaultdict(list)
    for r in rows:
        days[r["day"]].append(r["r"])
    totals = np.array([(sum(x), len(x)) for x in days.values()])
    from scipy.stats import bootstrap
    def per_idea(pnl, counts, axis):
        return np.sum(pnl,axis=axis)/np.sum(counts,axis=axis)
    result = bootstrap((totals[:,0], totals[:,1]), per_idea, paired=True, batch=128,
                       n_resamples=32768, method="percentile", random_state=729,
                       confidence_level=1-.05/max(FAMILY, variants), alternative="greater")
    return float(result.confidence_interval.low)


def metrics(rows):
    if not rows:
        return {"n": 0, "days": 0}
    curve = peak = dd = 0.
    errors, base = [], []
    for r in rows:
        curve += r["r"]
        peak = max(peak, curve)
        dd = max(dd, peak - curve)
        errors.append((r["prob"] - int(r["r"] > 0)) ** 2)
        base.append((r["base"] - int(r["r"] > 0)) ** 2)
    return dict(n=len(rows), days=len({r["day"] for r in rows}), net_r=curve,
                stress_r=sum(r["stress"] for r in rows), drawdown=dd,
                brier=mean(errors), gain=mean(base)-mean(errors),
                hit=sum(r["r"] > 0 for r in rows)/len(rows))


def qualify(rows, suspended_at=0, variants=FAMILY):
    """Historical evidence must predate forward decisions. Unresolved gaps fail closed."""
    seen, history, forward = set(), [], []
    for r in sorted(rows, key=lambda x: x["end"]):
        if r["mode"] not in ("history", "forward") or not r.get("eligible"):
            continue
        if r["id"] in seen or r["end"] <= r["start"]:
            continue
        if not all(math.isfinite(r[k]) for k in ("r", "stress", "prob", "base")):
            continue
        if not (0 <= r["prob"] <= 1 and 0 <= r["base"] <= 1):
            continue
        seen.add(r["id"])
        if r["mode"] == "history":
            history.append(r)
        elif r["start"] > suspended_at:
            forward.append(r)
    cutoff = max((r["end"] for r in history), default=0)
    forward = [r for r in forward if r["start"] > cutoff]
    h, f = metrics(history), metrics(forward)
    reasons = []
    for stage, sample, scores, minimum in (("history", history, h, 150), ("forward", forward, f, 50)):
        if scores["n"] < minimum or scores["days"] < 20:
            reasons.append(f"{stage} {scores['n']}/{minimum} ideas · {scores['days']}/20 sessions")
            continue
        if scores["net_r"] <= 0 or scores["stress_r"] <= 0:
            reasons.append(stage + " net or stressed return ≤ 0")
        if scores["drawdown"] >= 8:
            reasons.append(stage + " drawdown ≥ 8R")
        if scores["gain"] < .002:
            reasons.append(stage + " probability improvement below 0.002")
        if not reasons:
            scores["lower"] = lower_bound(sample, variants)
            if scores["lower"] <= 0:
                reasons.append(stage + " lower confidence bound ≤ 0")
    if h["n"] >= 150:
        sessions = sorted({r["day"] for r in history})
        for window in np.array_split(sessions, 3):
            if sum(r["r"] for r in history if r["day"] in set(window)) <= 0:
                reasons.append("unprofitable historical window")
                break
    if len(forward) >= 30 and sum(r["r"] for r in forward[-30:]) <= 0:
        reasons.append("last 30 forward ideas nonpositive")
    return dict(qualified=not reasons, reasons=reasons, history=h, forward=f)
