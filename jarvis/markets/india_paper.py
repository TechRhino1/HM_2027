"""Single-writer SQLite paper journal. The API only reads published snapshots."""
import json
import sqlite3
import hashlib
from datetime import datetime
from collections import defaultdict
from .data.nse import IST
from .india_validation import execution, qualify


def connect(root):
    root.mkdir(exist_ok=True,parents=True)
    db = sqlite3.connect(root/"research.sqlite",timeout=3)
    db.execute("PRAGMA journal_mode=WAL")
    db.executescript("""
    CREATE TABLE IF NOT EXISTS events (id TEXT, state TEXT, ts REAL, payload TEXT, PRIMARY KEY(id,state));
    CREATE TABLE IF NOT EXISTS versions (name TEXT PRIMARY KEY, payload TEXT);
    CREATE TABLE IF NOT EXISTS transitions (name TEXT, ts REAL, payload TEXT);
    CREATE TABLE IF NOT EXISTS archive (key TEXT PRIMARY KEY, ts REAL, payload TEXT);
    CREATE TABLE IF NOT EXISTS delayed (id TEXT PRIMARY KEY, symbol TEXT, ts REAL, entry REAL,
        exit_ts REAL, exit_px REAL, net REAL);
    """)
    return db


def delayed_research(db, ranked, now):
    """Isolated one-share watchlist comparison. Never mix delayed marks with executable fills."""
    from .india_validation import charges
    from .india_ideas import cutoff
    pending = dict(db.execute("SELECT symbol,ts FROM delayed WHERE exit_ts IS NULL"))
    for rank,row in enumerate(ranked):
        if row["prov"].get("kind")!="delayed":
            continue
        symbol, price = row["symbol"],row["entry"]
        if symbol in pending:
            start = pending[symbol]
            if now-start < 1800:
                continue
            if day(start)==day(now) and now-start<=2160:
                entry = db.execute("SELECT entry FROM delayed WHERE symbol=? AND ts=?",(symbol,start)).fetchone()[0]
                net = price-entry-charges(entry,True,False)-charges(price,False,False)-.001*(entry+price)
                db.execute("UPDATE delayed SET exit_ts=?,exit_px=?,net=? WHERE symbol=? AND ts=?",
                           (now,price,net,symbol,start))
            else:
                db.execute("UPDATE delayed SET exit_ts=? WHERE symbol=? AND ts=?",(now,symbol,start))
        if rank<10 and now+1800<cutoff(now):
            db.execute("INSERT OR IGNORE INTO delayed(id,symbol,ts,entry) VALUES(?,?,?,?)",
                       (f"{symbol}/{int(now//1800)}",symbol,now,price))
    count,net,pending=db.execute("SELECT count(net),sum(net),sum(exit_ts IS NULL) FROM delayed").fetchone()
    return dict(closed=count,net=net,pending=pending or 0)


def archive(db, key, now, payload):
    db.execute("INSERT OR IGNORE INTO archive VALUES (?,?,?)",(key,now,json.dumps(payload,allow_nan=False)))


def record(db, idea, state, now):
    db.execute("INSERT OR IGNORE INTO events VALUES (?,?,?,?)",
               (idea["id"],state,now,json.dumps(idea,allow_nan=False)))


def current(db):
    return [json.loads(row[0]) for row in db.execute(
        """SELECT payload FROM events e WHERE state IN ('pending','open')
        AND NOT EXISTS (SELECT 1 FROM events later WHERE later.id=e.id AND
        (later.state IN ('gap','closed','unfilled') OR (later.state='open' AND e.state='pending')))""")]


def day(ts):
    return datetime.fromtimestamp(ts,IST).date().isoformat()


def review(db, now):
    groups = defaultdict(list)
    for payload, in db.execute("SELECT payload FROM events WHERE state='closed' ORDER BY ts"):
        r = json.loads(payload)
        groups[r["group"]].append(r)
    versions = {k:json.loads(v) for k,v in db.execute("SELECT * FROM versions")}
    for name, rows in groups.items():
        last = versions.get(name,{})
        since = last.get("suspended_at",0)
        if len(rows)==last.get("count"):
            continue
        status = qualify(rows,since,len(groups))
        if last.get("qualified") and not status["qualified"]:
            since = now
        if status["qualified"] != last.get("qualified"):
            db.execute("INSERT INTO transitions VALUES (?,?,?)",(name,now,json.dumps(status)))
        versions[name] = dict(status,suspended_at=since,count=len(rows))
        db.execute("INSERT OR REPLACE INTO versions VALUES (?,?)",(name,json.dumps(versions[name])))
    return versions,groups


def advance(db, books, now):
    marks = []
    for idea in current(db):
        opening = "fill" not in idea
        limit = idea["start"]+120 if opening else idea["until"]+120
        if now > limit or day(now)!=idea["day"]:
            record(db,idea,"unfilled" if opening else "gap",now)
            if not opening:
                pause(db,idea["group"],now)
            continue
        fill = execution(idea["legs"],books,now,opening,idea["option"],idea["symbol"] in ("SENSEX","BANKEX"))
        if not fill or fill["ts"] <= idea.get("fill",{}).get("ts",idea["start"]):
            continue
        if opening:
            if (abs(-fill["cash"]-idea["planned"]) > .25*idea["risk"] or
                    (not idea["option"] and not idea["stop"]<float(books[idea["legs"][0]["key"]]["ask"])<idea["target"])):
                record(db,idea,"unfilled",now)
                continue
            record(db,dict(idea,fill=fill),"open",now)
            continue
        net = idea["fill"]["cash"]+fill["cash"]
        r = net/idea["risk"]
        if idea["option"]:
            reason = "stop" if r<=-.4 else "target" if r>=.6 else ""
        else:
            bid = float(books[idea["legs"][0]["key"]]["bid"])
            reason = "stop" if bid<=idea["stop"] else "target" if bid>=idea["target"] else ""
        if not reason and fill["ts"] < idea["until"]:
            marks.append(dict(symbol=idea["symbol"],net=net,ts=fill["ts"]))
            continue
        outcome = dict(idea,end=now,exit_fill=fill,net=net,r=r,reason=reason or "time",
                       stress=r-(fill["penalty"]+idea["fill"]["penalty"])/idea["risk"])
        record(db,outcome,"closed",now)
    return marks


def pause(db,group,now):
    status = dict(qualified=False,reasons=["unresolved exit quotes"],suspended_at=now)
    db.execute("INSERT OR REPLACE INTO versions VALUES (?,?)",(group,json.dumps(status)))
    db.execute("INSERT INTO transitions VALUES (?,?,?)",(group,now,json.dumps(status)))


def register(db, candidates, books, now, session):
    versions,groups = review(db,now)
    busy = {(i["symbol"],i["group"]) for i in current(db)}
    for idea in candidates:
        name = idea["group"]
        previous = versions.get(name,{})
        catalyst = idea.get("news_signal")
        rows = [r for r in groups[name] if r["end"]<now and r["eligible"]]
        # Expanding prior and a regime-conditional estimate, smoothed toward the prior.
        base = (1+sum(r["r"]>0 for r in rows))/(2+len(rows))
        context = idea.get("regime","normal")
        peers = [r for r in rows if r.get("regime","normal")==context]
        prob = (20*base+sum(r["r"]>0 for r in peers))/(20+len(peers))
        news_peers = [r for r in peers if catalyst and r.get("news_signal")==catalyst]
        challenger = (20*prob+sum(r["r"]>0 for r in news_peers))/(20+len(news_peers))
        fresh = execution(idea["legs"],books,now,True,idea["option"],idea["symbol"] in ("SENSEX","BANKEX"))
        stamp = idea.get("time") or 0
        valid = (session and fresh and fresh["ts"] >= stamp and 0 <= now-stamp <= (10 if idea["option"] else 300)
                 and not idea.get("blocked") and now<idea["until"])
        if idea["option"]:
            valid = valid and idea["prov"]["kind"]=="live" and not idea["prov"].get("delay_sec")
        elif valid and idea.get("entry") is not None:
            ask=float(books[idea["legs"][0]["key"]]["ask"])
            if abs(ask-idea["entry"]) > .25 * (idea["entry"]-idea["stop"]):
                idea["blocked"]="Price moved beyond the entry zone"
                valid=False
        idea.update(status="Paper only",reason=idea.get("blocked") or "Awaiting fresh two-sided quotes",
                    prob=prob if len(rows)>=30 else None)
        if not valid:
            continue
        idea["quote_ts"] = fresh["ts"]
        idea["reason"] = " · ".join(previous.get("reasons",["Collecting historical evidence"]))
        if previous.get("qualified") and prob > (0.4 if idea["option"] else 1/3) and (not idea["option"] or idea["score"]>0):
            idea.update(status="Confirmed",reason="Passed historical and forward checks")
        elif previous.get("qualified"):
            idea["reason"]="Probability or net scenario edge below threshold"
        key = (idea["symbol"],name)
        if key in busy:
            idea.update(status="Tracking",reason="Earlier paper idea still active")
            continue
        history = [r for r in rows if r["mode"]=="history"]
        ready = len(history)>=150 and len({r["day"] for r in history})>=20
        token = json.dumps([key,int(stamp//300),[l["key"] for l in idea["legs"]]])
        idea["id"] = hashlib.sha256(token.encode()).hexdigest()[:24]
        if db.execute("SELECT 1 FROM events WHERE id=?",(idea["id"],)).fetchone():
            idea.update(status="Watchlist",reason="Already evaluated this interval")
            continue
        entry = dict(idea,mode="forward" if ready else "history",day=day(now),
                     start=now,planned=-fresh["cash"],eligible=True,base=base,prob=prob,
                     news_prob=challenger if catalyst else None)
        record(db,entry,"pending",now)
        busy.add(key)
    counts = dict(db.execute("SELECT state,count(*) FROM events GROUP BY state"))
    closed = [r for group in groups.values() for r in group]
    paired = [r for r in closed if r.get("news_prob") is not None]
    score = lambda field: sum((r[field]-int(r["net"]>0))**2 for r in paired)/len(paired) if paired else None
    losses = defaultdict(lambda:dict(n=0,net=0))
    for row in closed:
        if row["net"]>=0:
            continue
        fees=row["fill"]["fees"]+row["exit_fill"]["fees"]
        cause="Fees erased gross gain" if row["net"]+fees>=0 else {"stop":"Stop reached","time":"Time exit"}.get(row["reason"],"Other")
        losses[cause]["n"]+=1
        losses[cause]["net"]+=row["net"]
    return dict(versions=versions,counts=counts,active=len(current(db)),losses=dict(losses),
                news_test=dict(n=len(paired),base=score("prob"),news=score("news_prob")),
                closed_net=sum(r["net"] for r in closed),
                confirmed_net=sum(r["net"] for r in closed if r["status"]=="Confirmed"),
                recent=[{k:r[k] for k in ("symbol","rule","end","reason","net","r","status")}
                        for r in sorted(closed,key=lambda r:-r["end"])[:20]])
