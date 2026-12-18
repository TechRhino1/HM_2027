"""Read-only analysis of archived broker fills and the frozen selection study.
Run from the project root with python tools/research/demo_review.py.
"""
from pathlib import Path
import json
import pandas as pd

ROOT = Path(__file__).resolve().parents[2] / "research_out"


def payoff(group):
    net = group.net_ccy.dropna()
    gains, losses = net[net > 0], -net[net < 0]
    return {
        "count": len(net),
        "net": round(float(net.sum()), 2),
        "win_pct": round(100 * len(gains) / len(net), 2) if len(net) else None,
        "avg_gain": round(float(gains.mean()), 3) if len(gains) else None,
        "avg_loss": round(float(losses.mean()), 3) if len(losses) else None,
        "profit_factor": round(float(gains.sum()/losses.sum()), 3) if len(losses) else None,
    }


def review():
    ledger = pd.read_parquet(ROOT / "cost_audit/ledger.parquet")
    trades = ledger.loc[ledger.manual.eq(False) & ledger.magic.eq(888999)].sort_values("t_close")
    amounts = trades[["profit_ccy", "commission_ccy", "fee_ccy", "swap_ccy"]]
    cells = pd.read_csv(ROOT / "selection/selection_cells.csv")
    split = len(trades) // 2
    return {
        "automated_closed_range": [str(trades.t_close.min()), str(trades.t_close.max())],
        "automated": payoff(trades),
        "first_half": payoff(trades.iloc[:split]),
        "second_half": payoff(trades.iloc[split:]),
        "reconciled_only": payoff(trades.loc[trades.reconciled.eq(True)]),
        "missing_strategy": int(trades.strategy.isna().sum()),
        "components": amounts.sum().round(2).to_dict(),
        "net_mismatches": int((amounts.sum(axis=1) - trades.net_ccy).abs().gt(.011).sum()),
        "by_style": {str(k): payoff(g) for k, g in trades.groupby("style", dropna=False)},
        "selection": {
            "tested": len(cells),
            "passed": int(cells.verdict.eq("PASS").sum()),
            "positive_both_windows": int(((cells.exp_sel > 0) & (cells.exp_conf > 0)).sum()),
            "positive_both_at_1_5x_cost": int(((cells.exp_sel_15x > 0) & (cells.exp_conf_15x > 0)).sum()),
        },
    }


if __name__ == "__main__":
    print(json.dumps(review(), indent=2, allow_nan=False))
