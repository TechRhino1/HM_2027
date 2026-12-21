"""Personal journal and private notification channel. No trading commands."""

import json
import math
import os
import time
import requests

from .option_forecast import metrics
from .option_lab import (
    get,
    put,
    read,
    clock,
    alert,
    exposure,
    uid,
    charges,
    valid,
    session_current,
    session_window,
    size,
)
from .option_brokers import BASE
from .index_decision import INDEX, personal_choice, paper_report
from .index_experiments import snapshot as experiment_snapshot


def number(n):
    n = float(n)
    if not math.isfinite(n) or not 0 < n <= 1e10:
        raise ValueError("Enter a finite positive amount")
    return n


def action(db, data, now):
    key = data.get("id")
    cmd = data["action"]
    if cmd == "settings":
        risk = {k: number(data[k]) for k in ("capital", "risk", "daily")}
        if not risk["risk"] <= risk["daily"] <= risk["capital"]:
            raise ValueError("Check risk, daily limit and capital")
        risk.update(
            telegram=data.get("telegram") is True,
            watch=data.get("watch") is True,
            symbols=str(data.get("symbols", "")).upper()[:500],
            style=data.get("style", ""),
            horizon=str(data.get("horizon", "")),
            sound=bool(data.get("sound")),
            desktop=bool(data.get("desktop")),
        )
        put(db, "settings", risk)
        return
    found = read(db, "SELECT body FROM trials WHERE id=?", (key,))
    if not found or cmd not in ("entered", "skipped", "exited"):
        raise ValueError("Unknown signal or action")
    r = found[0]
    previous = read(db, "SELECT body FROM trades WHERE id=?", (key,))
    old = previous[0] if previous else None
    if old and old["status"] == cmd:
        return
    if old and (old["status"] != "entered" or cmd != "exited"):
        raise ValueError("Already recorded")
    if cmd == "exited":
        if not old:
            raise ValueError("Entry required")
        px = number(data["price"])
        fees = sum(
            charges(p * old["qty"], buy, True, r["venue"] == "BSE")
            for p, buy in ((old["price"], True), (px, False))
        )
        trade = {
            **old,
            "status": cmd,
            "exit": px,
            "closed": now,
            "pnl": round((px - old["price"]) * old["qty"] - fees, 2),
        }
    else:
        if not r.get("buy") or now > r["expires"] + 900:
            raise ValueError("Only recent buy alerts can be recorded")
        trade = {
            k: r[k]
            for k in (
                "id",
                "k",
                "style",
                "symbol",
                "horizon",
                "stop",
                "targets",
                "prob",
                "expires",
                "entry",
                "deadline",
                "policy",
            )
        }
        trade.update(status=cmd, time=now)
        if cmd == "entered":
            price, qty = number(data["price"]), number(data["qty"])
            if qty % r["lot"]:
                raise ValueError("Use whole lots in units")
            fees = sum(
                charges(p * qty, buy, True, r["venue"] == "BSE")
                for p, buy in ((price, True), (r["stop"], False))
            )
            trade.update(
                price=price,
                qty=int(qty),
                cost=fees,
                risk=round(max(0, price - r["stop"]) * qty + fees, 2),
                trailing=r["stop"],
                broker="manual",
            )
    db.execute("INSERT OR REPLACE INTO trades VALUES(?,?)", (key, json.dumps(trade)))


def monitor(db, quotes, now):
    for t in read(
        db, "SELECT body FROM trades WHERE json_extract(body,'$.status')='entered'"
    ):
        q = quotes.get(t["k"])
        if not q or not valid(q, now):
            if now - t.get("mark_at", t["time"]) > 30:
                alert(db, t, "Position quote stale", now)
            continue
        px = q["bid"]
        t.update(
            mark=px,
            mark_at=q["ts"],
            floating=round((px - t["price"]) * t["qty"] - t["cost"], 2),
        )
        if px <= t["trailing"]:
            alert(db, t, "Stop crossed · verify manually", now, price=px)
        if now >= t["deadline"]:
            alert(db, t, "Time exit due", now)
        for i, level in enumerate(t["targets"], 1):
            if px >= level:
                alert(db, t, "TP" + str(i) + " reached", now, price=px)
                if t["policy"] in ("trail", "adaptive", "breakeven"):
                    stop = t["price"] + t["cost"] / t["qty"]
                    if t["policy"] != "breakeven":
                        stop = max(stop, px - (t["entry"] - t["stop"]))
                    if round(stop, 2) > t["trailing"]:
                        t["trailing"] = round(stop, 2)
                        alert(db, t, "Suggested stop", now, level=t["trailing"])
        db.execute("UPDATE trades SET body=? WHERE id=?", (json.dumps(t), t["id"]))


def enabled(a, settings):
    if a["event"].startswith("Paper"):
        return bool(settings.get("watch"))
    if a["event"] not in ("BUY", "Watch only"):
        return True
    if a["event"] == "Watch only" and not settings.get("watch"):
        return False
    names = settings.get("symbols", "").replace(",", " ").split()
    return (not names or a["symbol"] in names) and all(
        not settings.get(k) or str(a[k]) == str(settings[k])
        for k in ("style", "horizon")
    )


def visible(db, a, now):
    if a["event"] not in ("BUY", "Watch only"):
        return True
    if now >= a["expires"]:
        return False
    if a["event"] != "BUY":
        return True
    row = read(db, "SELECT body FROM trials WHERE id=?", (a["id"],))[0]
    return actionable(db, row, now)


def actionable(db, r, now):
    if (
        not r.get("buy")
        or now >= r["expires"]
        or r["state"] not in ("pending", "open")
        or "net" in r
    ):
        return False
    if not session_current(db, now) or get(db, "paused", False) or r.get("lots", 0) < 1:
        return False
    if r.get("symbol") in INDEX and personal_choice(db, now)[0] != r["id"]:
        return False
    q = read(db, "SELECT body FROM ticks WHERE k=? ORDER BY ts DESC LIMIT 1", (r["k"],))
    if not q or not valid(q[0], now, r["age"]):
        return False
    q = q[0]
    if (
        size(
            {**r, "aq": q["aq"], "bq": q["bq"]},
            get(db, "settings", {}),
            *exposure(db, now),
        )
        < r["lots"]
    ):
        return False
    return (
        not q.get("blocked")
        and q["source"] == r["source"]
        and q["ask"] <= r["entry"] * 1.01
        and q["bid"] > r["stop"]
        and q["ask"] / q["bid"] <= (1.02 if r["index"] else 1.05)
        and not db.execute(
            "SELECT 1 FROM trades WHERE id=? OR (json_extract(body,'$.k')=? AND json_extract(body,'$.status')='entered')",
            (r["id"], r["k"]),
        ).fetchone()
    )


def overview(db, now):
    settings = get(db, "settings", {})
    cards = read(
        db,
        """SELECT body FROM trials WHERE json_extract(body,'$.mode')='forward'
        AND (json_extract(body,'$.selected')=1 OR json_extract(body,'$.policy')='adaptive')
        ORDER BY start DESC LIMIT 120""",
    )
    # The global history window can fill with stock trials in one scan.
    # Include current index plans even if they fall outside that window.
    pinned = read(
        db,
        """SELECT body FROM trials WHERE state IN ('pending','open')
        AND (k GLOB 'NSE:NIFTY:*' OR k GLOB 'BSE:SENSEX:*')
        AND start BETWEEN ? AND ? AND json_extract(body,'$.mode')='forward'
        AND (json_extract(body,'$.selected')=1 OR json_extract(body,'$.policy')='adaptive')
        ORDER BY start DESC""",
        (now - 60, now),
    )
    cards = list({r["id"]: r for r in pinned + cards}.values())
    for r in cards:
        r["available"] = actionable(db, r, now)
        if r["available"]:
            r["valid_until"] = min(
                r["expires"],
                db.execute("SELECT max(ts) FROM ticks WHERE k=?", (r["k"],)).fetchone()[
                    0
                ]
                + r["age"],
            )
    accounts = {name: get(db, "account:" + name, {}) for name in BASE}
    for name, a in accounts.items():
        a["ok"] = bool(a.get("ok") and 0 <= now - a.get("at", 0) < 120)
        if a.get("scope") != uid(
            name, os.getenv("HM_" + name.upper() + "_ACCOUNT", "")
        ):
            accounts[name] = {}
    records = read(db, "SELECT body FROM trades ORDER BY rowid DESC LIMIT 100")
    fills = [
        f
        for f in read(db, "SELECT body FROM fills ORDER BY rowid DESC LIMIT 100")
        if f["scope"] == accounts[f["broker"]].get("scope")
    ]
    events = [
        {**json.loads(row[1]), "seq": row[0]}
        for row in db.execute("SELECT seq,body FROM alerts ORDER BY seq DESC LIMIT 60")
    ]
    choice, reason = personal_choice(db, now)
    if choice and not any(r["available"] and r["id"] == choice for r in cards):
        reason = "Quote, risk or entry check failed"
    health = get(db, "health", {})
    feed = get(db, "index_feed", {})
    if not session_current(db, now):
        status = "Closed" if not session_window(now) or health.get("session") == "Closed" else "Session unverified"
        health.update(session=status, fresh=0, books=0, symbol="")
        feed = dict(status=status, books={})
        reason = status
    elif not 0 <= now - feed.get("at", 0) <= 10:
        feed = dict(status="Waiting for fresh books", books={})
    return dict(
        settings=settings,
        index_wait=reason,
        index_paper=get(db, "index_paper", {}),
        index_experiments=experiment_snapshot(db),
        cards=cards,
        accounts=accounts,
        fills=fills,
        trades=records,
        health=health,
        index_feed=feed,
        usage=exposure(db, now),
        performance=get(db, "performance", {}),
        forecasts=get(db, "forecast_metrics", {}),
        events=[a for a in events if enabled(a, settings) and visible(db, a, now)],
        telegram=get(db, "telegram", "Off"),
        counts=dict(db.execute("SELECT state,count(*) FROM trials GROUP BY state")),
    )


def performance(db):
    from collections import defaultdict

    paper = paper_report(db, time.time())

    groups = defaultdict(list)
    for r in read(db, "SELECT body FROM trials WHERE state='closed' ORDER BY deadline"):
        groups[r["mode"] + "/" + r["family"]].append(r)
    summary = {}
    for key, rows in groups.items():
        returns = [r["net"] for r in rows]
        peak = equity = dd = 0
        for value in returns:
            equity += value
            peak = max(peak, equity)
            dd = max(dd, peak - equity)
        summary[key] = dict(
            n=len(rows),
            net=round(equity, 2),
            drawdown=round(dd, 2),
            scores=metrics(rows),
            selected=round(sum(r["net"] for r in rows if r.get("selected")), 2),
        )
    forecasts = defaultdict(list)
    for family, body in db.execute(
        "SELECT family,body FROM forecasts WHERE state='observed'"
    ):
        r = json.loads(body)
        forecasts[r["mode"] + "/" + family].append(r)
    scores = {
            name: dict(
                n=len(rows),
                scores=metrics(rows),
                direction=sum(r["labels"]["direction"] for r in rows) / len(rows),
                premium=sum(r["labels"]["premium"] for r in rows) / len(rows),
            )
            for name, rows in forecasts.items()
        }
    # Do all expensive reads and calculations before acquiring the write lock.
    put(db, "index_paper", paper)
    put(db, "forecast_metrics", scores)
    put(db, "performance", summary)


def telegram_call(method, **args):
    url = (
        "https://api.telegram.org/bot"
        + os.environ["HM_INDIA_TELEGRAM_TOKEN"]
        + "/"
        + method
    )
    resp = requests.post(url, json=args, allow_redirects=False, timeout=5).json()
    if not resp.get("ok"):
        raise ValueError("Telegram unavailable")
    return resp["result"]


def telegram(db, now):
    settings = get(db, "settings", {})
    owner = os.getenv("HM_INDIA_TELEGRAM_OWNER", "")
    if not (
        settings.get("telegram")
        and owner.isdigit()
        and os.getenv("HM_INDIA_TELEGRAM_TOKEN")
    ):
        if get(db, "telegram") != "Off":
            put(db, "telegram", "Off")
        return
    db.execute("UPDATE alerts SET sent=1 WHERE sent=0 AND ts<?", (now - 60,))
    db.commit()
    for seq, raw in db.execute(
        "SELECT seq,body FROM alerts WHERE sent=0 ORDER BY seq LIMIT 15"
    ).fetchall():
        a = json.loads(raw)
        if (
            0 <= time.time() - a["ts"] <= 60
            and enabled(a, settings)
            and visible(db, a, time.time())
        ):
            prob = a["prob"].get("profit")
            msg = (
                f"{a['event']} · {a['style']} · {a['horizon']}\n{a['k']}\n"
                f"Entry ₹{a['entry']} · TP {a['targets']} · SL ₹{a['stop']}\n"
                f"Net profit probability {format(prob, '.1%') if prob is not None else 'collecting'}"
                f"\n{clock(a['ts']):%H:%M:%S} IST · manual execution"
            )
            if a.get("level") or a.get("price"):
                msg += f" · ₹{a.get('level') or a.get('price')}"
            kw = {}
            if a["event"] == "BUY":
                signal = read(db, "SELECT body FROM trials WHERE id=?", (a["id"],))[0]
                book_ts = db.execute(
                    "SELECT max(ts) FROM ticks WHERE k=?", (a["k"],)
                ).fetchone()[0]
                limit = min(a["expires"], book_ts + signal["age"])
                msg += f" · quote {clock(book_ts):%H:%M:%S} · recheck by {clock(limit):%H:%M:%S}"
                kw["reply_markup"] = {
                    "inline_keyboard": [
                        [
                            {"text": c.title(), "callback_data": c + " " + a["id"]}
                            for c in ("entered", "skipped", "exited")
                        ]
                    ]
                }
            telegram_call("sendMessage", chat_id=owner, text=msg, **kw)
        db.execute("UPDATE alerts SET sent=1 WHERE seq=?", (seq,))
        db.commit()
    for u in telegram_call(
        "getUpdates",
        offset=get(db, "offset", 0),
        timeout=0,
        allowed_updates=["message", "callback_query"],
    ):
        cb = u.get("callback_query", {})
        m = cb.get("message") or u.get("message", {})
        sender = (cb or m).get("from", {}).get("id")
        if (
            str(sender) == owner == str(m.get("chat", {}).get("id"))
            and now - m.get("date", 0) < 86400
        ):
            try:
                parts = (cb.get("data") or m.get("text", "")).lstrip("/").split()
                cmd, key = parts[:2]
                if cmd not in ("entered", "skipped", "exited"):
                    raise ValueError()
                if cb:
                    telegram_call("answerCallbackQuery", callback_query_id=cb["id"])
                if cb and cmd != "skipped":
                    msg = f"Record only. Send /{cmd} {key} PRICE" + (
                        " UNITS" if cmd == "entered" else ""
                    )
                    put(db, "pending:" + key, [cmd, now + 180])
                else:
                    if cmd != "skipped":
                        pending = get(db, "pending:" + key, ["", 0])
                        if pending[0] != cmd or pending[1] < now:
                            raise ValueError()
                    action(
                        db,
                        dict(
                            action=cmd,
                            id=key,
                            price=parts[2] if len(parts) > 2 else None,
                            qty=parts[3] if len(parts) > 3 else None,
                        ),
                        now,
                    )
                    msg = "Journal updated. No order sent."
            except (ValueError, KeyError, TypeError):
                msg = "Unable to record. Check the signal and details in HM."
            telegram_call("sendMessage", chat_id=owner, text=msg)
        put(db, "offset", u["update_id"] + 1)
    put(db, "telegram", "Connected")
