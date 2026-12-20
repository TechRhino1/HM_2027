"""Exploratory OHLC replay. No fabricated order books or automatic qualification."""
import json
import time
import argparse
from collections import defaultdict
from pathlib import Path
from jarvis.config.paths import DATA_DIR
from jarvis.markets.data import yahoo
from jarvis.markets.india_models import compare, replay


def run(symbols, root, rng="1mo"):
    rows, failed, counts = [], {}, {}
    for symbol in symbols:
        try:
            bars = yahoo.bars(symbol,"IN","5m",rng)["bars"]
            counts[symbol] = len(bars)
            rows.extend(dict(**r,symbol=symbol) for r in replay(bars,time.time()))
        except Exception as exc:
            failed[symbol] = type(exc).__name__
    groups = defaultdict(list)
    for r in rows:
        groups[(r["rule"], r["horizon"])].append(r)
    report = dict(as_of=time.time(), bars=counts, failed=failed, results=[], models={},
                  note="Exploratory OHLC · ₹1,000 risk per idea · 10 bps each side plus fees · overlaps possible · ineligible for confirmation")
    for (rule,horizon), trades in sorted(groups.items()):
        report["results"].append(dict(rule=rule,horizon=horizon,n=len(trades),
            hit=sum(r["net"]>0 for r in trades)/len(trades), net_r=sum(r["r"] for r in trades),
            stress_r=sum(r["stress"] for r in trades)))
    for horizon in ("30m","close"):
        try:
            report["models"][horizon] = compare([r for r in rows if r["horizon"]==horizon])
        except Exception as exc:
            failed[horizon] = type(exc).__name__
    if rows:
        root.mkdir(parents=True,exist_ok=True)
        path = root / f"replay-{int(report['as_of'])}.json"
        path.write_text(json.dumps(dict(report,trades=rows)),encoding="utf8")
        tmp = path.with_suffix(".tmp")
        tmp.write_text(json.dumps(report),encoding="utf8")
        tmp.replace(root/"latest.json")
    return report


if __name__=="__main__":
    p = argparse.ArgumentParser()
    p.add_argument("symbols",nargs="*",default=["RELIANCE","HDFCBANK","ICICIBANK","INFY","TCS","SBIN","ITC","LT","AXISBANK","BHARTIARTL"])
    p.add_argument("--range",default="1mo")
    args = p.parse_args()
    print(json.dumps(run(args.symbols,Path(DATA_DIR)/"india_lab",args.range),indent=2))
