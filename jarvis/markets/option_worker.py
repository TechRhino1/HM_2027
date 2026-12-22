"""Independent manual option adviser, one writer per data directory."""

import logging
import os
import threading
import time
from contextlib import closing

from . import option_lab as lab, option_desk as desk, option_brokers as brokers
from .india_lab import directory, load, fno_cache, INDICES
from .data import feeds

log = logging.getLogger(__name__)
PATH = "/api/markets/option-desk"


def dated_books(rows, published_at, now):
    """Keep verified broker clocks. BSE's minute stamp dates a report only."""
    result = []
    for q in rows:
        if q["ts"] > 0 and q["spot_ts"] > 0:
            result.append(q)
        elif (q["symbol"] == "SENSEX" and q["venue"] == "BSE"
              and q["source"].startswith("bse:") and not q["ts"] and not q["spot_ts"]
              and published_at and 0 <= now - published_at <= 300):
            published = lab.clock(published_at)
            if (published.date() == lab.clock(now).date() and published.weekday() < 5
                    and (9, 15) <= (published.hour, published.minute) < (15, 30)):
                result.append(dict(q, kind="delayed", ts=published_at, spot_ts=published_at,
                                   source=q["source"] + "/publication", published_at=published_at))
    return result


def api(data=None):
    if data is None:
        path = directory() / "options-v1.sqlite"
        if not path.exists():
            return {"error": "Options journal starting"}
        # GET must not run schema DDL or PRAGMA user_version while a writer owns WAL.
        with closing(lab.sqlite3.connect(path.as_uri()+"?mode=ro", uri=True)) as db:
            db.row_factory = lab.sqlite3.Row
            db.execute("BEGIN")
            return desk.overview(db, time.time())
    with closing(lab.connect(directory())) as db, db:
        db.execute("BEGIN IMMEDIATE")
        desk.action(db, data, time.time())
        return {"ok": True}


def safe_status(db, key, value):
    """A busy journal must not terminate the worker reporting the original error."""
    try:
        lab.put(db, key, value)
        db.commit()
    except lab.sqlite3.Error:
        db.rollback()
        log.warning("Options status write deferred (%s)", key)


def messages(root, stop):
    with closing(lab.connect(root)) as db:
        sync_at = 0
        while not stop.is_set():
            try:
                if time.time() >= sync_at:
                    brokers.sync(db, time.time())
                    sync_at = time.time() + 45
                desk.telegram(db, time.time())
                db.commit()
            except Exception as exc:
                db.rollback()
                safe_status(db, "telegram", "Disconnected")
                log.warning(
                    "India notification or sync check failed (%s)", type(exc).__name__
                )
                stop.wait(8)
            stop.wait(3)


def session_clock(root, stop):
    """Do not tie the 90-second freshness check to chain downloads or metrics."""
    with closing(lab.connect(root)) as db:
        while not stop.is_set():
            try:
                opened = lab.session_window(time.time()) and feeds.session("IN")["open"]
                now = time.time()
                with db:
                    lab.put(db, "market", bool(opened and lab.session_window(now)))
                    lab.put(db, "session_checked", now)
            except Exception as exc:
                db.rollback()
                log.warning("Options session refresh failed (%s)", lab.failure(exc))
                stop.wait(3)
                continue
            stop.wait(25)


def run(root, stop):
    with closing(lab.connect(root)) as db:
        if not lab.get(db, "seeded"):
            if not db.execute("SELECT 1 FROM ticks LIMIT 1").fetchone():
                from tools.research.option_replay import run as replay
                from .data.store import _path
                from pathlib import Path

                path = Path(_path())
                if path.exists():
                    try:
                        replay(db, path)
                    except Exception as exc:
                        db.rollback()
                        log.warning(
                            "India history unavailable (%s)", type(exc).__name__
                        )
            lab.put(db, "seeded", True)
            db.commit()
        threading.Thread(target=session_clock, args=(root, stop), daemon=True,
                         name="OptionsSessionClock").start()
        threading.Thread(
            target=messages, args=(root, stop), daemon=True, name="OptionJournal"
        ).start()
        if os.getenv("HM_UPSTOX_TOKEN"):
            from .index_quotes import run as index_run
            threading.Thread(target=index_run, args=(root, stop), daemon=True,
                             name="IndiaIndexQuotes").start()
        cursor = 0
        health = {}
        last_check = last_metrics = last_context = 0
        positioning = 0
        basis = {}
        seen = {}
        priority = {}
        session = {"open": False}
        refresh_pool = True
        while not stop.is_set():
            try:
                now = time.time()
                if now - last_check > 30 or session["open"] != lab.session_current(db, now):
                    session = {"open": lab.session_current(db, now)}
                    if not session["open"]:
                        health = dict(at=now, session="Closed", fresh=0, books=0,
                                      scanned=len(seen), last_error=None)
                        lab.put(db, "health", health)
                        lab.put(db, "index_feed", dict(at=now, books={}, status="Closed"))
                        seen.clear()
                        priority.clear()
                    db.commit()
                    refresh_pool = True
                    last_check = now
                if session["open"] and now - last_context >= 1800:
                    from .inst import participant_history, futures

                    basis = {}
                    for scope in ("index", "stock"):
                        try:
                            report = futures(scope)
                            if report["prov"].get("kind") == "live":
                                basis.update(
                                    {
                                        r["underlying"]: r["near"].get("basis_pct") or 0
                                        for r in report["rows"]
                                    }
                                )
                        except Exception as exc:
                            log.info(
                                "Futures context unavailable (%s)", type(exc).__name__
                            )
                    try:
                        history = participant_history(1)
                        if history:
                            fii = history[-1]["rows"]["FII"]
                            longs, shorts = fii["fut_idx_long"], fii["fut_idx_short"]
                            positioning = (longs - shorts) / max(1, longs + shorts)
                            health["participant_date"] = history[-1]["date"]
                    except (KeyError, ValueError, TypeError, lab.sqlite3.Error):
                        positioning = 0
                    last_context = now
                if now - last_metrics > 60:
                    desk.performance(db)
                    db.commit()
                    last_metrics = now
                if session["open"] and refresh_pool:
                    state = load(root / "snapshot.json")
                    fo = fno_cache()
                    fresh = (
                        0
                        <= (
                            lab.clock(now).date()
                            - lab.datetime.fromisoformat(
                                fo.get("date") or "1970-01-01"
                            ).date()
                        ).days
                        <= 4
                    )
                    stocks = [
                        r["symbol"]
                        for r in fo.get("rows", [])
                        if fresh and not r.get("in_ban") and not r.get("next_results")
                    ]
                    pool = list(dict.fromkeys([*INDICES, *stocks]))
                    refresh_pool = False
                if not session["open"]:
                    lab.ingest(db, [], now, session=False)
                    lab.put(
                        db,
                        "health",
                        dict(health, at=time.time(), session="Closed", fresh=0, books=0),
                    )
                    db.commit()
                    stop.wait(20)
                    continue
                active = [
                    r[0]
                    for r in db.execute(
                        "SELECT DISTINCT k FROM trials WHERE state IN ('pending','open')"
                    )
                ]
                owned = [
                    t["k"]
                    for t in lab.read(
                        db,
                        "SELECT body FROM trades WHERE json_extract(body,'$.status')='entered'",
                    )
                ]
                hot = list(
                    dict.fromkeys(
                        [k.split(":")[1] for k in owned + active]
                        + ["NIFTY", "SENSEX", "BANKNIFTY"]
                        + sorted(priority, key=priority.get, reverse=True)[:4]
                        + state.get("fo_shortlist", [])[:3]
                    )
                )
                names = pool if cursor % 3 == 0 else hot
                symbol = names[
                    (cursor // 3 if cursor % 3 == 0 else cursor - cursor // 3 - 1)
                    % len(names)
                ]
                cursor += 1
                health.update(session="Open", universe=len(pool), symbol=symbol)
                watched = None
                if owned and cursor % 2 == 0:
                    watched = owned[(cursor // 2) % len(owned)].split(":")
                    symbol = watched[1]
                chain = feeds.chain(symbol, watched[2] if watched else None)
                if chain.symbol != symbol:
                    raise ValueError("Symbol mismatch")
                rows = lab.snapshot(
                    chain.to_dict(), time.time(), symbol in INDICES, set(active + owned),
                    broker_lookup=True,
                )
                health["sources"] = brokers.refresh(root, rows, dedicated=symbol in ("NIFTY", "SENSEX"))
                now = time.time()
                rows = dated_books(rows, chain.published_at, now)
                # Avoid inserting delayed chain observations between fresh broker samples.
                feed = lab.get(db, "index_feed", {})
                books = feed.get("books", {}).get(symbol, {})
                if books and all(0 <= now - books.get(side, {}).get("ts", 0) <= lab.MAX_AGE
                                 for side in ("CE", "PE")):
                    rows = [r for r in rows if r["k"] in owned + active and
                            r["expiry"] != books[r["side"]]["expiry"]]
                flow = sum(
                    float(r.get("net_cr") or 0) for r in state.get("flows", [])[-2:]
                )
                news = next(
                    (
                        n["direction"]
                        for n in state.get("news", [])
                        if n.get("symbol") == symbol
                        and 0 < now - n.get("received", 0) < 86400
                        and 0 < now - n.get("published", 0) < 86400
                        and n.get("direction")
                    ),
                    None,
                )
                for q in rows:
                    q.update(
                        flow=flow / 10000,
                        positioning=positioning,
                        basis=basis.get(symbol, 0),
                        news={"bullish": 1, "bearish": -1}.get(str(news).lower(), 0),
                        blocked=symbol not in pool,
                    )
                seen[symbol] = now
                priority[symbol] = sum(
                    min(q["aq"], q["bq"]) * q["bid"] / (q["ask"] - q["bid"])
                    for q in rows
                )
                if not lab.session_current(db, now):
                    last_check = 0
                    continue
                lab.ingest(db, rows, now)
                desk.monitor(db, {q["k"]: q for q in rows}, time.time())
                health.update(
                    at=now,
                    scanned=len(seen),
                    fresh=sum(lab.valid(q, now) for q in rows),
                    books=len(rows),
                    last_error=None,
                )
                lab.put(db, "health", health)
                db.commit()
            except Exception as exc:
                db.rollback()
                health.update(at=time.time(), last_error=lab.failure(exc))
                safe_status(db, "health", health)
                log.warning("India option observation missed (%s)", lab.failure(exc))
                stop.wait(2)
            stop.wait(1)


def worker(stop):
    root = directory()
    root.mkdir(parents=True, exist_ok=True)
    with (root / "option-worker.lock").open("a+b") as handle:
        while not stop.is_set():
            try:
                handle.seek(0)
                if os.name == "nt":
                    import msvcrt

                    msvcrt.locking(handle.fileno(), msvcrt.LK_NBLCK, 1)
                else:
                    import fcntl

                    fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
                break
            except OSError:
                stop.wait(5)
        if not stop.is_set():
            run(root, stop)


def start(stop):
    if os.getenv("HM_OPTION_DESK", "1") != "0":
        threading.Thread(
            target=worker, args=(stop,), name="IndiaOptionDesk", daemon=True
        ).start()
