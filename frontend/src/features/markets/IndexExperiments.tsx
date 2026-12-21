import { useState } from "react";

const names = {trend:"Trend acceleration", reclaim:"Pullback recovery", regime:"Regime switch"};
const exits = {book:"First target", trail:"Trailing stop", adaptive:"Adaptive"};
type Run = {
  rule:keyof typeof names; minutes:number; exit:keyof typeof exits;
  sessions:number; recent:number; closed:number; wins:number; gaps:number;
  net:number; stress:number; fees:number; drawdown:number; correct:number;
  misses:number; conflicts:number; status:string; contract?:string;
  sides:Record<string,{n:number;wins:number;net:number}>;
};
export type Study = {at:number|null; runs:Run[]};
const cash = (v:number) => v.toLocaleString("en-IN",{style:"currency",currency:"INR",maximumFractionDigits:2});
const percent = (n:number,total:number) => total ? (100*n/total).toFixed(1)+"%" : "—";

export function IndexExperiments({study}:{study:Study}) {
  const [minutes,setMinutes] = useState(15);
  const [exit,setExit] = useState("adaptive");
  const rows = study.runs.filter(r=>r.minutes===minutes && r.exit===exit);
  return <section className="odstudy">
    <h4>Forward tests · Paper only</h4>
    <p>{study.runs.length} independent comparisons · ₹3,00,000 each · One lot at a time. Results overlap and cannot be added.</p>
    <div className="odbar">
      <label>Timeframe <select value={minutes} onChange={e=>setMinutes(Number(e.target.value))}>
        {[5,15,30].map(m=><option key={m} value={m}>{m} min</option>)}
      </select></label>
      <label>Exit <select value={exit} onChange={e=>setExit(e.target.value)}>
        {Object.entries(exits).map(([id,title])=><option key={id} value={id}>{title}</option>)}
      </select></label>
      <small>{study.at ? "Last evaluation "+new Date(study.at*1000).toLocaleString("en-IN",{timeZone:"Asia/Kolkata"})+" IST" : "Waiting for fresh index signals"}</small>
    </div>
    <div className="odstudygrid">{rows.map(r=><article key={r.rule+minutes+exit}>
      <strong>{names[r.rule]}</strong>
      <p>{r.status}</p>
      <small>Sessions {r.sessions}/30 · Verified {r.recent}/60</small>
      <progress aria-label={names[r.rule]+" evidence"} value={Math.min(1,r.sessions/30,r.recent/60)} max={1}/>
      <p>{r.closed} closed · {r.gaps} unverified</p>
      <div className="odmetric"><span>Net after costs</span><b>{r.closed?cash(r.net):"—"}</b></div>
      <div className="odmetric"><span>Extra slippage</span><b>{r.closed?cash(r.stress):"—"}</b></div>
      <div className="odmetric"><span>Max drawdown</span><b>{r.closed?cash(r.drawdown):"—"}</b></div>
      <div className="odmetric"><span>Win rate</span><b>{percent(r.wins,r.closed)}</b></div>
      <div className="odmetric"><span>Direction correct</span><b>{percent(r.correct,r.closed)}</b></div>
      {r.contract && <p>Tracking paper case · {r.contract}</p>}
      <details><summary>CE / PE breakdown</summary>
        {["NIFTY CE","NIFTY PE","SENSEX CE","SENSEX PE"].map(side=>{
          const v=r.sides[side];
          return <p key={side}>{side} · {v ? v.wins+"/"+v.n+" won · "+cash(v.net) : "No verified exits"}</p>;
        })}
        <p>Fees included {cash(r.fees)} · {r.misses} missed · {r.conflicts} conflicting batches</p>
      </details>
    </article>)}</div>
    <details><summary>What counts as consistent?</summary>
      <p>Trend requires accelerating confirmation. Recovery looks for renewed buying near a recent boundary. Regime switch chooses between them and skips high volatility.</p>
      <p>Review requires 60 verified trades across the latest 30 active sessions with no missing outcomes, positive overall net and stressed returns, and positive stressed returns in each ten-session block. Review never authorises a buy.</p>
      <p>Extra slippage deducts another fill spread and 0.1% of exit value. Totals cover verified trades since launch. Missing paths stop new allocations for the day in that simulation.</p>
    </details>
  </section>;
}
