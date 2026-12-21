"""Read-only reconciliation of original adaptive 15 minute index paper trials."""
import json
import csv
import sqlite3
from collections import Counter
from contextlib import closing

from jarvis.markets import option_lab as lab


def reconcile(db, row):
    if "exit_time" not in row:
        return "no exit"
    trial = {k: v for k, v in row.items() if k not in
             {"net", "broken", "gap", "exit", "exit_time", "labels", "execution_verified"}}
    trial.update(state="pending", last=row["ts"], selected=False)
    for received, body in db.execute(
        "SELECT received,body FROM ticks WHERE k=? AND received>? AND received<=? ORDER BY received,ts",
        (row["k"], row["start"], row["exit_time"]),
    ):
        q = json.loads(body)
        lab.advance(None, trial, q, received)
        if trial.get("gap"):
            return "interrupted before exit"
        if "net" in trial:
            if (trial["fill_source"] == row["source"]
                    and all(trial[k] == row[k] for k in ("fill", "exit", "exit_time", "net"))):
                return "verified exit only"
            break
        if trial["state"] == "missed":
            break
    return "unmatched"


def main():
    with closing(sqlite3.connect("file:data/india_lab/options-v1.sqlite?mode=ro", uri=True)) as db:
        rows = [json.loads(r[0]) for r in db.execute("""SELECT body FROM trials
            WHERE json_extract(body,'$.day')='2026-12-21'
            AND json_extract(body,'$.source')='Upstox/indices'
            AND json_extract(body,'$.role')='original'
            AND json_extract(body,'$.policy')='adaptive'
            AND json_extract(body,'$.horizon')=15 ORDER BY start,id""")]
        gaps = {r["id"]: reconcile(db, r) for r in rows if r["state"] == "gap"}
        print(Counter(gaps.values()))
        with open("data/india_lab/dec21_research/gaps.csv", "w", newline="", encoding="utf-8") as f:
            writer = csv.writer(f)
            writer.writerow(["trial", "contract", "start_IST", "classification", "verified_net_INR"])
            for r in rows:
                status = gaps.get(r["id"])
                if status:
                    writer.writerow([r["id"], r["k"], lab.clock(r["start"]).isoformat(),
                                     status, r["net"] if status == "verified exit only" else ""])
        for symbol in ("NIFTY", "SENSEX"):
            for side in ("CE", "PE"):
                cohort = [r for r in rows if r["symbol"] == symbol and r["side"] == side]
                closed = [r for r in cohort if r["state"] == "closed"]
                extra = [r for r in cohort if gaps.get(r["id"]) == "verified exit only"]
                print(symbol, side, "complete, wins, correct, TP1, gross, net, exit-only, extra net",
                      len(closed), sum(r["net"] > 0 for r in closed),
                      sum(r["labels"]["direction"] for r in closed),
                      sum(r["labels"]["tp1"] for r in closed),
                      round(sum((r["exit"]-r["fill"])*r["lot"] for r in closed), 2),
                      round(sum(r["net"] for r in closed), 2),
                      len(extra), round(sum(r["net"] for r in extra), 2))


if __name__ == "__main__":
    main()
