import { useEffect, useRef, useState } from "react";
import { api } from "../../lib/api";
import { usePoll } from "../../lib/hooks";
import { Card } from "../../components/ui";
import "./option-desk.css";
import { IndexChart } from "./IndexChart";
import { IndexExperiments, type Study } from "./IndexExperiments";

type Settings = {
  capital: number;
  risk: number;
  daily: number;
  symbols: string;
  style: string;
  horizon: string;
  watch: boolean;
  telegram: boolean;
  sound: boolean;
  desktop: boolean;
};
type Signal = {
  id: string;
  expires: number;
  k: string;
  entry: number;
  stop: number;
  targets: number[];
  prob: Record<string, number>;
  methods?: Record<string, string>;
  counts: Record<string, number>;
  style: string;
  horizon: string;
  regime: string;
  stream: string;
  policy: string;
  valid_until: number;
  available: boolean;
  role: string;
  lots: number;
  lot: number;
  risk: number;
  source: string;
  ts: number;
  start: number;
  x: Record<string, number>;
  boundary: number;
  expected: number | null;
  reasons: string[];
  comparable: number;
  important: string[];
  state: string;
  side: string;
  buy: boolean;
};
type Trade = {
  id: string;
  k: string;
  price: number;
  qty: number;
  status: string;
  risk: number;
  floating?: number;
  pnl?: number;
  trailing?: number;
  mark_at?: number;
};
type Event = {
  seq: number;
  event: string;
  k: string;
  ts: number;
  level?: number;
  price?: number;
  entry: number;
  targets: number[];
  stop: number;
};
type Summary = {
  n: number;
  net: number;
  drawdown: number;
  selected: number;
  scores: Record<
    string,
    { n: number; observed: number; predicted: number; brier: number }
  >;
};
type IndexQuote = { ts: number; spot_ts: number; strike: number; expiry: string; ask: number; bid: number };
type Desk = {
  index_wait?: string;
  index_paper?: {capital:number; risk:number; daily:number; closed:number; wins:number; net:number; gaps:number; current?:string};
  index_experiments?: Study;
  index_feed?: { at?: number; status?: string; books?: Record<string, Partial<Record<"CE" | "PE", IndexQuote>>> };
  cards: Signal[];
  settings: Settings;
  events: Event[];
  usage: number[];
  telegram: string;
  trades: Trade[];
  counts: Record<string, number>;
  performance: Record<string, Summary>;
  forecasts: Record<
    string,
    { n: number; direction: number; premium: number; scores: Summary["scores"] }
  >;
  accounts: Record<
    string,
    { at: number; ok: boolean; positions?: { symbol: string; qty: number }[] }
  >;
  fills: {
    linked?: string;
    id: string;
    symbol: string;
    price: number;
    qty: number;
    side: string;
    broker: string;
  }[];
  health: {
    at: number;
    scanned: number;
    universe: number;
    fresh: number;
    books: number;
    session: string;
    symbol: string;
    last_error: string;
    sources?: Record<string, string>;
  };
};
const money = (n?: number | null) =>
  n == null
    ? "—"
    : "₹" + n.toLocaleString("en-IN", { maximumFractionDigits: 2 });
const pct = (p?: number) =>
  p == null ? "Collecting" : (100 * p).toFixed(1) + "%";
const stamp = (t?: number) =>
  t
    ? new Date(t * 1000).toLocaleTimeString("en-IN", {
        timeZone: "Asia/Kolkata",
        hour12: false,
      })
    : "—";
const labels: Record<string, string> = {
  direction: "Direction",
  premium: "Premium rises",
  tp1: "TP1 before stop",
  tp2: "TP2 before stop",
  tp3: "TP3 before stop",
  stop: "Stop hit",
  profit: "Profit after costs",
};
const tabs = ["Live", "Research", "My trades", "Performance"];
const path = "/api/markets/option-desk";
const isIndex = (r: Pick<Signal,"k">) => /^(NSE:NIFTY|BSE:SENSEX):/.test(r.k);

export function indexDecision<T extends Pick<Signal,"k"|"side"|"stream"|"state"|"expires"|"available"|"valid_until"|"lots"|"style"|"x"|"regime">>(cards: T[], now: number) {
  const active = cards.filter(r => isIndex(r) && r.stream === "live" &&
    r.expires > now && (r.state === "open" || r.state === "pending") && !("net" in r));
  const conflict = new Set(active.map(r => r.side)).size > 1;
  const winner = !conflict && active.find(r => r.available && r.valid_until > now &&
    r.lots > 0 && r.style === "confirmed" && r.x.volume > 0 && r.x.pressure > 0 &&
    r.regime === (r.side === "CE" ? "up" : "down"));
  return {conflict, winner};
}
type Book = { bid: number; ask: number } | null;
type Chain = {
  symbol: string;
  expiry: string;
  spot: number;
  rows: { strike: number; call: Book; put: Book }[];
  prov: { as_of?: number };
  published_at?: number | null;
};

export function chainTime(chain: Chain, now: number) {
  const ts = chain.prov.as_of;
  const published = chain.published_at;
  if (ts && ts > 0 && ts <= now)
    return new Date(ts * 1000).toLocaleString("en-IN", {timeZone:"Asia/Kolkata"}) + " IST";
  if (chain.symbol === "SENSEX" && published && published > 0 && published <= now)
    return "BSE published " + new Date(published * 1000).toLocaleString("en-IN", {
      timeZone:"Asia/Kolkata", day:"numeric", month:"short", year:"numeric",
      hour:"2-digit", minute:"2-digit", hour12:false,
    }) + " IST · Contract time unverified";
  return "Quote time unavailable";
}

export function nearestStrike(chain: Chain | undefined, symbol: string) {
  if (!chain || chain.symbol !== symbol || !(chain.spot > 0)) return;
  const distance = (strike: number) => Math.abs(strike - chain.spot);
  return chain.rows.filter(r => r.strike > 0)
    .sort((a, b) => distance(a.strike) - distance(b.strike))[0];
}

export function freshIndexQuote(q: IndexQuote | undefined, now: number) {
  return q && [q.ts,q.spot_ts].every(t => t <= now && now-t <= 10)
    && Math.abs(q.ts-q.spot_ts) <= 5 && q.ask > q.bid && q.bid > 0 ? q : undefined;
}

function IndexWatch({ symbol, cards, live, now, research, feed, open }: {
  open:(symbol:string, contract:string)=>void;
  symbol: "NIFTY" | "SENSEX"; cards: Signal[]; live: Signal[];
  now: number; research: boolean;
  feed?: Desk["index_feed"];
}) {
  const { data, error } = usePoll<Chain>("/api/markets/chain?symbol=" + symbol, 30000);
  const atm = nearestStrike(error ? undefined : data, symbol);
  const venue = symbol === "NIFTY" ? "NSE" : "BSE";
  return <article>
    <header>
      <strong>{symbol === "NIFTY" ? "NIFTY 50" : "SENSEX"}</strong>
      <button className="chip" onClick={()=>open(symbol,"")}>Spot chart</button>
      <small>{venue} · {feed?.status && feed.at && now-feed.at < 30 ? "Upstox · " + feed.status : "Exchange reference"}</small>
    </header>
    {(["CE", "PE"] as const).map(side => {
      const matches = (r: Signal) => r.k.startsWith(venue + ":" + symbol + ":") && r.side === side;
      const buy = live.find(matches);
      const signal = buy || (research ? cards.find(r => matches(r) &&
        r.expires > now && (r.state === "pending" || r.state === "open")) : undefined);
      const book = side === "CE" ? atm?.call : atm?.put;
      const quote = freshIndexQuote(feed?.books?.[symbol]?.[side], now);
      const price = book && book.bid > 0 && book.ask > book.bid ? book.ask : null;
      const parts = signal?.k.split(":");
      return <div className="odindexrow" key={side}>
        <strong>{side} · {parts?.[3] ?? quote?.strike ?? atm?.strike ?? "—"}</strong>
        <button className="chip" onClick={()=>open(symbol,signal?.k || (quote ? [venue,symbol,quote.expiry,quote.strike,side].join(":") : ""))}>{side} chart</button>
        {signal ? <>
          <span>{buy ? "BUY" : "Paper only"} · {signal.style} · {parts?.[2]}</span>
          <small>Entry {money(signal.entry)} · SL {money(signal.stop)} · TP {signal.targets.map(money).join(" / ")}</small>
        </> : quote ? <>
          <span>Ask {money(quote.ask)} · No entry</span>
          <small>{quote.expiry} · Bid {money(quote.bid)} · Upstox {stamp(quote.ts)} IST</small>
        </> : <span>{price ? data?.expiry + " · Reference ask " + money(price) : "No reliable ask"} · No entry</span>}
      </div>;
    })}
    {atm && data && <small>Chain reference only · {chainTime(data, now)}</small>}
  </article>;
}

export function OptionDesk() {
  const [chart,setChart] = useState<{symbol:string;contract:string} | null>(null);
  const { data: d, error, reload } = usePoll<Desk>(path, 2000, true);
  const [stream, setStream] = useState("delayed");
  const [view, setView] = useState(0),
    [notice, setNotice] = useState(""),
    [now, setNow] = useState(Date.now() / 1000);
  const last = useRef<number | null>(null);
  useEffect(() => {
    const timer = setInterval(() => setNow(Date.now() / 1000), 1000);
    return () => clearInterval(timer);
  }, []);
  useEffect(() => {
    if (!d) return;
    const decision = indexDecision(d.cards, Date.now()/1000);
    const events = d.events.filter(
      (e) =>
        e.seq > (last.current ?? Infinity) &&
        Date.now() / 1000 - e.ts < 30 &&
        (e.event !== "BUY" ||
          d.cards.some(
            (r) =>
              r.available && r.k === e.k && r.valid_until > Date.now() / 1000 &&
              (!isIndex(r) || decision.winner === r),
          )),
    );
    last.current = Math.max(last.current || 0, ...d.events.map((e) => e.seq));
    for (const e of events.slice(0, 3)) {
      if (
        d.settings.desktop &&
        "Notification" in window &&
        Notification.permission === "granted"
      )
        new Notification("HM · " + e.event, {
          body: e.k + " · check current quote in HM",
          tag: String(e.seq),
        });
    }
    if (events.length && d.settings.sound && window.AudioContext) {
      const ctx = new AudioContext(),
        tone = ctx.createOscillator(),
        gain = ctx.createGain();
      gain.gain.value = 0.045;
      tone.connect(gain).connect(ctx.destination);
      tone.start();
      tone.stop(ctx.currentTime + 0.18);
      tone.onended = () => void ctx.close();
    }
  }, [d]);
  async function send(body: object) {
    try {
      await api.post("/api/action/option-desk", body);
      setNotice("Saved locally. No order sent.");
      reload();
    } catch (e) {
      setNotice(String(e));
    }
  }
  if (!d?.cards)
    return (
      <Card title="CE & PE · Early signals" sub="Manual execution only">
        {(error || d) &&
        ["127.0.0.1", "localhost"].includes(location.hostname) &&
        location.port !== "8512" ? (
          <p>
            This HM process has no active options journal.{" "}
            <a href="http://127.0.0.1:8512/?view=options">
              Open the standalone options desk
            </a>
          </p>
        ) : (
          <p>{error || "Connecting to the options journal…"}</p>
        )}
      </Card>
    );
  const decision = indexDecision(d.cards, now);
  const live = d.cards.filter(
    (r) => r.available && r.valid_until > now && !error && (!isIndex(r) || r === decision.winner),
  );
  const settings = d.settings,
    h = d.health;
  const cards =
    view === 0
      ? live
      : d.cards.filter((r) => !live.includes(r) && r.stream === stream);
  const track = (id: string, action: string) => {
    const price =
      action === "skipped" ? null : prompt("Actual fill premium per unit (₹)");
    if (action !== "skipped" && !price) return;
    const qty =
      action === "entered"
        ? prompt("Filled quantity in units, including all lots")
        : null;
    if (action === "entered" && !qty) return;
    void send({ id, action, price, qty });
  };
  return (
    <section className="opdesk">
      <Card
        title="CE & PE · Early signals"
        sub="Manual execution only · Prices per unit · Times in IST"
      >
        <div className="odbar">
          <strong>
            {error || !h.at || now - h.at > 90
              ? "Recorder unavailable"
              : h.session}
          </strong>
          {h.session==="Open" && <>
            <span>{h.scanned || 0} / {h.universe || 0} scanned</span>
            <span>{h.symbol} · {h.fresh || 0} fresh books</span>
          </>}
          <span>Last scan {stamp(h.at)}</span>
          <span>Telegram · {d.telegram}</span>
        </div>
        {h.last_error && (
          <p role="status">Last observation missed · {h.last_error}</p>
        )}
        <details>
          <summary>Capital, alerts and connections</summary>
          <form
            onSubmit={(e) => {
              e.preventDefault();
              const form = new FormData(e.currentTarget);
              const body: Record<string, unknown> = { action: "settings" };
              form.forEach((v, k) => (body[k] = v === "on" ? true : v));
              if (body.desktop && "Notification" in window)
                void Notification.requestPermission();
              void send(body);
            }}
          >
            {(["capital", "risk", "daily"] as const).map((k, i) => (
              <label key={k}>
                {["Capital ₹", "Risk per trade ₹", "Daily limit ₹"][i]}
                <input
                  required
                  type="number"
                  min="1"
                  step="0.01"
                  name={k}
                  defaultValue={settings[k]}
                />
              </label>
            ))}
            <label>
              Symbols
              <input
                name="symbols"
                placeholder="All or NIFTY, SENSEX"
                defaultValue={settings.symbols}
              />
            </label>
            <label>
              Style
              <select name="style" defaultValue={settings.style}>
                <option value="">All entries</option>
                <option>aggressive</option>
                <option>confirmed</option>
              </select>
            </label>
            <label>
              Horizon
              <select name="horizon" defaultValue={settings.horizon}>
                <option value="">All horizons</option>
                {[5, 15, 30, 60, 180, "close"].map((k) => (
                  <option key={k}>{k}</option>
                ))}
              </select>
            </label>
            {(["sound", "desktop", "telegram", "watch"] as const).map((k) => (
              <label key={k}>
                <input type="checkbox" name={k} defaultChecked={settings[k]} />{" "}
                {k === "watch" ? "Research watches" : k}
              </label>
            ))}
            <button className="chip on">Save preferences</button>
          </form>
          {Object.entries(d.accounts).map(([name, a]) => (
            <p key={name}>
              {name} · {h.sources?.[name] || "No quote check"} ·{" "}
              {a.ok ? "Read-only sync" : "Manual tracking"} · {stamp(a.at)}
            </p>
          ))}
        </details>
        <nav>
          {tabs.map((t, i) => (
            <button
              key={t}
              className={"chip " + (view === i ? "on" : "")}
              onClick={() => setView(i)}
            >
              {t}
              {i === 0 ? " (" + live.length + ")" : ""}
            </button>
          ))}
        </nav>
        <p role="status">{notice}</p>
        {view < 2 && d.index_experiments && <button className="chip" onClick={()=>setView(3)}>
          Compare {d.index_experiments.runs.length} paper strategies
        </button>}
        {view < 2 && <div className="odempty">
          <strong>{!error && decision.winner
            ? "Index BUY · " + decision.winner.k
            : "Index decision · WAIT"}</strong>
          <p>{error ? "Feed unavailable" : decision.conflict
            ? "CE and PE disagree. Skip both."
            : decision.winner ? "One confirmed direction passed the entry checks."
            : d.index_wait || "No confirmed index entry within your limits."}</p>
          <small>Personal capital {money(settings.capital)} · Risk {money(settings.risk)} · Daily loss limit {money(settings.daily)}</small>
        </div>}
        {view < 2 && <div className="odindices">
          {(["NIFTY", "SENSEX"] as const).map(symbol =>
            <IndexWatch key={symbol} symbol={symbol} cards={cards} live={view === 0 ? live : []}
              open={(symbol,contract)=>setChart({symbol,contract})}
              now={now} feed={error || h.session !== "Open" ? undefined : d.index_feed}
              research={view === 1 && !error} />)}
        </div>}
        {view < 2 && chart && <div>
          <button className="chip" onClick={()=>setChart(null)}>Close chart</button>
          <IndexChart key={chart.symbol+chart.contract} symbol={chart.symbol} initial={chart.contract}
            plan={live.find(r=>isIndex(r) && r.k.split(":")[1]===chart.symbol)}
            reason={decision.conflict ? "CE and PE disagree. Wait." : d.index_wait}
            watch={d.cards.find(r=>r.k.split(":")[1]===chart.symbol && r.stream==="live" && r.expires>now &&
              r.state==="pending" && !decision.conflict && !error)} />
        </div>}
        {view === 0 && !live.length && (
          <div className="odempty">
            <strong>No qualified buy right now</strong>
            <p>
              {!settings.capital ? "Set your capital and risk limits. " : ""}
              {h.session === "Closed" ? "Market closed. " : ""}Fresh quotes,
              available risk and validated results are required. Research
              candidates stay separate.
            </p>
            <button className="chip" onClick={() => setView(1)}>
              Review paper signals
            </button>
          </div>
        )}
        {view === 1 && (
          <div className="odbar">
            Paper comparisons only · CE and PE may overlap. Follow the Live decision for entries.
            {["live", "delayed"].map((s) => (
              <button
                key={s}
                className={"chip " + (s === stream ? "on" : "")}
                onClick={() => setStream(s)}
              >
                {s === "live" ? "Live observations" : "Delayed observations"}
              </button>
            ))}
            {!cards.length && (
              <small>Waiting for qualifying observations in this stream.</small>
            )}
          </div>
        )}
        {view < 2 && (
          <div className="in-grid">
            {cards.slice(0, 48).map((r) => (
              <article key={r.id}>
                <header>
                  <strong>{r.k}</strong>
                  <span>{view ? "Research · " + r.stream : "BUY"}</span>
                </header>
                <p>
                  {r.style} ·{" "}
                  {r.horizon === "close" ? "To close" : r.horizon + " min"} ·{" "}
                  {r.regime} · {r.policy} · {r.role}
                </p>
                <small>
                  {r.source} · {r.source.endsWith("/publication") ? "Published " : ""}{stamp(r.ts)} · issued {stamp(r.start)} ·{" "}
                  {r.state}
                </small>
                <dl>
                  <dt>Entry / SL</dt>
                  <dd>
                    {money(r.entry)} / {money(r.stop)}
                  </dd>
                  <dt>Targets</dt>
                  <dd>{r.targets.map(money).join(" · ")}</dd>
                  <dt>Direction · {r.side}</dt>
                  <dd>{pct(r.prob.direction)} · {r.methods?.direction || "Insufficient history"}</dd>
                  <dt>Profit after fees</dt>
                  <dd>{pct(r.prob.profit)} · {r.methods?.profit || "Insufficient history"}</dd>
                  <dt>Expected per lot</dt>
                  <dd>{money(r.expected)}</dd>
                  <dt>Planned risk / lot incl. buffer</dt>
                  <dd>{money(r.risk + r.entry * .012 * r.lot)}
                    {settings.risk && r.risk + r.entry * .012 * r.lot > settings.risk
                      ? " · Above personal limit" : ""}</dd>
                  <dt>{view ? "Personal lot capacity" : "Suggested lots"}</dt>
                  <dd>
                    {!settings.capital
                      ? "Capital unset"
                      : r.lots || "Outside budget"}
                  </dd>
                  <dt>Premium per lot</dt>
                  <dd>{money(r.entry * r.lot)}</dd>
                </dl>
                <details>
                  <summary>Evidence and reliability</summary>
                  <p>
                    Trend {r.x.trend.toFixed(2)} · bid/ask imbalance{" "}
                    {r.x.pressure.toFixed(2)} · spread {pct(r.x.spread)} ·
                    forecast move {pct(r.x.volatility)}
                  </p>
                  <p>
                    {r.x.pressure < 0
                      ? "Ask depth exceeds bid depth. "
                      : "Bid depth supports demand. "}
                    Watch the {r.boundary.toFixed(2)} boundary. The forecast
                    expires if the premium breaches the stop.
                  </p>
                  {Object.entries(labels).map(([k, label]) => (
                    <p key={k}>
                      {label} · {pct(r.prob[k])} · {r.counts[k]} observations · {r.methods?.[k] || "Collecting"}
                    </p>
                  ))}
                  <p>
                    Volatility regime probability {pct(r.x.high_vol)} ·
                    direction-adjusted FII futures balance{" "}
                    {pct(r.x.positioning)}
                  </p>
                  <p>
                    {r.comparable} similar outcomes ·{" "}
                    {r.important.join(", ") || "Collecting model evidence"}
                  </p>
                  <p>{r.reasons.join(" · ")}</p>
                </details>
                {!view && (
                  <>
                    <small>Recheck by {stamp(r.valid_until)}</small>
                    <button
                      className="chip"
                      onClick={() => track(r.id, "entered")}
                    >
                      Entered
                    </button>
                    <button
                      className="chip"
                      onClick={() => track(r.id, "skipped")}
                    >
                      Skipped
                    </button>
                  </>
                )}
              </article>
            ))}
          </div>
        )}
        {view === 2 && (
          <>
            <p>
              Open risk {money(d.usage[0])} · Premium {money(d.usage[1])} ·
              Losses today {money(d.usage[2])}
            </p>
            {d.trades.map((t) => (
              <p key={t.id}>
                {t.k} · {t.status} · {t.qty} units at {money(t.price)} ·{" "}
                {money(t.pnl ?? t.floating)}{" "}
                {t.status === "entered" && (
                  <>
                    {" "}
                    · Stop {money(t.trailing)} ·{" "}
                    {now - (t.mark_at || 0) > 10 ? "Stale" : stamp(t.mark_at)}{" "}
                    <button
                      className="chip"
                      onClick={() => track(t.id, "exited")}
                    >
                      Exited
                    </button>
                  </>
                )}
              </p>
            ))}
            <h4>Broker records · verify unmatched fills</h4>
            {Object.entries(d.accounts).map(([name, a]) => (
              <p key={name}>
                {name} · {a.ok ? "Synced" : "Unverified"} ·{" "}
                {a.positions?.map((p) => p.symbol + " × " + p.qty).join(", ") ||
                  "No positions reported"}
              </p>
            ))}
            {d.fills.map((f) => (
              <p key={f.id}>
                {f.broker} · {f.symbol} · {f.side} {f.qty} at {money(f.price)}
                {f.linked ? " · matched" : " · review"}
              </p>
            ))}
          </>
        )}
        {view === 3 && (
          <>
            {d.index_experiments && <IndexExperiments study={d.index_experiments}/>}
            <p>
              Paper cases ·{" "}
              {Object.entries(d.counts)
                .map(([k, n]) => k + " " + n)
                .join(" · ") || "Collecting quotes"}
            </p>
            <p>
              24 entry combinations × 3 exit methods, plus 4 single-lot
              comparisons. Overlapping trials cannot be added together.
            </p>
            <h4>Forecast observations · including unfilled ideas</h4>
            {Object.entries(d.forecasts || {}).map(([k, v]) => (
              <details key={k}>
                <summary>
                  {k} · {v.n} observed
                </summary>
                <p>
                  Direction matched {pct(v.direction)} · premium increased{" "}
                  {pct(v.premium)}
                </p>
                {Object.entries(v.scores).map(([name, m]) => (
                  <p key={name}>
                    {name} · predicted {pct(m.predicted)} · observed{" "}
                    {pct(m.observed)} · scored {m.n}
                  </p>
                ))}
              </details>
            ))}
            {d.index_paper?.capital && <section>
              <h4>Index paper portfolio · {money(d.index_paper.capital)}</h4>
              <p>One lot at a time · Confirmed 15 min · Risk {money(d.index_paper.risk)} · Daily limit {money(d.index_paper.daily)}</p>
              <p>{d.index_paper.closed} closed · {d.index_paper.wins} wins · Net {money(d.index_paper.net)} · {d.index_paper.gaps} unverified</p>
              {d.index_paper.current && <p>Paper only · {d.index_paper.current}</p>}
            </section>}
            <h4>Individual paper experiments</h4>
            {!Object.keys(d.performance).length && (
              <p>
                No verified round trips yet. Missing quotes do not count as
                profits or losses.
              </p>
            )}
            {Object.entries(d.performance).map(([k, v]) => (
              <details key={k}>
                <summary>
                  {k} · {v.n} closed · {money(v.net)}
                </summary>
                <p>
                  Drawdown {money(v.drawdown)} · Selected {money(v.selected)}
                </p>
                {Object.entries(v.scores).map(([name, m]) => (
                  <p key={name}>
                    {name} · predicted {pct(m.predicted)} · observed{" "}
                    {pct(m.observed)} · Brier {m.brier.toFixed(3)} · n={m.n}
                  </p>
                ))}
              </details>
            ))}
          </>
        )}
        {d.events
          .filter((e) => e.event !== "BUY" || live.some((r) => r.k === e.k))
          .slice(0, 6)
          .map((e) => (
            <p key={e.seq}>
              {stamp(e.ts)} · {e.event} · {e.k} {money(e.level ?? e.price)}
            </p>
          ))}
      </Card>
    </section>
  );
}
