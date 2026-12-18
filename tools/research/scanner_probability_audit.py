"""Read-only audit of the current deployment and probability rules, without broker orders."""
import csv
from pathlib import Path
from types import SimpleNamespace

from jarvis.backtesting.exit_geometry import deployment_refusal
from jarvis.config.settings import SETTINGS
from jarvis.data.symbol_registry import all_symbols
from jarvis.intelligence.auto_tune_engine import AutoTuneEngine, _demo_style_prior
from jarvis.intelligence.decision_engine import consistent_gate, _BASE_RATE_WIDTHS


def main():
    margin = SETTINGS.gates.prob_policy_margin
    syms = [s.canonical for s in all_symbols()]
    orch = SimpleNamespace(mode="demo", symbols=SETTINGS.trading.symbols)
    result = AutoTuneEngine.tune_universe(orchestrator=orch, mode="DYNAMIC")
    print("Offline selection",result["active_symbols"])
    reasons = {r["symbol"]:r["reason"] for r in result["details"]}
    rows = []
    for sym in syms:
        prior = _demo_style_prior(sym)
        for style in ("SCALP","DAY_TRADING","SWING","H4_SWING"):
            why = deployment_refusal(sym,style)
            for rr in _BASE_RATE_WIDTHS:
                # Synthetic unit stop only to test the zero-cost limit, never a market quote.
                g=consistent_gate(sym,style,"BUY",100.,1.,rr,0.,0.,1.,margin)
                rows.append(dict(symbol=sym,style=style,rr=rr,measured="p_used" in g,
                    p=g.get("p_used"),required=g.get("required"),ev=g.get("ev_r"),
                    probability_ok=g["passes"],reason=g["reason"],deployment=why or "eligible",
                    dynamic_reason=reasons.get(sym),train_prior=prior[0] if prior and prior[2]==style else None))
    assert len(rows)==24*4*8
    file=Path("reports/scanner_probability_audit.csv")
    with file.open("w",newline="",encoding="utf8") as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    print("measured",sum(r["measured"] for r in rows),"passes",sum(r["probability_ok"] for r in rows))
    print("eligible",sorted({(r["symbol"],r["style"]) for r in rows if r["deployment"]=="eligible"}))
    print("best cases by margin",[(m,sum(r["measured"] and r["ev"]>0 and
          r["p"] >= 1/(1+r["rr"])+m for r in rows)) for m in (0,.005,.01,.02,.03)])
    print("USDCAD",reasons["USDCAD"],[(r["rr"],r["ev"]) for r in rows if r["symbol"]=="USDCAD" and r["style"]=="SWING"])


if __name__=="__main__":
    main()
