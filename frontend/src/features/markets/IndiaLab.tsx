import { useEffect, useState } from "react";
import { usePoll } from "../../lib/hooks";
import { Card, Empty, Loading } from "../../components/ui";
import "./india-lab.css";
import { OptionDesk } from "./OptionDesk";

const sections = ["Today’s picks", "Live intraday", "Option buying", "All strategies", "AI news", "Research lab", "Performance"];
type Leg = {key:string; side:string; qty:number; iv?:number; delta?:number};
type Idea = {symbol:string; rule:string; id?:string; group?:string; horizon?:string; status:string; reason?:string;
  option?:boolean; legs?:Leg[]; entry:number; stop?:number; target?:number; risk?:number; prob?:number;
  scenarios?:number[]; prov?:{as_of?:number; kind?:string}; quote_ts?:number; sector?:string; relative?:number;
  rvol?:number; until?:number; breakevens?:number[]; score?:number; expiry?:string};
type Metric = {n:number;net_r:number;stress_r:number;hit:number;drawdown:number};
type Lab = {
  comparison?:{finished?:number;options?:{symbol:string;expiry?:number;error?:string;note?:string;
    book?:{two_sided:number;last_trades:number};contracts:{key:string;status:string;last_trade?:number;
    values?:Record<string,{hm?:number;tv?:number}>}[]}[]};
  updated?:number; open?:boolean; errors?:string[]; session?:string; picks?:Idea[]; morning?:Idea[]; ideas?:Idea[];
  coverage?:{requested:number;scanned:number;delayed:number;stale?:number;as_of?:number;missing_symbols?:string[];missing:number;fo:number;membership?:string;fo_date?:string};
  news?:{id:string;title:string;link:string;source:string;symbol:string;published:number;received:number;direction?:string;horizon?:string;evidence?:string}[];
  flows?:{date:string;category:string;net_cr:number}[];
  replay?:{as_of:number;note:string;bars:Record<string,number>;results:(Metric & {rule:string;horizon:string})[];
    models:Record<string,{name:string;brier:number;baseline:number;n:number;final_n:number}[]>};
  marks?:{net:number;symbol:string;ts:number}[];
  delayed_paper?:{closed:number;net?:number;pending:number};
  paper?:{closed_net:number;confirmed_net:number;active:number;counts:Record<string,number>;
    losses?:Record<string,{n:number;net:number}>;news_test?:{n:number;base:number;news:number};
    recent:{symbol:string;rule:string;net:number;r:number;reason:string;end:number;status:string}[];
    versions:Record<string,{qualified:boolean;reasons:string[];history?:Metric;forward?:Metric}>};
};
const fmt = (n?:number,d=2) => typeof n==="number" && Number.isFinite(n) ? n.toLocaleString("en-IN",{minimumFractionDigits:d,maximumFractionDigits:d}) : "—";
const money = (n?:number) => n==null ? "—" : "₹"+fmt(n);
const stamp = (n?:number) => n ? new Date(n*1000).toLocaleString("en-IN",{timeZone:"Asia/Kolkata",day:"numeric",month:"short",hour:"2-digit",minute:"2-digit",second:"2-digit",hour12:false})+" IST" : "Time unknown";

export function ideaStatus(row:Idea, now:number) {
  if(row.status!=="Confirmed") return row.status;
  const age=now-(row.quote_ts||0);
  return age<0 || age>(row.option?10:30) || now>=(row.until||0) ? "Watchlist" : "Confirmed";
}

function Ideas({rows}:{rows:Idea[]}) {
  if(!rows.length) return <Empty title="No current candidates">Check market hours, scan coverage and data availability above.</Empty>;
  return <div className="in-grid">{rows.map((r,i)=>{
    const status=ideaStatus(r,Date.now()/1000);
    return <article key={r.id||r.symbol+i}>
      <header><strong>{r.symbol}</strong><span className={status==="Confirmed"?"in-ok":""}>{status}</span></header>
      <p>{r.rule} · {r.horizon||r.sector} {r.expiry}</p>
      <small>{stamp(r.quote_ts||r.prov?.as_of)} · {r.prov?.kind||"snapshot"}</small>
      <dl><dt>{r.option?"Net premium / unit":r.legs?"Reference entry":"Reference price"}</dt><dd>{money(r.entry)}</dd>
      {r.legs ? <><dt>{r.option?"Stop / target P&L per lot":"Stop / target price"}</dt><dd>{money(r.stop)} / {money(r.target)}</dd>
        <dt>Planned risk</dt><dd>{money(r.risk)}</dd>
        <dt>Estimated win rate</dt><dd>{r.prob==null?"Collecting":fmt(r.prob*100,1)+"%"}</dd></> :
        <><dt>Weekly vs sector</dt><dd>{fmt(r.relative)} pp</dd><dt>Relative volume</dt><dd>{fmt(r.rvol)}×</dd></>}
      </dl>
      {r.legs?.map(l=><p key={l.key}>{l.side} {l.qty} × {l.key}{l.iv!=null && <small> · IV {fmt(l.iv)}% · Δ {fmt(l.delta)}</small>}</p>)}
      {r.scenarios && <p>30m net estimate at IV −5 / flat / +5 points<br/>{r.scenarios.map(n=>money(n)).join(" / ")}</p>}
      {!!r.breakevens?.length && <small>Expiry breakevens {r.breakevens.map(n=>money(n)).join(", ")}</small>}
      {r.until && <p>Time exit · {stamp(r.until)}</p>}
      <small>{r.status!==status?"Fresh confirmation required":r.reason}</small>
    </article>;
  })}</div>;
}

export function IndiaLab(){
  const [tab,setTab]=useState(()=>new URLSearchParams(window.location.search).get("view")==="options"?2:0);
  const poll=usePoll<Lab>("/api/markets/india-lab",5000);
  const [,setClock]=useState(0);
  useEffect(()=>{
    const id=window.setInterval(()=>setClock(Date.now()),1000);
    return ()=>window.clearInterval(id);
  },[]);
  const d=poll.data;
  if(!d) return poll.loading?<Loading/>:<Empty title="India research feed unavailable">Check the dashboard service and its version.</Empty>;
  const c=d.coverage, p=d.paper, test=d.replay;
  const rows=(d.ideas||[]).filter(i=>tab===1?!i.option:i.option&&(tab===3||(i.legs?.length===1&&i.legs[0].side==="BUY")));
  return <section className="in-lab">
    <div className="in-top"><div><small>INDIA  /  RESEARCH DESK</small><h2>{d.open?"Session open":d.session||"Awaiting recorder"}</h2>
      <small>Recorder updated {stamp(d.updated)} · Advisory and paper only</small></div>
      <div><small>Screened</small><strong>{c?c.scanned+" / "+c.requested:"—"}</strong></div>
      <div><small>Delayed · stale · missing</small><strong>{c?[c.delayed,c.stale??"—",c.missing].join(" · "):"—"}</strong></div>
      <div><small>F&O stocks</small><strong>{c?.fo??"—"}</strong></div></div>
    <small>NIFTY 500 list · {c?.membership||"Unverified"}　 F&O list · {c?.fo_date||"Unverified"}</small>
    <small>Oldest source bar · {stamp(c?.as_of)} {c?.missing_symbols?.length ? " · Missing "+c.missing_symbols.join(", ") : ""}</small>
    {poll.error && <p role="alert">Refresh failed. Showing the last snapshot.</p>}
    {!!d.errors?.length && <details className="in-warn"><summary>{d.errors.length} data warnings · coverage may be incomplete</summary>{[...new Set(d.errors)].map(e=><p key={e}>{e}</p>)}</details>}
    <nav aria-label="Indian research views">{sections.map((t,i)=><button className={"chip "+(i===tab?"on":"")} key={t} aria-pressed={i===tab} onClick={()=>setTab(i)}>{t}</button>)}</nav>
    {tab===0 && <Card title={d.morning?.length?"Morning shortlist":"Latest watchlist"} sub="Ranked on relative momentum, volume and volatility. Wait for intraday confirmation."><Ideas rows={d.morning?.length?d.morning:d.picks||[]}/></Card>}
    <div hidden={tab!==2}><OptionDesk /></div>
    {(tab===1||tab===3) && <Card title={sections[tab]} sub="Paper only until fresh executable quotes and independent evidence pass all checks."><Ideas rows={rows}/></Card>}
    {(tab===2 || tab===3) && !!d.comparison?.options?.length && <Card title="Exchange and TradingView checks" sub={"Report generated "+stamp(d.comparison.finished)+" · Saved snapshots only"}>
      <p>Last trades are reference premiums. Bid and ask require an order book. Greek estimates can differ with the underlying price, volatility and valuation time.</p>
      {d.comparison.options.map(o=><details key={o.symbol} open={o.symbol==="SENSEX"}>
        <summary>{o.symbol} · {o.expiry||o.error} · {o.book?.two_sided??"—"} two-sided contracts</summary>
        <small>{o.note}</small>
        <div className="in-scroll"><table><thead><tr>{["Strike / side","Alignment","Last trade","Bid","Ask","IV %","Delta","Gamma","Theta","Vega"].map(h=><th key={h}>{h}</th>)}</tr></thead>
        <tbody>{o.contracts.map(c=><tr key={c.key}><td>{c.key}</td><td>{c.status}</td><td>{money(c.last_trade)}</td>
          {["bid","ask","iv","delta","gamma","theta","vega"].map(k=><td key={k}>{fmt(c.values?.[k]?.hm,k==="gamma"?7:k==="delta"?4:2)} / {fmt(c.values?.[k]?.tv,k==="gamma"?7:k==="delta"?4:2)}</td>)}</tr>)}</tbody></table></div>
        <small>Each pair shows HM / TradingView. Last trade comes from the exchange.</small>
      </details>)}
    </Card>}
    {tab===4 && <Card title="Market catalysts" sub="Headline assessments are context only. Times shown in IST.">
      {!!d.flows?.length && <details><summary>Institutional flows · ₹ crore</summary>{d.flows.map((f,i)=><p key={i}>{f.date} · {f.category} · {fmt(f.net_cr)}</p>)}</details>}
      {!d.news?.length && <Empty title="No verified headlines available"/>}
      {d.news?.map(n=><article key={n.id}><small>{n.symbol} · {n.source} · {stamp(n.published)}</small>
        <p>{n.link?<a href={n.link} target="_blank" rel="noreferrer">{n.title}</a>:n.title}</p>
        <small>Received {stamp(n.received)} · {n.direction?"Gemini · "+n.direction+" · "+n.horizon+" · “"+n.evidence+"”":"AI assessment unavailable"}</small></article>)}
    </Card>}
    {tab===5 && <Card title="Strategy comparisons" sub={test?.note||"Waiting for the first replay"}>
      <p>{stamp(test?.as_of)} · {Object.keys(test?.bars||{}).length} stocks · R is planned risk per idea</p>
      <div className="in-scroll"><table><thead><tr>{["Rule","Exit","Ideas","Win rate","Net R","Stressed R"].map(k=><th key={k}>{k}</th>)}</tr></thead>
      <tbody>{test?.results?.map(r=><tr key={r.rule+r.horizon}><td>{r.rule}</td><td>{r.horizon}</td><td>{r.n}</td><td>{fmt(r.hit*100,1)}%</td><td>{fmt(r.net_r)}</td><td>{fmt(r.stress_r)}</td></tr>)}</tbody></table></div>
      <h3>Probability error · lower is better</h3>
      {Object.entries(test?.models||{}).map(([h,models])=>models.map(m=><p key={h+m.name}>{h} · {m.name} · {fmt(m.brier,5)} vs baseline {fmt(m.baseline,5)} · {m.n} outcomes</p>))}
      <h3>News comparison · paper only</h3>
      {p?.news_test?.n ? <p>{p.news_test.n} matched outcomes · Probability error with news {fmt(p.news_test.news,5)} vs price only {fmt(p.news_test.base,5)}</p>:<p>Waiting for closed ideas with a timestamped company headline.</p>}
      <h3>Qualification checks</h3>
      {!Object.keys(p?.versions||{}).length && <p>Awaiting closed paper ideas with fresh quotes.</p>}
      {Object.entries(p?.versions||{}).map(([key,v])=><article key={key}>{key} · {v.qualified?"Qualified":v.reasons.join(" · ")}<p>Forward drawdown {fmt(v.forward?.drawdown)}R · Net {fmt(v.forward?.net_r)}R</p></article>)}
    </Card>}
    {tab===6 && <Card title="Paper performance" sub="Simulated fills only. Confirmed ideas are a subset of the total.">
      <h3>Delayed watchlist · excluded from qualification</h3>
      <p>30-minute snapshots · one share each · {d.delayed_paper?.closed||0} closed · {money(d.delayed_paper?.net)} · {d.delayed_paper?.pending||0} pending</p>
      <h3>Fresh quotes</h3>
      <p>Closed {p?.counts.closed||0} · Net {money(p?.closed_net)} · Confirmed subset {money(p?.confirmed_net)}</p>
      <p>Pending or open {p?.active||0} · Unfilled {p?.counts.unfilled||0} · Missing exits {p?.counts.gap||0}</p>
      {Object.entries(p?.losses||{}).map(([cause,row])=><p key={cause}>{cause} · {row.n} losses · {money(row.net)}</p>)}
      {d.marks?.map((m,i)=><p key={i}>{m.symbol} · Floating {money(m.net)} · {stamp(m.ts)}</p>)}
      {p?.recent?.map((r,i)=><article key={i}>{r.symbol} · {r.rule} · {r.status} · {r.reason} · {money(r.net)} ({fmt(r.r)}R)<br/><small>{stamp(r.end)}</small></article>)}
    </Card>}
  </section>;
}
