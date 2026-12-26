"""Read-only HM demo review. Run from the project root with python -m tools.research.restart_review."""
import datetime as dt
import json
from pathlib import Path
import sqlite3
from collections import defaultdict

from jarvis.data.deal_accounting import net_pnl, position_fills, total

START = dt.datetime.fromisoformat("2026-12-19T06:12:03+00:00")
# Verified against UTC entry timestamps in the journal and terminal ticks at restart.
BROKER_CUTOFF = START.timestamp() + 7200
ROOT = Path(__file__).resolve().parents[2]


def review(fills, positions, journal):
    groups = defaultdict(list)
    for deal in fills:
        if deal.type in (0, 1) and deal.position_id:
            groups[deal.position_id].append(deal)
    opened = {p.identifier: p for p in positions}
    carried, active, closed, incomplete = [], [], [], []
    manual = []
    for pid, deals in groups.items():
        first, last, _, entries, exits = position_fills(deals)
        if first is None or first.magic != 888999:
            continue
        if "manualdesk" in (getattr(first, "comment", "") or "").lower():
            if first.time >= BROKER_CUTOFF and last is not None and pid not in opened:
                manual.append(net_pnl(deals))
            continue
        if any(d.entry == 2 for d in deals):
            incomplete.append(first.symbol)
            continue
        current = opened.get(pid)
        old = first.time < BROKER_CUTOFF
        record = journal.get(pid, {})
        item = dict(symbol=first.symbol, strategy=record.get("strategy"), style=record.get("trade_style"))
        if current is not None:
            item.update(floating=round(current.profit + current.swap, 2), protected=current.sl > 0,
                        booked_on_open=round(net_pnl(deals), 2))
            (carried if old else active).append(item)
        elif last is None:
            incomplete.append(first.symbol)
        elif not old:
            net = round(net_pnl(deals), 2)
            item.update(net=net, gross=round(total(deals, "profit"), 2),
                        costs_and_swap=round(net-total(deals, "profit"), 2),
                        exit_reason={3:"expert", 4:"stop", 5:"target", 6:"stop out"}.get(last.reason, "other"),
                        journal_reason=record.get("exit_reason"), exit_fills=len(exits),
                        entry_price=first.price, final_exit_price=last.price,
                        initial_sl=record.get("initial_sl"), planned_rr=record.get("planned_rr"))
            closed.append(item)
    pnl = [x["net"] for x in closed]
    return dict(start_utc=START.isoformat(), checked_utc=dt.datetime.now(dt.timezone.utc).isoformat(),
                closed=len(pnl), wins=sum(v>0 for v in pnl), losses=sum(v<0 for v in pnl),
                net=round(sum(pnl), 2), mean=round(sum(pnl)/len(pnl), 3) if pnl else None,
                loss_details=[x for x in closed if x["net"]<0], new_open=active,
                carried_open=carried, incomplete=incomplete,
                manual_closed=len(manual), manual_net=round(sum(manual), 2))


def main():
    import MetaTrader5 as mt5
    if not mt5.initialize(timeout=10000):
        raise SystemExit("MT5 unavailable")
    try:
        account = mt5.account_info()
        if not account or account.trade_mode != mt5.ACCOUNT_TRADE_MODE_DEMO:
            raise SystemExit("A verified demo account is required")
        positions = mt5.positions_get()
        deals = mt5.history_deals_get(START-dt.timedelta(days=1), dt.datetime.now(dt.timezone.utc)+dt.timedelta(days=1))
        after = mt5.account_info()
        if (deals is None or positions is None or not after or after.login != account.login
                or after.server != account.server or after.trade_mode != mt5.ACCOUNT_TRADE_MODE_DEMO):
            raise SystemExit("Account changed or incomplete MT5 snapshot")
        conn = sqlite3.connect((ROOT/"data/jarvis_history.db").as_uri()+"?mode=ro", uri=True)
        conn.row_factory = sqlite3.Row
        try:
            rows = conn.execute("""SELECT COALESCE(position_id,ticket) pid, strategy, trade_style,
                exit_reason, initial_sl, planned_rr FROM executed_trades WHERE execution_mode='demo'
                AND account_login=? AND server=?""", (account.login, account.server))
            report = review(deals, positions, {row["pid"]:dict(row) for row in rows})
            print(json.dumps(dict(currency=account.currency, **report), indent=2))
        finally:
            conn.close()
    finally:
        mt5.shutdown()


if __name__ == "__main__":
    main()
