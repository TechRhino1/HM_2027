import { useState } from "react";
import { usePoll } from "../../lib/hooks";
import { useStore } from "../../state/store";
import { price, rMult, tone } from "../../lib/format";
import { Card } from "../../components/ui";

type Forecast = { train:number; test:number; win:number|null; target:number|null; reversal:number|null; remaining:number|null; minutes:number|null };
type Track = { ticket:number; symbol:string; trend:string; action:string; current:number; peak:number; worst:number; stop:number|null; complete:boolean; forecast?:Forecast };
type Exposure = { pct:number|null; unknown:number; unprotected:number; clusters:Record<string,number> };
type Row = { symbol:string; feed:string; status:string; gaps:number; closed:number; results:Record<string,number> };
type TrialStats = { n:number; days:number; net:number; stress:number; drawdown:number };
type Trial = { symbol:string; status:string; gaps:number; active:boolean; qualified:boolean; candidate:TrialStats; reference:TrialStats };
type Monitor = {
  momentum_trials?: { updated:number; min_n:number; min_days:number; rows:Trial[] };
  adaptive_paper?: { updated:number; stale:boolean; rows:Row[] };
  position_monitor?: { adaptive?: { portfolio?:Exposure; positions?:Track[] } };
};
const percent = (x:number|null) => x == null ? "—" : Math.round(x*100)+"%";
const labels:Record<string,string> = {
  baseline:"Original stop and target", be_half:"Break even at 0.5R", be_one:"Break even at 1R",
  lock_half:"Lock 0.2R at 0.5R", lock_one:"Lock 0.5R at 1R", cut_half:"Cut at −0.5R",
  staged:"Staged locks", structure:"Volatility trail", invalidation:"Failed setup", adaptive:"Adaptive"
};

export function AdaptivePanel() {
  const [mode,setMode] = useState("lock_half");
  const { data, error } = usePoll<Monitor>("/api/monitor",15000);
  const { risk, telemetry } = useStore();
  const paper = data?.adaptive_paper;
  const trials = data?.momentum_trials;
  const old = error || !trials || Date.now()/1000-trials.updated>30;
  const state = data?.position_monitor?.adaptive;
  const p = state?.portfolio;
  const rows = paper?.rows || [];
  const stale = error || !paper || paper.stale || Date.now()/1000-paper.updated>60;
  return <Card title="Adaptive trade management" sub="Paper comparisons only · 1R is the original stop distance">
    <div className="stack">
      {risk && <div>Daily loss {risk.daily_loss_pct?.toFixed(2)}% / {risk.max_daily_loss_pct}% · Consecutive losses {risk.consecutive_losses} · Risk {risk.portfolio_heat_zone}</div>}
      {p?.pct != null && <div>Estimated distance to stops {p.pct}% of equity · {p.unknown} unpriced · {p.unprotected} without stops
        <div className="muted">{Object.entries(p.clusters).map(([k,v])=>k+" "+v.toFixed(2)).join(" · ")} USD estimate before gaps</div>
      </div>}
      {state?.positions?.filter(t=>telemetry?.positions?.some(x=>x.ticket===t.ticket)).map(t=>{
        const fresh = !stale && rows.some(x=>x.symbol===t.symbol && x.feed==="fresh");
        const ready = fresh && t.complete;
        return <details key={t.ticket}><summary><b>{t.symbol} #{t.ticket}</b> · {rMult(t.current)} · {ready?t.trend+" · Paper: "+t.action:fresh?"Incomplete path":"Closed or stale · last quote"}</summary>
          <p>Observed peak {rMult(t.peak)} · Worst {rMult(t.worst)} · {ready?"Paper stop "+price(t.stop):"Assessment withheld"}</p>
          {ready && t.forecast ? <div>Historical estimates from {t.forecast.train} training and {t.forecast.test} later observations
            <p>{t.current<0?"Recover to profitable close":"Profitable close"} {percent(t.forecast.win)} · Hit target {percent(t.forecast.target)} · Finish below current R {percent(t.forecast.reversal)}</p>
            <div>Expected change {t.forecast.remaining==null?"—":rMult(t.forecast.remaining)} · Median minutes left {t.forecast.minutes??"—"}</div>
          </div>:<span className="muted">Insufficient matching evidence for a forecast.</span>}
        </details>;})}
      <strong>Gold and Bitcoin · H1 forward tests</strong>
      {old && <div className="down">Momentum observer stale or unavailable. No new qualification.</div>}
      {trials && <>
        <div className="muted">Each version needs at least {trials.min_n} closes across {trials.min_days} active days, plus cost, consistency and drawdown checks. A qualifying rule applies to new demo positions only.</div>
        <div className="table-wrap"><table className="table">
          <thead><tr>{["Symbol","Candidate","Closes / days","Net","Stressed","Reference stressed","Max drawdown","Gaps"].map(k=><th key={k}>{k}</th>)}</tr></thead>
          <tbody>{trials.rows.map(t=><tr key={t.symbol}>
            <td>{t.symbol}<div className="muted">{old?"stale":t.status}</div></td>
            <td>{old?"—":t.qualified?"Qualified":"Testing"}{!old && t.active?" · paper open":""}</td>
            <td>{t.candidate.n} / {t.candidate.days}</td>
            <td>{t.candidate.n?rMult(t.candidate.net):"—"}</td>
            <td>{t.candidate.n?rMult(t.candidate.stress):"—"}</td>
            <td>{t.reference.n?rMult(t.reference.stress):"—"}</td>
            <td>{t.candidate.n?rMult(-t.candidate.drawdown):"—"}</td><td>{t.gaps}</td>
          </tr>)}</tbody>
        </table></div>
      </>}
      <div className="row between wrap"><strong className={stale?"down":"muted"}>{stale?"Paper feed unavailable or stale":rows.filter(x=>x.feed==="fresh").length+" / "+rows.length+" fresh feeds"}</strong>
        <select className="select" aria-label="Compare paper exit" value={mode} onChange={e=>setMode(e.target.value)}>
          {Object.entries(labels).map(([k,v])=><option key={k} value={k}>{v}</option>)}
        </select>
      </div>
      <div className="muted">Independent M5 breakout probes. Results include a spread stress allowance. Changing this view never places orders.</div>
      {!!rows.length && <div className="table-wrap" style={{maxHeight:340}}><table className="table">
        <thead><tr>{["Symbol","Feed","Paper status","Closed","Gaps","Original","Selected"].map(k=><th key={k}>{k}</th>)}</tr></thead>
        <tbody>{rows.map(r=><tr key={r.symbol}><td>{r.symbol}</td><td>{stale?"stale":r.feed}</td><td>{r.status}</td><td>{r.closed}</td><td>{r.gaps}</td>
          <td>{r.closed?rMult(r.results.baseline):"—"}</td><td className={tone(r.results[mode])}>{r.closed?rMult(r.results[mode]):"—"}</td></tr>)}</tbody>
      </table></div>}
    </div>
  </Card>;
}
