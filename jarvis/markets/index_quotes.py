"""Read-only, paired Upstox index books independent of stock-chain latency."""
from contextlib import closing
from functools import lru_cache
import logging
import math
from statistics import median
import time
import queue
import threading

from . import option_lab as lab, option_brokers as brokers, option_desk as desk
from .option_instruments import catalogue
from .options.pricing import expiry_time, implied_vol

SPOTS = {"NIFTY": "NSE_INDEX|Nifty 50", "SENSEX": "BSE_INDEX|SENSEX"}
SOURCE = "Upstox/indices"
log = logging.getLogger(__name__)


@lru_cache(maxsize=1)
def contracts(day):
    return {k: v for k, v in catalogue("Upstox", day).items()
            if k.startswith(("NSE:NIFTY:", "BSE:SENSEX:"))
            and v["spot"] == SPOTS[k.split(":")[1]]
            and v["option"].startswith(k[:3] + "_FO|")}


def select(directory, spots, watch, now):
    """Nearest listed expiry and five nearest strikes, plus tracked contracts."""
    groups = {}
    for key, pair in directory.items():
        _, symbol, expiry, strike, side = key.split(":")
        if symbol not in spots or pair["spot"] != SPOTS[symbol]:
            continue
        end = expiry_time(expiry, symbol).timestamp()
        if end > now:
            groups.setdefault((symbol, end), {}).setdefault(float(strike), {})[side] = key
    keep = set()
    for symbol in spots:
        dates = sorted(end for s, end in groups if s == symbol)
        for end in dates:
            strikes = groups[symbol, end]
            near = sorted(strikes, key=lambda k: abs(k-spots[symbol]))[:5] if end == dates[0] else []
            for strike, legs in strikes.items():
                if strike in near or watch.intersection(legs.values()):
                    keep.update(legs.values())
    return {k: directory[k] for k in sorted(keep)}


def paired_books(mapping, data, now, watch=()):
    """Never substitute fetch time, publication time or last trade for quote time."""
    pairs = {}
    for key, pair in mapping.items():
        venue, symbol, expiry, strike, side = key.split(":")
        try:
            raw, index = data[pair["option"]], data[pair["spot"]]
            if not raw.get("timestamp") or not index.get("timestamp"):
                continue
            q = dict(k=key, symbol=symbol, venue=venue, expiry=expiry, strike=float(strike),
                     side=side, index=True, source=SOURCE, kind="live", delay=0,
                     broker_id=pair["option"], tick=pair["tick"], lot=pair["lot"],
                     spot=float(index["last_price"]), spot_ts=brokers.stamp(index["timestamp"]),
                     remaining=expiry_time(expiry, symbol).timestamp()-now,
                     volume=int(raw["volume"]), oi=int(raw["oi"]),
                     **brokers.book("Upstox", raw))
            if (not lab.valid(q, now) or q["remaining"] <= 0 or q["spot"] <= 0
                    or q["volume"] < 0 or q["oi"] < 0
                    or not all(math.isfinite(x) for x in (q["spot"], q["bid"], q["ask"]))):
                continue
            pairs.setdefault((symbol, expiry, float(strike)), {})[side] = q
        except (KeyError, TypeError, ValueError, IndexError, OverflowError):
            continue
    forwards = {}
    for (symbol, expiry, strike), legs in pairs.items():
        if len(legs) != 2 or abs(legs["CE"]["ts"] - legs["PE"]["ts"]) > 5:
            continue
        mid = lambda side: (legs[side]["bid"] + legs[side]["ask"]) / 2
        forwards.setdefault((symbol, expiry), []).append(strike + mid("CE") - mid("PE"))
    output = []
    for (symbol, expiry, strike), legs in pairs.items():
        values = forwards.get((symbol, expiry))
        if not values or len(legs) != 2 or abs(legs["CE"]["ts"] - legs["PE"]["ts"]) > 5:
            continue
        iv = {s: implied_vol((q["bid"] + q["ask"])/2, median(values), strike,
                             q["remaining"]/31536000, s == "CE") for s, q in legs.items()}
        if all(iv.values()):
            for side, q in legs.items():
                q.update(iv=100*iv[side], skew=100*(iv["PE"]-iv["CE"]))
                output.append(q)
    paired = {q["k"] for q in output}
    for legs in pairs.values():
        for q in legs.values():
            if q["k"] in watch and q["k"] not in paired:
                output.append(dict(q, exit_only=True, iv=0, skew=0))
    return output


def collect(db, spots):
    now = time.time()
    day = lab.clock(now).date().isoformat()
    directory = contracts(day)
    watch = {r[0] for r in db.execute("""SELECT DISTINCT k FROM trials WHERE state IN ('pending','open')
        UNION SELECT json_extract(body,'$.k') FROM trades WHERE json_extract(body,'$.status')='entered'""")}
    mapping = select(directory, spots, watch, now)
    keys = set(SPOTS.values()) | {p["option"] for p in mapping.values()}
    if len(keys) > 500:
        raise ValueError("Too many contracts")
    data = brokers.quotes("Upstox", sorted(keys))
    now = time.time()
    for sym, key in SPOTS.items():
        try:
            price = float(data[key]["last_price"])
            if 0 < price < 1e7 and 0 <= now - brokers.stamp(data[key]["timestamp"]) <= lab.MAX_AGE:
                spots[sym] = price
        except (ValueError, TypeError, KeyError):
            continue
    return paired_books(mapping, data, now, watch)


def cycle(db, spots):
    record(db, collect(db, spots))


def record(db, rows, backlog=(), received=None):
    now = time.time()
    if rows or backlog:
        db.execute("BEGIN IMMEDIATE")
        now = time.time()
        if received is not None:
            backlog = [*backlog, (received, rows)]
        rows = [q for q in rows if lab.valid(q, now)]
        if lab.session_current(db, now):
            lab.ingest(db, rows, now, backlog=backlog)
            desk.monitor(db, {q["k"]: q for q in rows}, time.time())
            rows = [q for q in rows if not q.get("exit_only")]
        elif received is not None:
            # Producer checked the session before enqueue. Preserve evidence
            # when a lock clears after cutoff, but never generate a late setup.
            lab.ingest(db, [], now, session=False, backlog=backlog)
            rows = []
        else:
            rows = []
    latest = {}
    for q in sorted(rows, key=lambda r: abs(r["spot"]-r["strike"]), reverse=True):
        latest.setdefault(q["symbol"], {})[q["side"]] = {
            k: q[k] for k in ("ts", "spot_ts", "strike", "expiry", "ask", "bid", "aq", "bq", "lot")}
    lab.put(db, "index_feed", dict(at=now, received=received, books=latest,
            status="Connected" if rows else "Waiting for aligned quotes"))
    db.commit()


def persist(db, stop, rows, backlog, received):
    # Keep the dequeued batch until commit. A retry never gets a new receipt.
    while not stop.is_set():
        try:
            record(db, rows, backlog, received)
            return
        except lab.sqlite3.OperationalError as exc:
            db.rollback()
            if getattr(exc, "sqlite_errorcode", 0) & 255 not in (
                    lab.sqlite3.SQLITE_BUSY, lab.sqlite3.SQLITE_LOCKED):
                raise
            log.warning("Index recorder retry (%s)", lab.failure(exc))
            stop.wait(.2)


def consume(root, stop, pending):
    with closing(lab.connect(root)) as db:
        db.execute("PRAGMA busy_timeout=1500")
        while not stop.is_set():
            try:
                received, rows = pending.get(timeout=1)
            except queue.Empty:
                continue
            try:
                backlog = []
                for _ in range(min(19, pending.qsize())):
                    try:
                        sample = pending.get_nowait()
                    except queue.Empty:
                        break
                    backlog.append((received, rows))
                    received, rows = sample
                persist(db, stop, rows, backlog, received)
            except Exception as exc:
                db.rollback()
                log.warning("Index observation missed (%s)", lab.failure(exc))


def run(root, stop):
    from .index_chart import publish
    pending = queue.Queue(maxsize=480)
    threading.Thread(target=consume, args=(root,stop,pending), daemon=True,
                     name="IndexPaperRecorder").start()
    spots = {}
    with closing(lab.connect(root)) as db:
        while not stop.is_set():
            started = time.monotonic()
            try:
                if not lab.session_current(db, time.time()):
                    spots.clear()
                    stop.wait(5)
                    continue
                rows = collect(db, spots)
                if not lab.session_current(db, time.time()):
                    continue
                received = time.time()
                publish([q for q in rows if not q.get("exit_only")])
                # Twelve minutes at normal cadence. Never backdate an alert.
                if pending.full():
                    try:
                        pending.get_nowait()
                        log.warning("Index paper buffer exhausted, oldest sample lost")
                    except queue.Empty:
                        pass
                pending.put_nowait((received, rows))
            except (brokers.requests.Timeout, brokers.requests.ConnectionError) as exc:
                # The normal cadence already rate-limits requests. Do not block
                # the collector on SQLite or add 15 seconds to a transport failure.
                log.warning("Index quote check missed (%s)", lab.failure(exc))
                stop.wait(0.5)
            except Exception as exc:
                db.rollback()
                log.warning("Index quote check missed (%s)", lab.failure(exc))
                try:
                    lab.put(db, "index_feed", dict(at=time.time(), books={}, status="Quote request failed"))
                    db.commit()
                except lab.sqlite3.Error:
                    db.rollback()
                stop.wait(15)
            stop.wait(max(0.1, 1.5 - (time.monotonic()-started)))
