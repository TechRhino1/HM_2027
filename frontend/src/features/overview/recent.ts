import { isNum, parseTime } from "../../lib/format";
import type { ClosedTrade } from "../../lib/types";

export function recentCloses(rows: ClosedTrade[], hours: 24 | 48, now = Date.now()) {
  const trades: ClosedTrade[] = [];
  let incomplete = rows.length >= 1000;
  let last = 0;
  for (const t of rows) {
    if (!t.closed_at && !t.exit_time && !isNum(t.exit_price)) continue;
    const time = parseTime(t.closed_at || t.exit_time)?.getTime();
    if (!time || time > now) {
      incomplete = true;
      continue;
    }
    last = Math.max(last, time);
    if (time < now - hours * 3600000) continue;
    if (!isNum(t.realized_pnl) && !isNum(t.profit)) incomplete = true;
    trades.push(t);
  }
  return { trades, incomplete, last };
}
