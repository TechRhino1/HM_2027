import { expect, it } from "vitest";
import { ideaStatus } from "./IndiaLab";

const idea = {symbol:"NIFTY",rule:"call",entry:20,status:"Confirmed",quote_ts:100,until:200};
it("expires option confirmations faster than stock confirmations",()=>{
  expect(ideaStatus(idea,111)).toBe("Confirmed");
  expect(ideaStatus({...idea,option:true},111)).toBe("Watchlist");
  expect(ideaStatus(idea,131)).toBe("Watchlist");
});
it("rejects future quotes and leaves research unconfirmed",()=>{
  expect(ideaStatus(idea,99)).toBe("Watchlist");
  expect(ideaStatus({...idea,status:"Paper only"},101)).toBe("Paper only");
});
