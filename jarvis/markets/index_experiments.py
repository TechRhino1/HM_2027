"""Frozen, paper-only comparisons. No broker, alert or recommendation interface."""
from itertools import product

from .index_decision import INDEX, PAPER, confirmed
from .option_lab import clock, cost, get, put, size

KEY = "index_experiments_v1"
RULES = ("trend", "reclaim", "regime")
HORIZONS = (5, 15, 30)
EXITS = ("book", "trail", "adaptive")
SOURCE = "Upstox/indices"


def initial():
    return dict(version=1, at=None, runs=[
        dict(rule=rule, minutes=h, exit=policy, days=[], sides={}, busy=0, loss=0,
             pending=None, closed=0, wins=0, misses=0, gaps=0, conflicts=0,
             net=0, stress=0, peak=0, drawdown=0, correct=0, fees=0)
        for rule, h, policy in product(RULES, HORIZONS, EXITS)
    ])


def accepts(row, rule):
    """Use only information in the signal snapshot. The range estimate is not profit."""
    x = row["x"]
    if (row["regime"] in ("volatile", "uncertain") or x["volume"] <= 0
            or x["spread"] > .008 or not .3 <= x["delta"] <= .7):
        return False
    # Delta-scaled forecast range must cover estimated round-trip friction twice.
    move = row["spot"] * x["volatility"] * x["delta"]
    friction = (row["ask"]-row["bid"] + .001*row["ask"]
                + cost(row, row["ask"], row["bid"])/row["lot"])
    if move < 2*friction:
        return False
    trend = confirmed(row) and x["impulse"] > 0
    reclaim = (row["style"] == "aggressive" and x["pressure"] > 0
               and x["impulse"] > 0 and x["trend"] >= .2
               and -.25*x["volatility"] <= x["breakout"] <= 0)
    if rule == "regime":
        if x["high_vol"] >= .75:
            return False
        return reclaim if row["regime"] == "range" else trend
    return trend if rule == "trend" else reclaim


def eligible(r):
    return (r.get("source") == SOURCE and r.get("symbol") in INDEX
            and r.get("stream") == "live" and r.get("mode") == "forward"
            and r.get("role") == "original" and r["horizon"] in HORIZONS
            and r["policy"] in EXITS and not r.get("blocked"))


def select(state, rows, now):
    """One simultaneous batch, one lot per independent simulation."""
    day = clock(now).date().isoformat()
    state["at"] = now
    pools = {}
    for r in rows:
        if eligible(r) and r["start"] == now:
            pools.setdefault((r["horizon"], r["policy"]), []).append(r)
    for run in state["runs"]:
        if run["pending"] or now < run["busy"]:
            continue
        if run.get("day") != day:
            run.update(day=day, loss=0)
        pool = pools.get((run["minutes"], run["exit"]), [])
        if len({r["side"] for r in pool}) > 1:
            run["conflicts"] += 1
            continue
        budget = dict(PAPER, capital=PAPER["capital"] + run["net"])
        choices = [r for r in pool if accepts(r, run["rule"])
                   and size(r, budget, loss=run["loss"]) >= 1]
        if choices:
            r = min(choices, key=lambda r: (r["x"]["spread"], r["risk"], r["id"]))
            run.update(pending=r["id"], contract=r["k"], busy=r["deadline"]+10)


def settle(state, outcomes, now):
    """A gap consumes the day's remaining risk. Never manufacture a return."""
    changed = False
    for run in state["runs"]:
        r = outcomes.get(run["pending"])
        if not r or r["state"] not in ("missed", "gap", "closed"):
            continue
        changed = True
        state["at"] = now
        run.update(pending=None, contract=None)
        if r["state"] == "missed":
            run["misses"] += 1
            run["busy"] = r["expires"]
            continue
        days = run["days"]
        if not days or days[-1]["day"] != run["day"]:
            days.append(dict(day=run["day"], net=0, stress=0, n=0, gaps=0))
            del days[:-30]
        session = days[-1]
        if r["state"] == "gap" or not r.get("execution_verified", False):
            run["gaps"] += 1
            session["gaps"] += 1
            run["loss"] = PAPER["daily"]
            continue
        pnl = r["net"]
        stressed = round(r["stress"]*r["risk"], 2)
        run["closed"] += 1
        run["wins"] += int(pnl > 0)
        run["correct"] += r["labels"]["direction"]
        run["loss"] += max(0, -pnl)
        run["fees"] = round(run["fees"] + cost(r, r["fill"], r["exit"]), 2)
        session["n"] += 1
        for ledger in (run, session):
            ledger["net"] = round(ledger["net"]+pnl, 2)
            ledger["stress"] = round(ledger["stress"]+stressed, 2)
        run["peak"] = max(run["peak"], run["net"])
        run["drawdown"] = round(max(run["drawdown"], run["peak"]-run["net"]), 2)
        side = run["sides"].setdefault(r["symbol"]+" "+r["side"], dict(n=0, wins=0, net=0))
        side["n"] += 1
        side["wins"] += int(pnl > 0)
        side["net"] = round(side["net"]+pnl, 2)
    return changed


def review(run):
    """Exploratory screen only. Never trigger a BUY or promote a model."""
    days = run["days"]
    if any(d["gaps"] for d in days):
        return "Incomplete quotes"
    if len(days) < 30 or sum(d["n"] for d in days) < 60:
        return "Collecting evidence"
    if run["net"] <= 0 or run["stress"] <= 0 or any(
        sum(d["stress"] for d in days[i:i+10]) <= 0 for i in (0, 10, 20)
    ):
        return "Inconsistent after costs"
    return "Ready for independent review"


def snapshot(db):
    state = get(db, KEY, None) or initial()
    return dict(at=state["at"], runs=[
        dict({k: v for k, v in run.items() if k not in
              ("days", "day", "pending", "busy", "loss", "peak")},
             sessions=len(run["days"]), recent=sum(d["n"] for d in run["days"]),
             status=review(run)) for run in state["runs"]
    ])


def record(db, now, candidates=(), outcomes=None):
    if not candidates and not outcomes:
        return
    state = get(db, KEY, None) or initial()
    changed = settle(state, outcomes or {}, now)
    if candidates:
        select(state, candidates, now)
    if changed or candidates:
        put(db, KEY, state)
