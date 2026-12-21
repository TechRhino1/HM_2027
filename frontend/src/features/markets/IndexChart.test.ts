import {it,expect} from "vitest";
import {watchRange} from "./IndexChart";
import {indexDecision} from "./OptionDesk";

it("excludes the forming candle and does not bridge missed intervals",()=>{
  const bars=Array.from({length:7},(_,i)=>({time:i*60,open:100,low:99,high:i===6?200:101,close:100}));
  expect(watchRange(bars,60)).toEqual({low:99,high:101});
  expect(watchRange(bars.filter(b=>b.time!==180),60)).toBeUndefined();
});
it("allows only one confirmed direction and withdraws it on disagreement",()=>{
  const ce={k:"NSE:NIFTY:expiry:25000:CE",side:"CE",state:"pending",stream:"live",style:"confirmed",regime:"up",x:{volume:1,pressure:1},expires:102,available:true,valid_until:101,lots:1} as Parameters<typeof indexDecision>[0][number];
  const pe={...ce,k:"BSE:SENSEX:expiry:83000:PE",side:"PE",regime:"down"};
  expect(indexDecision([ce,pe],100).winner).toBeFalsy();
  expect(indexDecision([ce,ce],100).winner).toBe(ce);
  expect(indexDecision([pe],102).winner).toBeFalsy();
});
