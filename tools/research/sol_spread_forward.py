"""Same-tick SOLUSD 10% vs 15% comparison. Never read by the order engine."""
import json
import time
from functools import partial
from jarvis.forward_tests.session_trials import FILE as DEMO_FILE, SOL
from jarvis.forward_tests.momentum_trials import summarize
from tools.research.session_forward import observe, display_status

FILE = DEMO_FILE.with_name("sol_spread_pair_v1.json")
VERSION = "paper-sol-10-15-v1"


def results(s):
    cut = s.get("reset", 0)
    scores = {}
    for name in ("cap10", "cap15"):
        rows = [r for r in s["closed"] if r["opened"] > cut and r["variant"] == name]
        metrics, _ = summarize(rows)
        scores[name] = dict(metrics, wins=sum(r["net"] > 0 for r in rows),
                            carry=sum(r["carry"] for r in rows), active=name in s["open"])
    return scores


def status():
    data = json.loads(FILE.read_text())
    if data["version"] != VERSION or data["source"] != "demo_ticks":
        raise ValueError("unexpected spread comparison")
    s = data["symbols"][SOL]
    now = time.time()
    print("SOLUSD paper only", "age", round(now-data["updated"],1),
          display_status(SOL,s,now), "gaps", len(s["gaps"]), "crossovers", len(s.get("signals", [])))
    print(results(s))
    if s.get("signals"):
        print("Last signal", s["signals"][-1])


if __name__ == "__main__":
    import sys
    if "--status" in sys.argv:
        status()
    else:
        from tools.research.risk_shadow import main
        main(FILE, VERSION, (SOL,), partial(observe, compare_spreads=True))
