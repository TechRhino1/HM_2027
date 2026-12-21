"""Read-only smoke replay of legacy live-book trials, never included in forward results."""
from collections import defaultdict
from contextlib import closing
from itertools import groupby, product
import json
import sqlite3

from jarvis.markets import index_experiments as lab


def replay(db):
    state = lab.initial()
    signals = defaultdict(list)
    results = defaultdict(dict)
    for side, style, h, policy in product(("CE", "PE"), ("aggressive", "confirmed"), lab.HORIZONS, lab.EXITS):
        family = f"cepe-1/index/live/{side}/{style}/{h}/{policy}/original"
        for body, in db.execute("SELECT body FROM trials WHERE family=?", (family,)):
            r = json.loads(body)
            if not lab.eligible(r) or r["day"] != "2026-12-21":
                continue
            signals[r["start"]].append(r)
            when = r["expires"] if r["state"] == "missed" else r.get("end", r["deadline"]+10)
            if r["state"] == "closed":
                r["execution_verified"] = not r.get("gap")
            results[when][r["id"]] = r
    for t in sorted(signals.keys() | results.keys()):
        lab.settle(state, results[t], t)
        if signals[t]:
            lab.select(state, signals[t], t)
    return state


if __name__ == "__main__":
    with closing(sqlite3.connect("file:data/india_lab/options-v1.sqlite?mode=ro", uri=True)) as db:
        print("Rule,Minutes,Exit,Closed,Wins,Correct,Net,Stress,Drawdown,Gaps,Misses,Conflicts")
        for run in replay(db)["runs"]:
            print(*(run[k] for k in ("rule","minutes","exit","closed","wins","correct","net",
                                    "stress","drawdown","gaps","misses","conflicts")), sep=",")
