"""Compile the 24-symbol audit. Fail if any native replay is missing or errored."""
from pathlib import Path
from collections import Counter
from statistics import mean
from itertools import product
import csv
import json

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "reports/fresh24"


def main():
    with (OUT/"summary.csv").open() as f:
        rows = list(csv.DictReader(f))
    symbols = sorted({r["symbol"] for r in rows})
    assert len(symbols)==24
    by = {(r["symbol"],r["tf"],r["rule"],r["filtered"],r["window"]):r for r in rows}
    keys = list(product(symbols, ("M5","M15","H1","H4"), ("breakout","pullback"), ("True","False")))
    def passed(row):
        return row and int(row["n"])>=30 and float(row["stress"])>0
    def passes(key, period):
        return bool(passed(by.get((*key,period))))
    survivors = [k for k in keys if passes(k,"train") and passes(k,"test")]
    with (OUT/"coverage.csv").open("w",newline="") as out:
        w = csv.writer(out)
        w.writerow(["symbol","tf","broker","from","to","bars","days","quality"])
        for s,tf in product(symbols,("M1","M5","M15","H1","H4","D1")):
            m = json.loads((ROOT/f"data/market/real/{s}/{s}_{tf}_365d.manifest.json").read_text())
            assert m["quality"]["ok"] and not m["synthetic"] and m["requested_symbol"]==s
            w.writerow([s,tf,m["broker_symbol"],m["start"],m["end"],m["rows"],m["span_days"],True])
    audit = json.loads((OUT.parent/"trade_quality_audit_365d.json").read_text())
    with (OUT/"gate_ceiling.csv").open("w",newline="") as f:
        writer = csv.writer(f)
        writer.writerow(["style","symbol","rr","sample","p_used_before_cost","zero_cost_headroom","audit_net_r"])
        for style,group in audit["styles"].items():
            for sym,data in group.items():
                for name,v in data.items():
                    if name.endswith("_costs") and v.get("n"):
                        rr = float(name[2:-6])
                        win = v["win_rate_equiv"]
                        writer.writerow([style,sym,rr,v["n"],win,win-1/(1+rr),v["expectancy_r"]])
    lines = ["# HM demo research | 18 December 2026", "",
        "## Decision", "",
        "Retain the current deployment and risk limits. Gold H1 merits a prospective paper test. None of the results below qualifies a new main-scanner order. The December 3 evidence remains in place. The current history overlaps earlier research and cannot serve as independent confirmation.", "",
        "## Broker data and scope", "",
        "MT5 supplied six timeframes for 24 registered instruments. See coverage.csv for broker aliases, actual dates and counts. CA60 and NETH25 H4 came from the successful retry. One-minute history spanned 66 to 69 days and was too short for both windows. The comparison uses M5, M15, H1 and H4 only. M5 begins later for many symbols. No history was padded.", "",
        "HM native replay used H4_SWING only, June 17 through the December 17 00:00 UTC bar cutoff, 100 primary bars of warmup, actual spread where available, live exit settings and a simulated 10,000 balance with 0.5% risk. The H4 replay is a diagnostic, not a complete train and holdout promotion run. A zero-trade result has no measurable expectancy.", "",
        "## Native scanner and separate rule comparisons", "",
        "First failure is the most frequent recorded reason across bars. Multiple gates may fail on one bar. The next columns average the two unfiltered 12-bar rules equally across four timeframes in the later period, in units of 1.5 times the prior 20-bar mean true range. This diagnostic average is not portfolio P&L. Survivors require 30 or more fills and positive mean after double spread in each period. Duplicate variants count separately in this column.", "",
        "| Symbol | H4 trades | Most frequent first rejection | Gross | Spread | After spread | Survivors / 16 |",
        "|---|---:|---|---:|---:|---:|---:|"]
    reasons = Counter()
    totals = []
    for s in symbols:
        d = json.loads((OUT.parent/f"fresh24_after/{s}__H4_SWING.json").read_text())
        before = json.loads((OUT.parent/f"fresh24_native/{s}__H4_SWING.json").read_text())
        assert "error" not in d and "error" not in before
        totals.append((before["n_trades"],d["n_trades"]))
        reasons.update(d["rejection_stats"])
        why,n = Counter(d["rejection_stats"]).most_common(1)[0]
        x = [v for k,v in by.items() if k[0]==s and k[3:]==("False","test")]
        assert len(x)==8
        stats = " | ".join(f"{mean(float(v[f]) for v in x):+.3f}" for f in ("gross","cost","net"))
        lines.append(f"| {s} | {d['n_trades']} | {why} ({n}) | {stats} | {sum(k[0]==s for k in survivors)} |")
    lines.extend(["",f"Native H4 fills before and after corrections were {sum(a for a,b in totals)} and {sum(b for a,b in totals)}. The leading first rejections were "+", ".join(f"{s} ({n})" for s,n in reasons.most_common(5))+".", "",
        "## Exploratory rule comparison", "",
        "The early period starts December 19, 2025 and ends June 13, 2026. The later period covers June 17 through December 17, 2026. The split separates the calculations chronologically. Selecting candidates after observing both periods makes this exploratory. Each variant takes non-overlapping trades at the next open after a 20-bar channel break or a recross of the 20 EMA in the direction of the 20 versus 100 EMA trend. Optional spread filter requires prior spread no greater than 8% of the risk unit. Exit is 12 bars later. Bid OHLC plus ask spread on the buy leg, using broker point size and a typical-spread fallback for missing spread. No commissions, financing, latency, tick slippage, margin or portfolio constraints in this comparison. Doubling spread tests sensitivity and cannot capture every cost.", "",
        f"Of 384 attempted variants, {len(rows)} of 768 period results had fills. {sum(passes(k,'train') for k in keys)} passed the early screen, {len(survivors)} passed both. Five distinct trade sequences remained after deduplication. Missing combinations have no fills. Filtered means exclude empty variants and therefore change composition.", "",
        "| Later period | Unfiltered mean | Filtered mean | Variants with filtered fills / 48 |","|---|---:|---:|---:|"])
    for tf in ("M5","M15","H1","H4"):
        vals = [[float(r["net"]) for r in rows if r["window"]=="test" and r["tf"]==tf and r["filtered"]==flag] for flag in ("False","True")]
        lines.append(f"| {tf} | {mean(vals[0]):+.3f} | {mean(vals[1]):+.3f} | {len(vals[1])} |")
    lines.extend(["", "## Protective exits", "",
        "A second pass imposed a one-unit stop and two-unit target with the original maximum holding time. The stop wins simultaneous touches and adverse opening gaps fill at the open. Results below use twice the recorded spread. The last column removes the best later entry week.", "",
        "| Rule | Early mean | Later mean | Later excluding best week |","|---|---:|---:|---:|"])
    with (OUT/"brackets.csv").open() as f:
        br = list(csv.DictReader(f))
    for a,b in zip(br[::2],br[1::2]):
        lines.append(f"| {a['symbol']} {a['tf']} {a['rule']} | {float(a['protected_stress']):+.3f} | {float(b['protected_stress']):+.3f} | {float(b['without_best_week']):+.3f} |")
    lines.append((OUT/"interpretation.md").read_text(encoding="utf-8-sig"))
    (OUT/"report.md").write_text("\n".join(lines),encoding="utf8")
    print(lines[40:44],reasons.most_common(6))


if __name__ == "__main__":
    main()
