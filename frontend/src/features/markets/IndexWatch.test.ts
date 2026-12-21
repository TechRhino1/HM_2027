import { expect, it } from "vitest";
import { nearestStrike, chainTime, freshIndexQuote } from "./OptionDesk";

it("expires broker books independently of exchange reference prices", () => {
  const q = {ts:100,spot_ts:99,strike:25000,expiry:"22-Dec-2026",ask:100,bid:99};
  expect(freshIndexQuote(q,101)).toEqual(q);
  expect(freshIndexQuote(q,110)).toBeUndefined();
  expect(freshIndexQuote({...q,spot_ts:94},101)).toBeUndefined();
  expect(freshIndexQuote(q,98)).toBeUndefined();
});

it("distinguishes BSE publication time in IST from contract quotes", () => {
  const bse = {...chain, symbol:"SENSEX", published_at:1797835380};
  expect(chainTime(bse,1797835400)).toMatch(/BSE published .*12:13 IST · Contract time unverified/);
  expect(chainTime(bse,1797835300)).toBe("Quote time unavailable");
  expect(chainTime({...bse, symbol:"NIFTY"},1797835400)).toBe("Quote time unavailable");
});

const chain = {symbol: "NIFTY", expiry: "22-Dec-2026", spot: 25584,
  rows: [25500,25600,25650].map(strike => ({strike, call: {bid:50,ask:51}, put: {bid:70,ask:71}})), prov:{}};

it("selects the closest matched CE and PE strike without mixing indices", () => {
  expect(nearestStrike(chain, "NIFTY")?.strike).toBe(25600);
  expect(nearestStrike(chain, "SENSEX")).toBeUndefined();
  expect(nearestStrike({...chain, symbol:"SENSEX"}, "SENSEX")?.put?.ask).toBe(71);
  expect(nearestStrike({...chain, rows:[]}, "NIFTY")).toBeUndefined();
  expect(nearestStrike({...chain, spot:0}, "NIFTY")).toBeUndefined();
});
