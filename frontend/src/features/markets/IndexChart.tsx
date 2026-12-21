import { useEffect, useState } from "react";
import { Candle, CandleChart, PriceLevel } from "../../components/Chart";
import { qs } from "../../lib/api";
import { usePoll } from "../../lib/hooks";
import { emaLine } from "../trade/chartModel";
import "./option-desk.css";

type Contract = { k:string; side:string; strike:number; expiry:string; ts:number; bid:number; ask:number; bq:number; aq:number };
type Snapshot = { symbol:string; contract:string; seconds:number; choices:Contract[]; bars:Candle[]; ts:number; loading_history?:boolean; incomplete_history?:boolean };
type Plan = { k:string; valid_until:number; entry:number; targets:number[]; stop:number; prob:Record<string,number>; boundary:number; side:string; style:string; horizon:string };
const periods = [15,30,60,180,300,900,1800,3600];
const fmt = (x:number) => x.toLocaleString("en-IN",{maximumFractionDigits:2});
const label = (q:Contract) => q.strike+" "+q.side+" · "+q.expiry;

export function watchRange(bars:Candle[], seconds:number) {
  const prior = bars.slice(-13,-1);
  if (prior.length < 5 || prior.some((b,i) => bars[bars.length-prior.length+i].time-b.time !== seconds)) return;
  return { high:Math.max(...prior.map(b=>b.high)), low:Math.min(...prior.map(b=>b.low)) };
}

export function IndexChart({symbol, initial="", plan, reason, watch}:{
  symbol:string; initial?:string; plan?:Plan; reason?:string; watch?:Plan & {expires:number; ts:number; x:Record<string,number>};
}) {
  const [seconds,setSeconds] = useState(60);
  const [contract,setContract] = useState(initial);
  const [now,setNow] = useState(Date.now()/1000);
  const [layers,setLayers] = useState(true);
  useEffect(()=>{const id=setInterval(()=>setNow(Date.now()/1000),1000);return ()=>clearInterval(id)},[]);
  const url = "/api/markets/index-chart"+qs({symbol,contract,seconds});
  const {data,error,reload} = usePoll<Snapshot>(url,1200);
  const matches = data?.symbol===symbol && data.contract===contract && data.seconds===seconds;
  const bars = matches ? data.bars : [];
  const choices = data?.symbol===symbol ? data.choices || [] : [];
  const selected = choices.find(x=>x.k===contract);
  const age = matches && data.ts ? now-data.ts : Infinity;
  const fresh = !error && age>=0 && age<=10;
  const range = data?.loading_history || data?.incomplete_history ? undefined : watchRange(bars,seconds);
  const levels:PriceLevel[] = [];
  const trade = fresh && plan && plan.valid_until>now && plan.k.split(":")[1]===symbol ? plan : undefined;
  const idea = fresh && !trade && watch && watch.expires>now && now>=watch.ts && now-watch.ts<=10 &&
    (!contract || contract===watch.k) ? watch : undefined;
  const trend = emaLine(bars,9), slow = emaLine(bars,21);
  const lines = layers && !data?.loading_history && !data?.incomplete_history ? [{id:"fast",tone:"accent" as const,data:trend,label:"EMA 9"},
    {id:"slow",tone:"warn" as const,data:slow,label:"EMA 21"}] : [];
  if (trade && trade.k===contract) {
    levels.push({price:trade.entry,label:"Entry",tone:"accent"},{price:trade.stop,label:"SL",tone:"down"});
    trade.targets.forEach((price,i)=>levels.push({price,label:"TP"+(i+1),tone:"up"}));
  } else if (trade && !contract) {
    levels.push({price:trade.boundary,label:trade.side+" trigger",tone:"accent"});
  } else if (idea && !contract) {
    levels.push({price:idea.boundary,label:"Paper "+idea.side+" watch",tone:"warn",dashed:true});
  } else if (range && layers) {
    levels.push({price:range.high,label:"Watch high",tone:"accent",dashed:true},
      {price:range.low,label:"Watch low",tone:"warn",dashed:true});
  }
  const latest = bars[bars.length-1];
  const imbalance = selected ? (selected.bq-selected.aq)/(selected.bq+selected.aq) : 0;
  return <section className="odchart" aria-label={symbol+" intraday chart"}>
    <div className="odbar">
      <strong>{symbol==="NIFTY"?"NIFTY 50":symbol} · {selected ? label(selected) : contract || "Spot"}</strong>
      <span>{fresh ? "Upstox · "+Math.floor(age)+"s old" : "Waiting for fresh quotes"}</span>
      {latest && <strong>{fmt(latest.close)}</strong>}
    </div>
    <div className="odbar">
      <button className={"chip "+(!contract?"on":"")} onClick={()=>setContract("")}>Spot</button>
      {["CE","PE"].map(side=><select key={side} aria-label={"Open "+side+" chart"} value={selected?.side===side?contract:""} onChange={e=>setContract(e.target.value)}>
        <option value="" disabled>{side} strike</option>
        {choices.filter(q=>q.side===side).map(q=><option value={q.k} key={q.k}>{label(q)}{now-q.ts>10?" · stale":""}</option>)}
      </select>)}
      {periods.map(t=><button key={t} aria-pressed={t===seconds} className={"chip "+(t===seconds?"on":"")} onClick={()=>setSeconds(t)}>{t<60?t+"s":t<3600?t/60+"m":"1h"}</button>)}
      <button className={"chip "+(layers?"on":"")} aria-pressed={layers} onClick={()=>setLayers(!layers)}>EMA + levels</button>
    </div>
    {error && <button className="chip" onClick={reload}>Chart unavailable · Retry</button>}
    {data?.loading_history && <p role="status">Recent quotes first · Loading earlier candles…</p>}
    {data?.incomplete_history && <p role="status">Partial session · Earlier candles unavailable</p>}
    {bars.length>0 ? <div className="mk-chart"><CandleChart key={url} candles={bars} resetKey={url} levels={levels} lines={lines} digits={2} tfSec={seconds} initialBars={60} indiaTime /></div>
      : <p>{matches?"No recorded quotes for this contract today.":"Loading intraday quotes…"}</p>}
    <small>IST · {contract?"Sampled bid/ask midpoint, not traded price":"Sampled index level"} · Gaps are left unfilled</small>
    {selected && fresh && <p>Bid ₹{fmt(selected.bid)} · Ask ₹{fmt(selected.ask)} · Spread ₹{fmt(selected.ask-selected.bid)} · Depth imbalance {(100*imbalance).toFixed(0)}%</p>}
    {fresh && range && layers && <p>Watch only · {slow.length ? (trend[trend.length-1].value > slow[slow.length-1].value?"EMA 9 above EMA 21":"EMA 9 at or below EMA 21"):"Building trend history"} · Prior range {fmt(range.low)} – {fmt(range.high)} · {latest.close>range.high?"Above range":latest.close<range.low?"Below range":"Inside range"}</p>}
    {idea && <div className="odempty">
      <strong>Developing setup · Paper only · {idea.side} {idea.k.split(":")[3]}</strong>
      <p>{idea.style} · Underlying boundary {fmt(idea.boundary)} · Forecast move ±{(100*idea.x.volatility).toFixed(2)}% · {idea.horizon==="close"?"To close":idea.horizon+" min"}</p>
      <button className="chip" onClick={()=>setContract(idea.k)}>Inspect option</button>
    </div>}
    {trade ? <div className="odempty">
      <button className="chip on" onClick={()=>setContract(trade.k)}>Open qualified {trade.side} · {trade.k.split(":")[3]}</button>
      <p>{trade.style} · {trade.horizon==="close"?"To close":trade.horizon+" min"} · Entry ₹{fmt(trade.entry)} · SL ₹{fmt(trade.stop)} · TP {trade.targets.map(fmt).join(" / ")}</p>
      <small>Model profit probability {trade.prob.profit==null?"unavailable":(100*trade.prob.profit).toFixed(1)+"%"}</small>
    </div> : <p><strong>Watch only</strong> · {fresh ? reason || "See Early signals for validated entries." : "No current quote confirmation."}</p>}
  </section>;
}
