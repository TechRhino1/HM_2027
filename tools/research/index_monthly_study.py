"""Offline December index option study. No order or signal interface."""
from collections import Counter, defaultdict
from itertools import product
from pathlib import Path
import json
from statistics import mean

from jarvis.markets.index_decision import PAPER
from jarvis.markets.option_lab import cost

ROOT = Path("data/india_lab/dec21_research")
MARKETS = (("NIFTY", "NSE", "NSE_INDEX|Nifty 50", "29-Dec-2026", 50),
           ("SENSEX", "BSE", "BSE_INDEX|SENSEX", "31-Dec-2026", 100))
RULES = ("drift", "breakout", "sweep", "pullback", "fade")


def candles(token):
    raw = json.loads((ROOT / (token.replace("|", "_") + ".json")).read_text())
    days = defaultdict(dict)
    for stamp, *bar in raw:
        minute = int(stamp[11:13])*60 + int(stamp[14:16])
        if 555 <= minute < 930:
            days[stamp[:10]][minute] = bar
    return days


def signals(bars):
    """Thirty completed one-minute bars. A positive sign buys a call."""
    close = [b[3] for b in bars]
    p, last = close[-1], bars[-1]
    high, low = max(b[1] for b in bars[:-1]), min(b[2] for b in bars[:-1])
    avg = mean(close[:-1])
    fast = mean(close[-6:-1])
    width = mean(b[1]-b[2] for b in bars[:-1])
    out = {}
    for d in (1, -1):
        if d*(p-close[-6]) > 0:
            out["drift"] = d
        if d*(p-avg) > 0 and (p > high if d == 1 else p < low):
            out["breakout"] = d
        if d*(p-last[0]) > 0:
            if (last[2] < low < p if d == 1 else last[1] > high > p):
                out["sweep"] = d
            if d*(fast-avg) > width and d*(close[-2]-fast) <= 0 < d*(p-fast):
                out["pullback"] = d
            if d*(avg-p) > 2*width:
                out["fade"] = d
    return out


def samples(weekly=False, *, dynamic=False):
    manifest = json.loads((ROOT/"manifest.json").read_text())
    events = defaultdict(list)
    missing = Counter()
    for symbol, venue, spot, expiry, grid in MARKETS:
        if weekly:
            expiry = "22-Dec-2026" if symbol == "NIFTY" else "24-Dec-2026"
        chain = {}
        for day, index in sorted(candles(spot).items()):
            events[day]
            if 599 not in index:
                missing["no 09:59"] += 1
                continue
            strike = round(index[599][3]/grid)*grid
            for t in range(600, 911, 5):
                if not all(i in index for i in range(t-30, t)):
                    missing["index windows"] += 1
                    continue
                window = [index[i] for i in range(t-30, t)]
                rules = signals(window)
                if dynamic:
                    closes = [b[3] for b in window]
                    distance = sum(abs(a-b) for a,b in zip(closes, closes[1:]))
                    efficiency = (closes[-1]-closes[0])/max(distance, .01)
                    fast = mean(b[1]-b[2] for b in window[-5:])
                    slow = mean(b[1]-b[2] for b in window[:-5])
                    # Frozen candle-only proxies, never used as live depth.
                    if fast <= 1.5*slow and abs(efficiency) >= .25:
                        trend = 1 if efficiency > 0 else -1
                        if rules.get("drift") == trend:
                            rules["aligned"] = trend
                        if rules.get("pullback") == trend or rules.get("breakout") == trend:
                            rules["switch"] = trend
                    elif fast <= 1.5*slow and abs(efficiency) < .15 and "sweep" in rules:
                        rules["switch"] = rules["sweep"]
                    if fast <= slow and "pullback" in rules:
                        rules["quiet"] = rules["pullback"]
                for sign in set(rules.values()):
                    side = "CE" if sign == 1 else "PE"
                    k = f"{venue}:{symbol}:{expiry}:{strike}:{side}"
                    if k not in manifest:
                        missing["contract"] += 1
                        continue
                    meta = manifest[k]
                    if k not in chain:
                        chain[k] = candles(meta["option"])
                    book = chain[k].get(day, {})
                    prior = [book.get(i) for i in range(t-5, t)]
                    if not all(b and b[4] >= meta["lot"] for b in prior):
                        missing["thin option windows"] += 1
                        continue
                    confirm = (prior[-1][3] > prior[0][0] and
                               prior[-1][4] >= mean(b[4] for b in prior[:-1]))
                    direction = (sign*(index[t+14][3]-index[t-1][3]) > 0
                                 if t+14 in index else None)
                    events[day].append(dict(t=t, symbol=symbol, side=side, venue=venue,
                        lot=meta["lot"], book=book, confirm=confirm, direction=direction,
                        rules={r for r in rules if rules[r] == sign},
                        width=mean(b[1]-b[2] for b in prior), price=prior[-1][3]))
    print("Coverage exclusions", missing)
    return events


def simulate(events, spec, slip=.0025):
    rule, confirm, exit_type = spec
    results = []
    equity = peak = PAPER["capital"]
    loss = dd = unknown = 0
    for day, entries in sorted(events.items()):
        busy = loss = 0
        for q in sorted(entries, key=lambda q: (q["t"], q["symbol"])):
            t, lot, book = q["t"], q["lot"], q["book"]
            if t < busy or rule not in q["rules"] or (confirm and not q["confirm"]):
                continue
            width = max(2*q["width"], q["price"]*.035)
            if exit_type == "fixed":
                width = q["price"]*.12
            if t not in book or book[t][0] <= 0:
                unknown += 1
                break
            entry = book[t][0]*(1+slip)
            stop = entry-width
            risk = (entry-stop*(1-slip))*lot + cost(q, entry, stop*(1-slip))
            if (stop <= 0 or entry*lot+risk > equity or
                    risk > min(PAPER["risk"], PAPER["daily"]-loss)):
                continue
            target = entry+width*1.5
            px = None
            for i in range(t, t+15):
                if i not in book or book[i][4] < lot:
                    break
                o, h, l, c = book[i][:4]
                if l <= stop:
                    px = min(stop, o)
                    break
                if h >= target:
                    px = target
                    break
                if exit_type == "trail" and h >= entry+width:
                    stop = max(stop, h-width)
                if i == t+14:
                    px = c
            if px is None:
                unknown += 1
                break
            px *= 1-slip
            net = (px-entry)*lot-cost(q, entry, px)
            equity += net
            peak = max(peak, equity)
            dd = max(dd, peak-equity)
            loss += max(0, -net)
            busy = t+15
            results.append((day, q["symbol"], q["side"], net, q["direction"]))
    return results, unknown, round(dd)


def metrics(run):
    trades, unknown, dd = run
    return (len(trades), sum(x[3]>0 for x in trades), round(sum(x[3] for x in trades)),
            unknown, dd, sum(bool(x[4]) for x in trades), sum(x[4] is not None for x in trades))


def main(weekly=False, dynamic=False):
    events = samples(weekly, dynamic=dynamic)
    days = sorted(events)
    cut = days[len(days)*2//3]
    train = {d: events[d] for d in days if d < cut}
    test = {d: events[d] for d in days if d >= cut}
    print(days, "test from", cut)
    ranking = []
    rules = ("aligned","switch","quiet") if dynamic else RULES
    for spec in product(rules, (False, True), ("fixed", "atr", "trail")):
        m = metrics(simulate(train, spec))
        ranking.append((m[0] >= 20 and not m[3], m[2]-m[4], spec, m))
    for eligible, score, spec, m in sorted(ranking, reverse=True):
        run = simulate(test, spec)
        sides = {}
        for _, symbol, side, pnl, _ in run[0]:
            bucket = sides.setdefault(symbol+" "+side, [0,0])
            bucket[0] += 1
            bucket[1] += pnl
        print(eligible, spec, m, metrics(run), metrics(simulate(test, spec, .005))[2],
              {k: (n, round(net)) for k, (n, net) in sides.items()})


if __name__ == "__main__":
    import sys
    main("--weekly" in sys.argv, "--dynamic" in sys.argv)
