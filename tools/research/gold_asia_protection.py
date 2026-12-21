"""Read-only GOLD.i# demo replay. All times are broker clock."""
from datetime import datetime, timezone
from itertools import groupby
import MetaTrader5 as mt

SYMBOL = "GOLD.i#"


def simulate(rows, entry, risk, cap):
    stop = entry - risk
    distance = min(risk, entry * cap)
    for opening, high, low in rows:
        if low <= stop:
            return min(opening, stop)
        if high >= entry + distance:
            stop = max(stop, round(high - .7 * distance, 2))
    return None


def main():
    if not mt.initialize() or mt.account_info().trade_mode != mt.ACCOUNT_TRADE_MODE_DEMO:
        raise RuntimeError("Requires a connected demo terminal")
    bars = mt.copy_rates_from_pos(SYMBOL, mt.TIMEFRAME_M1, 1, 90000)
    point = mt.symbol_info(SYMBOL).point
    caps = [1, .0042, .006]
    results = {c: [] for c in caps}
    for day, group in groupby(bars, lambda b: b["time"] // 86400):
        if day >= datetime(2026, 12, 21, tzinfo=timezone.utc).timestamp() // 86400:
            continue
        minutes = {int(b["time"] % 86400 // 60): b for b in group}
        if 62 not in minutes or 600 not in minutes or minutes[62]["spread"] <= 0:
            continue
        rows = [(b["open"], b["high"], b["low"]) for t, b in minutes.items() if 62 <= t < 600]
        if len(rows) < 530:
            continue
        entry = minutes[62]["open"] + minutes[62]["spread"] * point
        for cap in caps:
            exit_px = simulate(rows, entry, entry * 32.02 / 3661.20, cap)
            results[cap].append((exit_px or minutes[600]["open"]) - entry)
    for cap, pnl in results.items():
        n = len(pnl)
        print(cap, n, "wins", sum(x > 0 for x in pnl), "points by half", round(sum(pnl[:n//2]), 2), round(sum(pnl[n//2:]), 2))
    start = datetime(2026, 12, 21, 1, 2, 18, tzinfo=timezone.utc)
    end = start.replace(hour=6, minute=0, second=0)
    ticks = mt.copy_ticks_range(SYMBOL, start, end, mt.COPY_TICKS_ALL)
    for cap in caps:
        fills = []
        for offset in range(10):
            def samples():
                last = -1
                for t, bid in zip(ticks["time"], ticks["bid"]):
                    bucket = (t + offset) // 10
                    if bid > 0:
                        yield bid, bid if bucket != last else 0, bid
                        last = bucket
            fills.append(simulate(samples(), 3661.20, 32.02, cap))
        print(cap, "tick exits by 10s polling phase", [float(x) if x else None for x in fills])


if __name__ == "__main__":
    try:
        main()
    finally:
        mt.shutdown()
