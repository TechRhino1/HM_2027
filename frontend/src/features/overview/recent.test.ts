import { expect, it } from "vitest";
import { recentCloses } from "./recent";
const now = Date.UTC(2026, 11, 27);
const row = { ticket: 1, symbol: "BTCUSD", volume: .01, entry_price: 1, timestamp: new Date(now).toISOString() };
const close = { ...row, closed_at: new Date(now - 36 * 3600000).toISOString(), realized_pnl: 0 };
it("distinguishes a flat close from an open position and a quiet day", () => {
  expect(recentCloses([row, close], 24, now).trades).toEqual([]);
  expect(recentCloses([row, close], 48, now)).toEqual({ trades: [close], incomplete: false, last: now - 36 * 3600000 });
});
it("flags incomplete data instead of treating it as zero", () => {
  for (const t of [{ ...row, exit_price: 1 }, { ...close, realized_pnl: undefined }, { ...close, closed_at: new Date(now + 1000).toISOString() }])
    expect(recentCloses([t], 48, now).incomplete).toBe(true);
});
