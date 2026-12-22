"""Option buying research. Prices are premiums per unit. No order interface."""

from collections import defaultdict
from datetime import datetime
from statistics import mean
import hashlib
import json
import math
import sqlite3
import time

from .data.nse import IST
from .india_ideas import cutoff
from .india_validation import charges, qualify
from .option_forecast import features, score

HORIZONS = (5, 15, 30, 60, 180, "close")
EXITS = ("adaptive", "fixed", "underlying")
SINGLES = ("book", "trail", "breakeven", "hold")
VERSION = "cepe-2"
MAX_AGE = 10


def uid(*parts):
    return hashlib.sha256(json.dumps(parts).encode()).hexdigest()[:24]


def connect(root):
    root.mkdir(exist_ok=True, parents=True)
    db = sqlite3.connect(root / "options-v1.sqlite", timeout=8)
    db.row_factory = sqlite3.Row
    db.execute("PRAGMA busy_timeout=15000")
    db.execute("PRAGMA cache_size=-16384")
    if db.execute("PRAGMA user_version").fetchone()[0] == 2:
        return db
    db.executescript("""
        PRAGMA journal_mode=WAL;
        CREATE TABLE IF NOT EXISTS ticks(k TEXT, ts REAL, received REAL, body TEXT, PRIMARY KEY(k,ts));
        CREATE INDEX IF NOT EXISTS ticks_time ON ticks(received);
        CREATE TABLE IF NOT EXISTS trials(id TEXT PRIMARY KEY, k TEXT, family TEXT, state TEXT,
            start REAL, deadline REAL, body TEXT);
        CREATE INDEX IF NOT EXISTS active ON trials(state,k);
        CREATE INDEX IF NOT EXISTS recent_trials ON trials(start DESC);
        CREATE INDEX IF NOT EXISTS results ON trials(family,state);
        CREATE TABLE IF NOT EXISTS kv(k TEXT PRIMARY KEY, body TEXT);
        CREATE TABLE IF NOT EXISTS alerts(seq INTEGER PRIMARY KEY, id TEXT UNIQUE, ts REAL,
            body TEXT, sent INTEGER DEFAULT 0);
        CREATE TABLE IF NOT EXISTS trades(id TEXT PRIMARY KEY, body TEXT);
        CREATE TABLE IF NOT EXISTS actions(id TEXT PRIMARY KEY);
        CREATE TABLE IF NOT EXISTS fills(id TEXT PRIMARY KEY, body TEXT);
        CREATE TABLE IF NOT EXISTS gates(family TEXT PRIMARY KEY, suspended REAL, body TEXT);
        CREATE TABLE IF NOT EXISTS forecasts(id TEXT PRIMARY KEY, k TEXT, family TEXT, deadline REAL,
            state TEXT, body TEXT);
        CREATE INDEX IF NOT EXISTS forecast_due ON forecasts(state,deadline);
        CREATE INDEX IF NOT EXISTS forecast_samples ON forecasts(family,state,deadline DESC);
        PRAGMA user_version=2;
    """)
    return db


def get(db, key, default=None):
    row = db.execute("SELECT body FROM kv WHERE k=?", (key,)).fetchone()
    return json.loads(row[0]) if row else default


def failure(exc):
    # Never log credential-bearing request URLs or request headers.
    if isinstance(exc, sqlite3.Error):
        import traceback
        frame = traceback.extract_tb(exc.__traceback__)[-1]
        return f"{getattr(exc, 'sqlite_errorname', type(exc).__name__)} in {frame.name}:{frame.lineno}"
    return type(exc).__name__


def put(db, key, data):
    db.execute(
        "INSERT OR REPLACE INTO kv VALUES(?,?)",
        (key, json.dumps(data, allow_nan=False)),
    )


def read(db, sql, args=()):
    return [json.loads(r[0]) for r in db.execute(sql, args)]


def clock(t):
    return datetime.fromtimestamp(t, IST)


def session_window(now):
    """HM's conservative intraday recording window. Entry cutoff is earlier."""
    t = clock(now)
    return t.weekday() < 5 and (9, 15) <= (t.hour, t.minute) < (15, 30)


def session_current(db, now):
    checked = get(db, "session_checked", 0)
    return bool(session_window(now) and get(db, "market", False)
                and 0 <= now - checked < 90)


def valid(q, now, age=10):
    return (
        q["kind"] == "live"
        and not q.get("delay")
        and 0 <= now - q["ts"] <= age
        and 0 <= now - q["spot_ts"] <= age
        and abs(q["ts"] - q["spot_ts"]) <= min(age, 5)
        and q["bq"] >= q["lot"]
        and q["aq"] >= q["lot"]
        and 0 < q["bid"] < q["ask"]
    )


def snapshot(chain, now, index=True, watch=(), *, broker_lookup=False):
    """Only listed contracts with known quantities. Keep watched strikes after ATM moves."""
    symbol, exp, lot = chain["symbol"], chain["expiry"], chain["lot_size"]
    prov, spot = chain["prov"], chain["spot"]
    ts = prov.get("as_of") or 0
    # An undated BSE book can identify contracts for a timestamped broker
    # lookup. Zero is invalid for ingest and must never become receipt time.
    lookup_only = broker_lookup and symbol == "SENSEX" and not ts
    if (
        not lot
        or lot <= 0
        or not spot
        or spot <= 0
        or (not ts and not lookup_only)
        or ts > now
        or (not lookup_only and clock(ts).date() != clock(now).date())
    ):
        return []
    try:
        expiry = datetime.strptime(exp, "%d-%b-%Y").replace(
            hour=15, minute=30, tzinfo=IST
        )
    except ValueError:
        return []
    if expiry.timestamp() <= now:
        return []
    venue = "BSE" if symbol in ("SENSEX", "BANKEX") else "NSE"
    output = []
    for n, row in enumerate(
        sorted(chain["rows"], key=lambda r: abs(r["strike"] - spot))
    ):
        for side, col in (("CE", "call"), ("PE", "put")):
            k = f"{venue}:{symbol}:{exp}:{row['strike']:g}:{side}"
            s = row.get(col)
            if not s or (n >= 5 and k not in watch):
                continue
            bid, ask = s.get("bid"), s.get("ask")
            if (
                not bid
                or not ask
                or not 0 < bid < ask
                or not s.get("bid_qty")
                or not s.get("ask_qty")
            ):
                continue
            skew = ((row.get("put") or {}).get("iv") or 0) - (
                (row.get("call") or {}).get("iv") or 0
            )
            output.append(
                dict(
                    k=k,
                    side=side,
                    symbol=symbol,
                    venue=venue,
                    index=index,
                    lot=lot,
                    spot=spot,
                    strike=row["strike"],
                    expiry=exp,
                    ts=ts,
                    spot_ts=ts,
                    source=prov["source"],
                    kind=prov["kind"],
                    delay=prov.get("delay_sec"),
                    bid=bid,
                    ask=ask,
                    bq=s["bid_qty"],
                    aq=s["ask_qty"],
                    volume=s["volume"],
                    oi=s["oi"],
                    iv=s.get("iv") or 0,
                    skew=skew,
                    remaining=expiry.timestamp() - now,
                )
            )
    return output


def plan(q, x, method):
    price = q["ask"]
    sign = 1 if q["side"] == "CE" else -1
    distance = max(q["spot"] * x["volatility"], price * 0.12 / max(0.1, x["delta"]))
    risk = (
        price * 0.15
        if method == "fixed"
        else min(price * 0.4, max(price * 0.08, x["delta"] * distance))
    )
    tick = q.get("tick", 0.05)
    stop = round(math.floor((price - risk) / tick) * tick, 4)
    targets = [
        round(math.ceil((price + risk * m) / tick) * tick, 4) for m in (1.25, 2, 3)
    ]
    return dict(
        entry=price,
        stop=stop,
        targets=targets,
        spot_stop=q["spot"] - sign * distance,
        spot_target=q["spot"] + sign * 2 * distance,
        risk=round((price - stop) * q["lot"] + cost(q, price, stop), 2),
    )


def cost(q, entry, exit_price):
    bse = q["venue"] == "BSE"
    return sum(
        charges(p * q["lot"], buy, True, bse)
        for p, buy in ((entry, True), (exit_price, False))
    )


def size(r, settings, exposure=0, used=0, loss=0):
    capital = settings.get("capital", 0)
    budget = min(settings.get("risk", 0), settings.get("daily", 0) - exposure - loss)
    per = r["risk"] + r["entry"] * 0.012 * r["lot"]
    debit = r["entry"] * r["lot"]
    return max(
        0,
        int(
            min(
                (capital - used)
                / (debit * 1.012 + charges(debit, True, True, r["venue"] == "BSE")),
                budget / per,
                r["aq"] // r["lot"],
                r["bq"] // r["lot"],
            )
        ),
    )


def alert(db, r, event, now, **extra):
    key = uid(r["id"], event, extra.get("level"))
    body = {
        k: r[k]
        for k in (
            "id",
            "k",
            "style",
            "horizon",
            "entry",
            "stop",
            "targets",
            "prob",
            "expires",
            "symbol",
        )
        if k in r
    }
    body.update(event=event, ts=now, **extra)
    db.execute(
        "INSERT OR IGNORE INTO alerts(id,ts,body) VALUES(?,?,?)",
        (key, now, json.dumps(body)),
    )


def save(db, r):
    db.execute(
        """INSERT INTO trials VALUES(?,?,?,?,?,?,?) ON CONFLICT(id) DO UPDATE SET
            state=excluded.state,body=excluded.body,deadline=excluded.deadline""",
        (
            r["id"],
            r["k"],
            r["family"],
            r["state"],
            r["start"],
            r["deadline"],
            json.dumps(r, allow_nan=False),
        ),
    )


def advance(db, r, q, now):
    """A decision cannot fill from its own quote. Keep scoring after early exit."""
    deadline = r["deadline"]
    if r["state"] == "pending" and now > r["expires"]:
        r.update(state="missed")
        return
    if now > deadline + MAX_AGE:
        r.update(state="gap", gap_reason="deadline quote missing")
        if "net" not in r:
            r["reason"] = r["gap_reason"]
        return
    if not q or q["ts"] <= r["last"] or not valid(q, now, r["age"]):
        return
    if r["state"] == "pending":
        if (
            q.get("exit_only")
            or q["source"] != r.get("source", q["source"])
            or q["ts"] <= r["start"]
            or q["ask"] > r["entry"] * 1.01
            or q["bid"] <= r["stop"]
            or now >= deadline
            or q["ask"] / q["bid"] > (1.02 if r["index"] else 1.05)
        ):
            return
        r.update(
            state="open",
            fill=q["ask"] * 1.0005,
            fill_source=q["source"],
            last=q["ts"],
            trailing=r["stop"],
            stress_cost=(q["ask"] - q["bid"]) * r["lot"],
            hits=[],
            last_seen=now,
        )
        return
    if now - r["last_seen"] > max(10, r["age"] * 2) or q["source"] != r.get(
        "fill_source", q["source"]
    ):
        r["gap"] = True
        r.setdefault("gap_reason", "source changed" if q["source"] != r.get("fill_source", q["source"])
                     else "quote interruption")
    r.update(last=q["ts"], last_seen=now)
    bid = q["bid"]
    sign = 1 if r["side"] == "CE" else -1
    if not r.get("broken"):
        if bid <= r["stop"]:
            r["broken"] = True
        for i, target in enumerate(r["targets"], 1):
            if bid >= target and i not in r["hits"]:
                r["hits"].append(i)
                if r.get("selected") and r["mode"] == "forward" and "net" not in r:
                    alert(db, r, "Paper TP" + str(i), now)
    if "net" not in r:
        reason = None
        if bid <= r["trailing"]:
            reason = "protective stop"
        elif r["method"] == "underlying":
            if sign * (q["spot"] - r["spot_stop"]) <= 0:
                reason = "underlying invalidated"
            elif sign * (q["spot"] - r["spot_target"]) >= 0:
                reason = "underlying target"
        elif r["hits"]:
            policy = r["policy"]
            if (
                policy == "book"
                or (policy == "fixed" and 2 in r["hits"])
                or 3 in r["hits"]
            ):
                reason = "target"
            elif policy in ("breakeven", "trail", "adaptive"):
                level = r["fill"] + cost(q, r["fill"], bid) / r["lot"] + 0.001 * bid
                if policy != "breakeven":
                    level = max(
                        level,
                        bid
                        - (r["entry"] - r["stop"]) * (0.75 if policy == "trail" else 1),
                    )
                r["trailing"] = round(max(r["trailing"], level), 2)
        if reason or now >= deadline:
            px = bid * 0.9995
            net = (px - r["fill"]) * r["lot"] - cost(q, r["fill"], px)
            r.update(
                execution_verified=not r.get("gap", False),
                net=round(net, 2),
                exit=px,
                exit_time=now,
                reason=reason or "time",
                r=net / r["risk"],
                stress=(net - r["stress_cost"] - px * r["lot"] * 0.001) / r["risk"],
            )
            if r.get("selected") and r["mode"] == "forward":
                alert(db, r, "Paper exit", now, price=round(px, 2))
    if now >= deadline:
        labels = dict(
            direction=int(sign * (q["spot"] - r["spot"]) > 0),
            premium=int(bid > r["entry"]),
            stop=int(bool(r.get("broken"))),
            profit=int(r["net"] > 0),
        )
        labels.update({f"tp{i}": int(i in r["hits"]) for i in (1, 2, 3)})
        r.update(state="gap" if r.get("gap") else "closed", end=now, labels=labels)


def history(db, family):
    return read(
        db,
        "SELECT body FROM trials WHERE family=? AND state='closed' ORDER BY deadline",
        (family,),
    )


def gate(db, family, rows, now):
    prev = db.execute(
        "SELECT suspended,body FROM gates WHERE family=?", (family,)
    ).fetchone()
    suspended = prev[0] if prev else 0
    data = [
        dict(
            id=r["id"],
            day=r["day"],
            eligible=True,
            mode=r["mode"],
            start=r["start"],
            end=r["end"],
            r=r["r"],
            stress=r["stress"],
            prob=r["prob"]["profit"],
            base=r["base"]["profit"],
        )
        for r in rows
        if "profit" in r["prob"] and r["stream"] == "live"
    ]
    # Freeze a chronological discovery cohort if no executable historical archive exists.
    # It must never be counted again as subsequent forward evidence.
    data.sort(key=lambda d: d["end"])
    history_days = set()
    n = 0
    end = 0
    for d in data:
        if d["mode"] == "history" or n < 150 or len(history_days) < 20:
            d["mode"] = "history"
            history_days.add(d["day"])
            n += 1
            end = d["end"]
    for d in data:
        if d["mode"] == "forward" and (d["day"] in history_days or d["start"] <= end):
            d["eligible"] = False
    result = qualify(
        data,
        suspended,
        variants=max(
            72 * 5, db.execute("SELECT count(*) FROM gates").fetchone()[0] * 3
        ),
    )
    if prev and json.loads(prev[1])["qualified"] and not result["qualified"]:
        suspended = now
    db.execute(
        "INSERT OR REPLACE INTO gates VALUES(?,?,?)",
        (family, suspended, json.dumps(result)),
    )
    return result


def observe(db, now):
    """Grade forecasts on exchange time even if unfilled. No simulated profit."""
    for row in db.execute(
        "SELECT * FROM forecasts WHERE state='waiting' AND deadline<=?", (now,)
    ).fetchall():
        r = json.loads(row["body"])
        deadline = row["deadline"]
        future = read(
            db,
            "SELECT body FROM ticks WHERE k=? AND ts BETWEEN ? AND ? AND received<=? ORDER BY ts LIMIT 1",
            (
                row["k"],
                deadline,
                deadline + min(60, (deadline - r["start"]) * 0.1),
                now,
            ),
        )
        if not future and now < deadline + 900:
            continue
        status = "unknown"
        if (
            future
            and future[0]["source"] == r["source"]
            and abs(future[0]["spot_ts"] - future[0]["ts"]) <= 5
        ):
            end = future[0]
            sign = 1 if r["side"] == "CE" else -1
            r["labels"] = dict(
                direction=int(sign * (end["spot"] - r["spot"]) > 0),
                premium=int(end["bid"] > r["entry"]),
            )
            status = "observed"
        db.execute(
            "UPDATE forecasts SET state=?,body=? WHERE id=?",
            (status, json.dumps(r), row["id"]),
        )


def propose(db, series, now, style, mode, role, settings):
    q = series[-1]
    close = cutoff(now)
    out = []
    for horizon in HORIZONS:
        seconds = close - now if horizon == "close" else horizon * 60
        if seconds < 30 or now + seconds > close:
            continue
        age = 2 if horizon == 5 else MAX_AGE
        stream = "live" if valid(q, now, age) else "delayed"
        x, regime, boundary = features(series, q["side"], seconds)
        event = uid(q["k"], style, horizon, now)
        # Never train a SENSEX direction model on stock or NIFTY observations.
        # Keep old pooled evidence visible, outside the new qualification cohorts.
        scope = q["symbol"] if q["index"] else "stocks"
        model = VERSION + "-" + scope
        group = "/".join(map(str, (model, stream, q["side"], style, horizon, role)))
        observations = read(
            db,
            "SELECT body FROM forecasts WHERE family=? AND state='observed' ORDER BY deadline DESC LIMIT 500",
            (group,),
        )
        directional = score(observations[::-1], x) if observations else None
        for policy in (*EXITS, *SINGLES):
            method = policy if policy in EXITS else "adaptive"
            family = "/".join(
                map(
                    str,
                    (
                        model,
                        "index" if q["index"] else "stock",
                        stream,
                        q["side"],
                        style,
                        horizon,
                        policy,
                        role,
                    ),
                )
            )
            rows = history(db, family)
            prediction = score(rows, x)
            if directional:
                for field in ("prob", "base", "methods", "counts"):
                    for label in ("direction", "premium"):
                        if label in directional[field]:
                            prediction[field][label] = directional[field][label]
            levels = plan(q, x, method)
            gateinfo = gate(db, family, rows, now)
            setup = uid(q["symbol"], q["side"], int(now // 300))
            r = dict(
                **q,
                **levels,
                **prediction,
                setup=setup,
                id=uid(family, q["k"], now),
                family=family,
                mode=mode,
                method=method,
                policy=policy,
                role=role,
                style=style,
                horizon=horizon,
                day=clock(now).date().isoformat(),
                stream=stream,
                x=x,
                regime=regime,
                boundary=boundary,
                state="pending",
                start=now,
                last=q["ts"],
                age=age,
                expires=now + min(seconds / 4, 60),
                deadline=now + seconds,
                qualified=gateinfo["qualified"],
                reasons=gateinfo["reasons"],
            )
            r["lots"] = size(r, settings, *settings.get("usage", (0, 0, 0)))
            if policy == "adaptive":
                obs = {
                    k: r[k]
                    for k in (
                        "side",
                        "spot",
                        "entry",
                        "start",
                        "source",
                        "prob",
                        "base",
                        "x",
                        "day",
                        "mode",
                    )
                }
                db.execute(
                    "INSERT OR IGNORE INTO forecasts VALUES(?,?,?,?,'waiting',?)",
                    (event, q["k"], group, r["deadline"], json.dumps(obs)),
                )
            comparable = [s for s in rows if s["regime"] == regime]
            regime_r = (
                mean(s["r"] for s in comparable[-50:]) if len(comparable) >= 30 else 0
            )
            r["grade"] = 0.75 * (r["expected"] or 0) / r["risk"] + 0.25 * regime_r
            save(db, r)
            out.append(r)
    return out


def ingest(db, quotes, now, mode="forward", session=True, *, backlog=()):
    """One chronological batch. Never release signals from a historical replay."""
    if not math.isfinite(now):
        raise ValueError("invalid receipt time")
    settings = get(db, "settings", {})
    settings["usage"] = exposure(db, now)
    pool = defaultdict(list)
    paths = defaultdict(list)
    quotes = list(quotes)
    for received, batch in backlog:
        if received > now:
            continue
        for q in _archive(db, batch, received):
            paths[q["k"]].append((received, q))
    for q in _archive(db, quotes, now):
        paths[q["k"]].append((now, q))
    for q in quotes:
        path = paths.get(q["k"])
        if path and path[-1][1] is q and not q.get("exit_only"):
            pool[q["k"]] = q
    observe(db, now)
    from . import index_experiments as experiments
    outcomes = {}
    placeholders = ",".join("?" for _ in paths) or "NULL"
    for r in read(db, f"""SELECT body FROM trials WHERE state IN ('pending','open')
            AND (state='pending' OR deadline < ? OR k IN ({placeholders}))""",
            (now - MAX_AGE, *paths)):
        if (r["k"] in paths or now > r["deadline"] + MAX_AGE
                or (r["state"] == "pending" and now > r["expires"])):
            before = r["state"], r["last"]
            advance_path(db, r, paths[r["k"]], now)
            if before == (r["state"], r["last"]):
                continue
            if before[0] == r["state"]:
                # Keep the active/state indexes untouched for a price update.
                db.execute("UPDATE trials SET body=? WHERE id=?",
                           (json.dumps(r, allow_nan=False), r["id"]))
            else:
                save(db, r)
            if r["state"] in ("closed", "missed", "gap") and experiments.eligible(r):
                outcomes[r["id"]] = r
    experiments.record(db, now, outcomes=outcomes)
    if session:
        _signals(db, pool, now, settings, mode)


def advance_path(db, r, path, now):
    """Use receipt order for paper evidence. Never issue a late alert from a backlog."""
    for received, q in path:
        if received <= r["start"] or received < r.get("last_seen", 0):
            continue
        if received < now and r.get("selected") and not valid(q, now, r["age"]):
            r["selected"] = False
            try:
                advance(db, r, q, received)
            finally:
                r["selected"] = True
        else:
            advance(db, r, q, received)
        if r["state"] not in ("pending", "open"):
            return
    advance(db, r, None, now)


def _archive(db, quotes, now):
    for q in quotes:
        if not (
            0 < q["ts"] <= now
            and 0 < q["spot_ts"] <= now
            and q["spot"] > 0
            and q["lot"] > 0
            and 0 < q["bid"] < q["ask"]
            and min(q["aq"], q["bq"]) > 0
        ):
            continue
        if any(isinstance(v, float) and not math.isfinite(v) for v in q.values()):
            continue
        last = db.execute("SELECT max(ts) FROM ticks WHERE k=?", (q["k"],)).fetchone()[
            0
        ]
        if last and q["ts"] <= last:
            continue
        db.execute(
            "INSERT INTO ticks VALUES(?,?,?,?)", (q["k"], q["ts"], now, json.dumps(q))
        )
        yield q


def _signals(db, pool, now, settings, mode):
    if (
        clock(now).weekday() >= 5
        or (clock(now).hour, clock(now).minute) < (9, 15)
        or now >= cutoff(now)
    ):
        return
    candidates = defaultdict(list)
    for q in pool.values():
        if (
            not q["volume"]
            or q["iv"] <= 0
            or q["remaining"] < 60
            or q.get("blocked")
            or q["bid"] <= 0.1
        ):
            continue
        if q["ask"] / q["bid"] > (1.02 if q["index"] else 1.05):
            continue
        series = read(
            db,
            "SELECT body FROM ticks WHERE k=? AND ts>=? AND json_extract(body,'$.exit_only') IS NULL ORDER BY ts DESC LIMIT 24",
            (q["k"], now - 2400),
        )[::-1]
        for i in range(len(series) - 1, 0, -1):
            if (
                series[i - 1]["source"] != q["source"]
                or series[i]["ts"] - series[i - 1]["ts"] > 600
            ):
                series = series[i:]
                break
        if len(series) < 5:
            continue
        x, regime, boundary = features(series, q["side"], 300)
        if x["trend"] <= 0 or x["momentum"] <= 0:
            continue
        if x["breakout"] > 0 and x["volume"] > 0 and x["pressure"] > 0:
            style = "confirmed"
        elif -0.002 <= x["breakout"] <= 0:
            style = "aggressive"
        else:
            continue
        quality = (x["spread"] + abs(0.5 - x["delta"]) * 0.05, -q["volume"])
        candidates[(q["symbol"], q["side"], style)].append((quality, series))
    from . import index_experiments as experiments
    comparisons = []
    for (symbol, side, style), choices in candidates.items():
        tag = f"cooldown:{symbol}:{side}:{style}"
        if now - get(db, tag, 0) < 60:
            continue
        choices.sort(key=lambda item: item[0])
        trials = propose(db, choices[0][1], now, style, mode, "original", settings)
        if not trials:
            continue
        put(db, tag, now)
        if settings.get("capital") and any(not r["lots"] for r in trials):
            for _, alt in choices[1:]:
                q = alt[-1]
                x, *_ = features(alt, side, 300)
                if size({**q, **plan(q, x, "adaptive")}, settings, *settings["usage"]):
                    trials += propose(
                        db, alt, now, style, mode, "alternative", settings
                    )
                    break
        # Freeze a shadow selection before its outcome. Require independent selector evidence.
        live = [r for r in trials if r["stream"] == "live" and r["role"] == "original"]
        if not live:
            continue
        comparisons.extend(r for r in live if experiments.eligible(r))
        eligible = [
            r
            for r in trials
            if r["stream"] == "live"
            and r["lots"]
            and (r["expected"] or 0) > 0
            and r["methods"].get("profit") in ("logistic", "boosted")
            and r["regime"] != "uncertain"
            and (r["policy"] in EXITS or r["lots"] == 1)
            and r["qualified"]
            and r["grade"] > 0
            and (symbol not in ("NIFTY", "SENSEX") or
                 (r["style"] == "confirmed" and r["regime"] == ("up" if side == "CE" else "down")
                  and r["methods"].get("direction") in ("logistic", "boosted")
                  and r["prob"].get("direction", 0) > max(.5, r["base"].get("direction", 0))))
        ]
        best = max(eligible or live, key=lambda r: r["grade"])
        best["selected"] = True
        selector = "/".join(best["family"].split("/")[:5]) + "/selector"
        prior = read(
            db,
            "SELECT body FROM trials INDEXED BY results WHERE state='closed' AND family GLOB ? AND json_extract(body,'$.selected')=1",
            (selector.rsplit("/", 1)[0] + "/*",),
        )
        verified = gate(db, selector, prior, now)
        best["buy"] = bool(
            eligible
            and verified["qualified"]
            and mode == "forward"
            and best["methods"].get("profit") in ("logistic", "boosted")
            and not best.get("blocked")
            and valid(best, time.time(), best["age"])
            and not get(db, "paused", False)
        )
        if best["buy"] and symbol in ("NIFTY", "SENSEX"):
            from .index_decision import confirmed
            best["buy"] = confirmed(best)
        if not verified["qualified"]:
            best["reasons"] += ["Selector: " + s for s in verified["reasons"]]
        save(db, best)
        if mode == "forward":
            alert(db, best, "BUY" if best["buy"] else "Watch only", now)
    experiments.record(db, now, comparisons)


def exposure(db, now):
    risk = used = loss = 0
    for trade in read(db, "SELECT body FROM trades"):
        if trade["status"] == "entered":
            risk += (
                trade["qty"] * max(0, trade["price"] - trade["stop"]) + trade["cost"]
            )
            used += trade["price"] * trade["qty"]
        elif (
            trade["status"] == "exited"
            and clock(trade["closed"]).date() == clock(now).date()
        ):
            loss += max(0, -trade["pnl"])
    return risk, used, loss
