"""Indian markets research worker. Separate storage and a snapshot-only HTTP reader."""
import json
import logging
import os
import sqlite3
import threading
import time
from contextlib import closing
from datetime import datetime
from pathlib import Path

from .data import feeds, nse, store, yahoo
from . import india_sources as sources, india_paper as paper, india_ideas as ideas
from .india_sources import attempt

log = logging.getLogger(__name__)
INDICES = ("NIFTY","BANKNIFTY","FINNIFTY","MIDCPNIFTY","SENSEX","NIFTYNXT50","BANKEX","NIFTYFPI")


def directory():
    from jarvis.config.paths import DATA_DIR
    return Path(DATA_DIR)/"india_lab"


def load(path):
    try:
        return json.loads(path.read_text(encoding="utf8"))
    except (OSError,ValueError):
        return {}


def publish(root, data):
    tmp = root/f"snapshot-{os.getpid()}.tmp"
    tmp.write_text(json.dumps(data,allow_nan=False),encoding="utf8")
    tmp.replace(root/"snapshot.json")


def dashboard(root=None, now=None):
    root = root or directory()
    now = now or time.time()
    state = load(root/"snapshot.json")
    state["replay"] = load(root/"latest.json")
    state["comparison"] = load(root/"verification"/"summary.json")
    state.update(load(root/"catalysts.json"))
    ts = state.get("updated")
    state["stale"] = bool(state.get("open") and (not ts or not 0 <= now-ts <= 120))
    if state["stale"]:
        state.update(open=False,session="Recorder stale",marks=[])
        state.setdefault("errors",[]).append("No recent recorder update. Confirmations paused.")
    coverage=state.get("coverage",{})
    source_time=coverage.get("as_of")
    state["prov"] = dict(source="HM India research · exchange and provider snapshots",
                         as_of=source_time,fetched_at=ts,kind="unavailable" if not source_time else
                         "stale" if state["stale"] or coverage.get("stale") else
                         "delayed" if coverage.get("delayed") else "close" if not state.get("open") else "live")
    if ts and paper.day(ts)!=paper.day(now):
        state["morning"]=[]
    for i in state.get("ideas",[]):
        if i["status"]=="Confirmed" and (not state.get("open") or now >= i["until"]
                or not 0 <= now-i["quote_ts"] <= (10 if i["option"] else 30)):
            i.update(status="Watchlist",reason="Refresh required")
    return state


def fno_cache():
    with closing(sqlite3.connect(Path(store._path()).resolve().as_uri()+"?mode=ro",uri=True)) as con:
        row = con.execute("SELECT payload FROM inst_fno_universe ORDER BY date DESC LIMIT 1").fetchone()
        return json.loads(row[0]) if row else {}


def free_book(sym):
    from urllib.parse import quote
    data,_ = nse.CLIENT.get_json("/api/quote-equity?symbol="+quote(sym,safe="")+"&section=trade_info",ttl=5)
    depth = data["marketDeptOrderBook"]
    bid,ask = depth["bid"][0],depth["ask"][0]
    ts = nse._ist_epoch(data["metadata"]["lastUpdateTime"],"%d-%b-%Y %H:%M:%S")
    return dict(bid=bid["price"],ask=ask["price"],bid_qty=bid["quantity"],ask_qty=ask["quantity"],
                ts=ts,kind="live")


def refresh_news(root,db,state,errors):
    items = sources.news([r["symbol"] for r in state["picks"]],errors)
    unread = []
    for i in items:
        prior = db.execute("SELECT payload FROM archive WHERE key=?",("news/"+i["id"],)).fetchone()
        if prior:
            i.update(json.loads(prior[0]))
        else:
            unread.append(i)
    labels = attempt(lambda:sources.annotate(unread),{},errors,"Gemini")
    for i in unread:
        i.update(labels.get(i["id"],{}))
        paper.archive(db,"news/"+i["id"],time.time(),i)
    state.update(news=items,news_at=time.time())
    state["flows"] = attempt(lambda:store.fii_dii_history(5),[],errors,"FII/DII")[:10]


def broad(root,db,state,errors,now):
    day = paper.day(now)
    cache = load(root/"membership.json")
    if cache.get("day")!=day and now-state.get("membership_try",0)>3600:
        state["membership_try"]=now
        symbols = attempt(sources.members,[],errors,"NIFTY 500")
        if symbols:
            cache = dict(day=day,symbols=symbols)
            (root/"membership.json").write_text(json.dumps(cache),encoding="utf8")
    fno = attempt(fno_cache,{},errors,"F&O membership")
    universe = {r["symbol"]:r for r in fno.get("rows",[]) if r["symbol"] not in INDICES}
    members = cache.get("symbols") or sources.universe.symbols("IN")
    if cache.get("day")!=day:
        errors.append("NIFTY 500 unavailable · cached or partial universe")
    symbols = sorted((set(members)|set(universe))-set(INDICES))
    paper.archive(db,"membership/v2/"+day,now,dict(symbols=symbols,fno=fno.get("date"),as_of=cache.get("day")))
    ranked, coverage = sources.screen(symbols,errors)
    if state.get("open"):
        state["delayed_paper"]=paper.delayed_research(db,ranked,time.time())
    coverage.update(membership=cache.get("day"),fo_date=fno.get("date"),fo=len(universe))
    state.update(coverage=coverage,picks=ranked[:10],broad_at=now)
    if not ranked:
        errors.append("No broad quotes · ranking withheld")
    state["fo_shortlist"] = [r["symbol"] for r in ranked if r["symbol"] in universe
                             and not universe[r["symbol"]].get("in_ban")
                             and not universe[r["symbol"]].get("next_results")][:10]
    clock=datetime.fromtimestamp(now,nse.IST)
    if 530<=clock.hour*60+clock.minute<555 and ranked:
        paper.archive(db,"morning/v2/"+day,now,state["picks"])
    prior = db.execute("SELECT payload FROM archive WHERE key=?",("morning/v2/"+day,)).fetchone()
    state["morning"] = json.loads(prior[0]) if prior else []


def _news_loop(root,stop):
    # The provider may wait for rate limits. Never block an open paper exit on an AI call.
    with closing(paper.connect(root)) as db:
        while not stop.is_set():
            try:
                tm=datetime.now(nse.IST)
                latest=load(root/"catalysts.json")
                state=load(root/"snapshot.json")
                if (tm.weekday()<5 and 530<=tm.hour*60+tm.minute<960 and state.get("picks")
                        and time.time()-latest.get("news_at",0)>=900):
                    errors=[]
                    refresh_news(root,db,state,errors)
                    db.commit()
                    report={k:state[k] for k in ("news","news_at","flows")}
                    report["news_errors"]=errors
                    tmp=root/"catalysts.tmp"
                    tmp.write_text(json.dumps(report,allow_nan=False),encoding="utf8")
                    tmp.replace(root/"catalysts.json")
            except Exception as exc:
                db.rollback()
                log.warning("India news refresh failed (%s)",type(exc).__name__)
            stop.wait(60)


def cycle(root,db,state,session,background=False):
    errors = []
    now = time.time()
    opened = session.get("open") is True and str(session.get("status")).lower()=="open"
    state.update(session=session.get("status"),open=opened,errors=errors)
    due = now-state.get("broad_at",0)>=300
    if due:
        broad(root,db,state,errors,now)
        db.commit()
    if background:
        state.update(load(root/"catalysts.json"))
        errors.extend(state.get("news_errors",[]))
    elif now-state.get("news_at",0)>=900:
        refresh_news(root,db,state,errors)
        db.commit()
    active = paper.current(db)
    if not due and state.get("coverage",{}).get("membership")!=paper.day(now):
        errors.append("NIFTY 500 unavailable · cached or partial universe")
    books = {}
    candidates = []
    if opened:
        if due:
            fresh = []
            for pick in state["picks"]:
                symbol = pick["symbol"]
                bars = attempt(lambda:yahoo.bars(symbol,"IN","5m","1mo"),{},errors,"Bars "+symbol)
                for s in ideas.stocks(symbol,bars.get("bars",[]),time.time()):
                    s["prov"]=bars["prov"]
                    fresh.append(s)
            state["signals"]=fresh
        candidates = [dict(i) for i in state.get("signals",[]) if 0<=time.time()-i["time"]<300 and time.time()<i["until"]]
        for sym in sorted({i["symbol"] for i in candidates+active if not i["option"]}):
            books["NSE:"+sym] = attempt(lambda:free_book(sym),{},errors,"Book "+sym)
        pool = list(INDICES)+state.get("fo_shortlist",[])
        cursor = state.get("cursor",0)%len(pool)
        state["cursor"]=cursor+1
        names = {i["symbol"] for i in active if i["option"]}|{pool[cursor]}
        for sym in sorted(names):
            chain = attempt(lambda:feeds.chain(sym),None,errors,"Chain "+sym)
            if chain:
                rows = attempt(lambda:ideas.options(chain,time.time(),sym in INDICES,books),[],errors,"Analytics "+sym)
                if sym==pool[cursor]:
                    for i in rows:
                        i["regime"]="high IV" if (i["legs"][0]["iv"] or 0)>25 else "normal"
                        if sym not in INDICES:
                            day=state.get("coverage",{}).get("fo_date")
                            if not day or not 0 <= (datetime.now(nse.IST).date()-datetime.fromisoformat(day).date()).days <= 4:
                                i["blocked"]="F&O eligibility stale"
                    candidates.extend(rows)
        keys = {leg["key"] for i in candidates+active for leg in i["legs"]}
        books = {k:v for k,v in books.items() if k in keys}
        books.update({k:v for k,v in attempt(lambda:sources.broker(root),{},errors,"Broker quotes").items()
                      if k in keys and v.get("ts",0)>(books.get(k,{}).get("ts") or 0)})
    now=time.time()
    for idea in candidates:
        signals=[item for item in state.get("news",[]) if item.get("direction") and
                 item.get("symbol")==idea["symbol"] and 0<=now-item["received"]<=86400 and
                 0<=now-item["published"]<=86400]
        if signals:
            idea.update(news_signal=signals[0]["direction"],news_id=signals[0]["id"])
    marks=paper.advance(db,books,now)
    result=paper.register(db,candidates,books,now,opened)
    paper.archive(db,f"scan/{int(now)}",now,dict(ideas=candidates,books=books,session=session))
    state.update(ideas=candidates,paper=result,marks=marks,updated=now)
    db.commit()
    publish(root,state)


def worker(stop):
    root=directory()
    # The standalone viewer and the dashboard may overlap during a handover.
    # Only one process may advance the journal. The OS releases the lock on exit.
    root.mkdir(exist_ok=True,parents=True)
    with (root/"worker.lock").open("a+b") as lock:
        while not stop.is_set():
            try:
                lock.seek(0)
                if os.name=="nt":
                    import msvcrt
                    msvcrt.locking(lock.fileno(),msvcrt.LK_NBLCK,1)
                else:
                    import fcntl
                    fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
                break
            except OSError:
                stop.wait(5)
        if not stop.is_set():
            _run(stop,root)


def _run(stop,root):
    state=load(root/"snapshot.json")
    with closing(paper.connect(root)) as db:
        threading.Thread(target=_news_loop,args=(root,stop),name="IndiaPublicNews",daemon=True).start()
        while not stop.is_set():
            try:
                tm=datetime.now(nse.IST)
                minute=tm.hour*60+tm.minute
                if tm.weekday()<5 and 530<=minute<=960:
                    session=feeds.session("IN")
                    if minute<555 and tm.date().isoformat() in attempt(nse.trading_holidays,{"days":{}},[],"Holiday calendar")["days"]:
                        stop.wait(300)
                        continue
                    cycle(root,db,state,session,background=True)
                elif tm.weekday()<5 and minute>960 and state.get("daily")!=tm.date().isoformat():
                    with db:
                        paper.advance(db,{},time.time())
                        state["paper"]=paper.register(db,[],{},time.time(),False)
                        paper.archive(db,"score/"+tm.date().isoformat(),time.time(),state["paper"])
                    state.update(daily=tm.date().isoformat(),open=False,ideas=[],marks=[],updated=time.time())
                    publish(root,state)
                    from tools.research.india_intraday import run
                    names = [r["symbol"] for r in state.get("picks",[])] or sources.universe.symbols("IN")[:10]
                    run(names,root)
            except Exception as exc:
                db.rollback()
                log.warning("India research cycle failed (%s)",type(exc).__name__)
            stop.wait(5 if state.get("open") else 60)


def start(stop):
    if os.environ.get("HM_INDIA_LAB","1")!="0":
        threading.Thread(target=worker,args=(stop,),name="IndiaPaperResearch",daemon=True).start()
        from . import option_worker
        option_worker.start(stop)


if __name__=="__main__":
    root=directory()
    with closing(paper.connect(root)) as db:
        cycle(root,db,load(root/"snapshot.json"),feeds.session("IN"))
    snap=dashboard()
    print(snap.get("coverage"),len(snap.get("news",[])),snap["errors"])
