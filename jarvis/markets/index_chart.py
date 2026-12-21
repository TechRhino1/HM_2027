"""Local-only charts of sampled Upstox books. No network or order calls."""
import json
import logging
import sqlite3
import threading
import time
from collections import defaultdict
from contextlib import closing
from pathlib import Path

from .option_lab import clock, session_window

SECONDS = (15, 30, 60, 180, 300, 900, 1800, 3600)
SPOT = {"NIFTY": "NSE", "SENSEX": "BSE"}


class SessionChart:
    def __init__(self):
        self.lock = threading.Lock()
        self.day = None
        self.cursor = 0
        self.series = defaultdict(list)
        self.quotes = {}
        self.loading = False
        self.incomplete = False

    def _backfill(self, path, start, before):
        """Build earlier history off the quote lock. Preserve newer live points."""
        earlier = SessionChart()
        try:
            with closing(sqlite3.connect(Path(path).as_uri()+"?mode=ro", uri=True)) as db:
                cursor = 0
                while cursor < before:
                    rows = db.execute("""SELECT rowid,body FROM ticks WHERE
                        rowid>? AND rowid<=? AND received>=? ORDER BY rowid LIMIT 1500""",
                        (cursor,before,start)).fetchall()
                    if not rows or self.day != start:
                        break
                    for cursor, body in rows:
                        if "Upstox/indices" in body:
                            earlier.add(json.loads(body))
            with self.lock:
                if self.day != start:
                    return
                for key, history in earlier.series.items():
                    points = self.series[key]
                    if points:
                        history = [p for p in history if p[0] < points[0][0]]
                    self.series[key] = history + points
                for key, quote in earlier.quotes.items():
                    self.quotes.setdefault(key,quote)
        except (sqlite3.Error, ValueError, KeyError, TypeError):
            logging.getLogger(__name__).warning("Earlier chart history unavailable")
            with self.lock:
                if self.day == start:
                    self.incomplete = True
        finally:
            with self.lock:
                if self.day == start:
                    self.loading = False

    def publish(self, rows):
        # The first read hydrates the session from the journal. New quotes can
        # then reach the screen before the paper simulations finish.
        with self.lock:
            for q in rows:
                if self.day and self.day <= q["ts"] < self.day + 86400:
                    self.add(q)

    def add(self, q):
        symbol = q["symbol"]
        if symbol not in SPOT or q.get("source") != "Upstox/indices":
            return
        if not session_window(q["ts"]) or not session_window(q["spot_ts"]):
            return
        if not 0 < q["bid"] < q["ask"] or not q["spot"] > 0:
            return
        key = q["k"]
        if not key.startswith(SPOT[symbol]+":"+symbol+":"):
            return
        for name, ts, price in ((symbol, q["spot_ts"], q["spot"]),
                                (key, q["ts"], (q["bid"]+q["ask"])/2)):
            points = self.series[name]
            if not points or ts > points[-1][0]:
                points.append((ts, price))
                if name == key:
                    self.quotes[key] = {k:q[k] for k in ("k","strike","side","expiry","bid","ask","ts","symbol","bq","aq")}

    def read(self, db, symbol, key, seconds, now):
        if symbol not in SPOT or seconds not in SECONDS:
            raise ValueError("Unsupported chart")
        start = clock(now).replace(hour=9,minute=15,second=0,microsecond=0).timestamp()
        with self.lock:
            if start != self.day:
                self.day, self.cursor = start, 0
                self.series.clear()
                self.quotes.clear()
                self.loading = self.incomplete = False
            end = min(now, start + 375 * 60 + 10)
            upper = 9223372036854775807
            if now > end:
                last_row = db.execute("""SELECT rowid FROM ticks WHERE received BETWEEN ? AND ?
                    ORDER BY received DESC,rowid DESC LIMIT 1""", (start,end)).fetchone()
                upper = last_row[0] if last_row else 0
            if not self.cursor:
                path = db.execute("PRAGMA database_list").fetchone()[2]
                latest = db.execute("""SELECT rowid FROM ticks WHERE received BETWEEN ? AND ?
                    ORDER BY received DESC,rowid DESC LIMIT 1""", (start,end)).fetchone()
                if path and latest and latest[0] > 1800:
                    self.cursor = latest[0] - 1800
                    self.loading = True
                    threading.Thread(target=self._backfill,args=(path,start,self.cursor),
                                     daemon=True,name="IndexChartHistory").start()
            # Read each batch only once, including other strikes for fast switching.
            for rowid, body in db.execute("""SELECT rowid,body FROM ticks
                    WHERE rowid>? AND rowid<=? AND received>=? AND received<=? ORDER BY rowid""",
                    (self.cursor, upper, start, end)):
                self.cursor = rowid
                if "Upstox/indices" in body:
                    self.add(json.loads(body))
            choices = [q for q in self.quotes.values() if q["symbol"] == symbol]
            choices.sort(key=lambda q:(q["expiry"],q["strike"],q["side"]))
            if key and not key.startswith(SPOT[symbol]+":"+symbol+":"):
                raise ValueError("Contract mismatch")
            points = self.series.get(key or symbol, [])
            last = points[-1] if points else None
            points = points[-18000:]
        bars = []
        for ts, price in points:
            if ts < start or ts > now:
                continue
            bucket = int(start + ((ts-start)//seconds)*seconds)
            if not bars or bars[-1]["time"] != bucket:
                bars.append(dict(time=bucket, open=price, high=price, low=price, close=price))
            else:
                bar = bars[-1]
                bar.update(high=max(price,bar["high"]), low=min(price,bar["low"]), close=price)
        return dict(symbol=symbol, contract=key, seconds=seconds, choices=choices,
                    loading_history=self.loading, incomplete_history=self.incomplete,
                    bars=bars[-400:], ts=last[0] if last else None)


_cache = SessionChart()


def publish(rows):
    _cache.publish(rows)


def chart(query):
    from .india_lab import directory
    path = directory() / "options-v1.sqlite"
    if not path.exists():
        return {"error":"Waiting for the India recorder"}
    with closing(sqlite3.connect(path.as_uri()+"?mode=ro", uri=True, timeout=2)) as db:
        return _cache.read(db, query.get("symbol", [""])[0], query.get("contract", [""])[0],
                           int(query.get("seconds", ["60"])[0]), time.time())
