"""Explicit read operations only. Credentials stay in process environment."""

import json
import os
import time
from datetime import datetime
from urllib.parse import quote
import requests
import threading
from .option_lab import IST, uid, clock, get, put, read, valid

BASE = {
    "Upstox": "https://api.upstox.com/v2",
    "Dhan": "https://api.dhan.co/v2",
    "Groww": "https://api.groww.in/v1",
}
_local = threading.local()


def request(name, path, params=None, body=None):
    token = os.environ["HM_" + name.upper() + "_TOKEN"]
    headers = {
        "Authorization": "Bearer " + token,
        "X-API-VERSION": "1.0",
        "Accept": "application/json",
    }
    if name == "Dhan":
        headers = {"access-token": token, "client-id": os.environ["HM_DHAN_CLIENT_ID"]}
    if body is not None and (name, path) != ("Dhan", "/marketfeed/quote"):
        raise ValueError("Unsupported operation")
    send = requests.request
    if name == "Upstox" and path == "/market-quote/quotes":
        # Keep TLS connections warm without sharing sessions between threads.
        if not hasattr(_local, "quotes"):
            _local.quotes = requests.Session()
        send = _local.quotes.request
    res = send(
        "POST" if body else "GET",
        BASE[name] + path,
        headers=headers,
        params=params,
        json=body,
        allow_redirects=False,
        timeout=4,
    )
    if res.status_code != 200:
        raise ValueError("Broker data unavailable")
    data = res.json()
    if (
        isinstance(data, dict)
        and str(data.get("status", "success")).lower() != "success"
    ):
        raise ValueError("Broker declined read")
    return (
        data.get("data", data.get("payload", data)) if isinstance(data, dict) else data
    )


def stamp(value):
    try:
        t = float(value)
        return t / 1000 if t > 1e11 else t
    except (ValueError, TypeError):
        dt = datetime.fromisoformat(str(value))
        return (dt if dt.tzinfo else dt.replace(tzinfo=IST)).timestamp()


def book(name, raw):
    if name == "Groww":
        bid, ask, bq, aq = map(
            raw.get, ("bid_price", "offer_price", "bid_quantity", "offer_quantity")
        )
    else:
        b, a = raw["depth"]["buy"][0], raw["depth"]["sell"][0]
        bid, ask, bq, aq = b["price"], a["price"], b["quantity"], a["quantity"]
    return dict(
        bid=float(bid),
        ask=float(ask),
        bq=int(bq),
        aq=int(aq),
        ts=stamp(raw.get("timestamp") or raw.get("last_trade_time")),
    )


def quotes(name, items):
    # Dated mappings bind exchange symbols to provider identifiers. Never infer expiry from a ticker.
    if name == "Upstox":
        data = request(
            name, "/market-quote/quotes", {"instrument_key": ",".join(items)}
        )
        return {str(r["instrument_token"]): r for r in data.values()}
    if name == "Dhan":
        body = {}
        for k in items:
            seg, sid = k.split("|")
            body.setdefault(seg, []).append(int(sid))
        data = request(name, "/marketfeed/quote", body=body)
        return {
            seg + "|" + sid: r
            for seg, entries in data.items()
            for sid, r in entries.items()
        }
    return {
        k: request(
            name,
            "/live-data/quote",
            dict(zip(("exchange", "segment", "trading_symbol"), k.split("|"))),
        )
        for k in items
    }


_last_background_quote = 0.0


def refresh(root, rows, *, dedicated=False):
    global _last_background_quote
    from .option_instruments import catalogue

    status = {}
    path = root / "broker-instruments.json"
    config = json.loads(path.read_text(encoding="utf8")) if path.is_file() else {}
    for name in BASE:
        if not os.getenv("HM_" + name.upper() + "_TOKEN"):
            status[name] = "Not connected"
            continue
        if name == "Upstox":
            # Dedicated index polling uses up to 1,200 calls per 30 min.
            # Limit the rotating pool to 600 more (2,000 total allowed).
            if dedicated:
                status[name] = "Separate index feed"
                continue
            if time.monotonic() - _last_background_quote < 3:
                status[name] = "Waiting for next batch"
                continue
            _last_background_quote = time.monotonic()
        day = clock(time.time()).date().isoformat()
        try:
            mapping = (
                config[name]
                if config.get("date") == day and name in config
                else catalogue(name, day)
            )
        except (requests.RequestException, ValueError, KeyError, OSError):
            status[name] = "Instrument directory unavailable"
            continue
        pairs = [(q, mapping[q["k"]]) for q in rows if q["k"] in mapping]
        if not pairs:
            status[name] = "No mapped contract"
            continue
        if name == "Groww":
            pairs = pairs[:2]
        try:
            data = quotes(
                name, sorted({p[k] for _, p in pairs for k in ("option", "spot")})
            )
            used = 0
            for q, pair in pairs:
                if pair["lot"] != q["lot"]:
                    continue
                raw = data.get(pair["option"])
                spot = data.get(pair["spot"])
                if not raw or not spot:
                    continue
                newer = {
                    **q,
                    **book(name, raw),
                    "source": name,
                    "kind": "live",
                    "delay": 0,
                    "tick": pair["tick"],
                    "spot": float(spot["last_price"]),
                    "spot_ts": stamp(
                        spot.get("timestamp") or spot.get("last_trade_time")
                    ),
                }
                if valid(newer, time.time()) and (
                    newer["ts"] > q["ts"] or not valid(q, time.time())
                ):
                    q.update(newer)
                    q["broker_id"] = pair["option"]
                    used += 1
            status[name] = "Current" if used else "No fresher aligned book"
        except (ValueError, TypeError, KeyError, IndexError, requests.RequestException):
            status[name] = "Quote unavailable"
    return status


def account(name):
    if name == "Upstox":
        return request(name, "/portfolio/short-term-positions"), request(
            name, "/order/trades/get-trades-for-day"
        )
    if name == "Dhan":
        return request(name, "/positions"), request(name, "/trades")
    positions = request(name, "/positions/user", {"segment": "FNO"})["positions"]
    orders = request(
        name, "/order/list", {"segment": "FNO", "page": 0, "page_size": 50}
    )
    trades = []
    for order in orders["order_list"]:
        oid = quote(str(order["groww_order_id"]), safe="")
        if order.get("filled_quantity", 0):
            data = request(
                name,
                "/order/trades/" + oid,
                {"segment": "FNO", "page": 0, "page_size": 50},
            )
            for t in data["trade_list"]:
                trades.append({**order, **t})
    return positions, trades


def field(row, *keys):
    return next((row[k] for k in keys if row.get(k) is not None), None)


def reconcile(db, payload):
    """Attach an unambiguous fill only once. Leave partial or disputed fills for review."""
    if payload.get("side") not in ("BUY", "SELL"):
        return
    try:
        ts = stamp(payload["time"])
        qty = int(payload["qty"])
        price = float(payload["price"])
    except (ValueError, TypeError):
        return
    entry = payload["side"] == "BUY"
    field_id = "entry_fill" if entry else "exit_fill"
    matches = []
    for row in read(db, "SELECT body FROM trades"):
        if (
            row["status"] == "skipped"
            or row.get(field_id)
            or row.get("scope", payload["scope"]) != payload["scope"]
        ):
            continue
        if row.get("qty") != qty or row.get("k") != payload.get("k"):
            continue
        if abs(row.get("time" if entry else "closed", 0) - ts) > 180:
            continue
        if abs(row.get("price" if entry else "exit", 0) - price) > 0.005:
            continue
        matches.append(row)
    if len(matches) == 1:
        row = matches[0]
        row.update(
            {
                field_id: payload["id"],
                "broker": payload["broker"],
                "scope": payload["scope"],
            }
        )
        payload["linked"] = row["id"]
        db.execute("UPDATE trades SET body=? WHERE id=?", (json.dumps(row), row["id"]))


def sync(db, now):
    for name in BASE:
        prefix = "HM_" + name.upper()
        label = os.getenv(prefix + "_ACCOUNT")
        if not label or not os.getenv(prefix + "_TOKEN"):
            continue
        scope = uid(name, label)
        key = "account:" + name
        old = get(db, key, {})
        try:
            positions, fills = account(name)
            from .option_instruments import catalogue

            directory = catalogue(name, clock(now).date().isoformat()) if fills else {}
            lookup = {v["option"]: k for k, v in directory.items()}
            rows = []
            for p in positions:
                symbol = field(p, "tradingsymbol", "trading_symbol", "tradingSymbol")
                if symbol and symbol.endswith(("CE", "PE")):
                    rows.append(
                        dict(
                            symbol=symbol,
                            qty=field(p, "quantity", "netQty", "net_quantity"),
                            price=field(p, "average_price", "buyAvg", "credit_price"),
                        )
                    )
            for tr in fills:
                tag = field(tr, "trade_id", "exchangeTradeId", "exchange_trade_id")
                symbol = field(tr, "tradingsymbol", "trading_symbol", "tradingSymbol")
                if not tag or not symbol:
                    continue
                ident = uid(scope, str(clock(now).date()), tag)
                payload = dict(
                    broker=name,
                    scope=scope,
                    symbol=symbol,
                    side=field(tr, "transaction_type", "transactionType"),
                    qty=field(tr, "quantity", "tradedQuantity", "trade_quantity"),
                    price=field(
                        tr, "average_price", "tradedPrice", "trade_price", "price"
                    ),
                    time=field(tr, "exchange_timestamp", "exchangeTime", "trade_time"),
                    id=ident,
                )
                provider_id = (
                    tr.get("instrument_token")
                    if name == "Upstox"
                    else str(tr.get("exchangeSegment"))
                    + "|"
                    + str(tr.get("securityId"))
                    if name == "Dhan"
                    else str(tr.get("exchange")) + "|FNO|" + symbol
                )
                if provider_id not in lookup:
                    continue
                payload["k"] = lookup[provider_id]
                prior = read(db, "SELECT body FROM fills WHERE id=?", (ident,))
                if not prior or not prior[0].get("linked"):
                    reconcile(db, payload)
                    db.execute(
                        "INSERT OR REPLACE INTO fills VALUES(?,?)",
                        (ident, json.dumps(payload)),
                    )
            put(db, key, dict(scope=scope, at=now, positions=rows, ok=True))
        except (ValueError, TypeError, KeyError, IndexError, requests.RequestException):
            put(db, key, {**(old if old.get("scope") == scope else {}), "ok": False})
        db.commit()
