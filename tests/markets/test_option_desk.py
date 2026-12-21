"""Controlled path checks are never included in market performance."""

from datetime import datetime
from contextlib import closing
import pytest
from jarvis.markets import (
    option_lab as l,
    option_desk as desk,
    option_brokers as brokers,
)
from jarvis.markets.option_forecast import metrics

T = datetime(2026, 12, 21, 9, 30, tzinfo=l.IST).timestamp()


def quote(t, side="CE", spot=25000, price=100):
    return dict(
        k="NSE:NIFTY:22-Dec-2026:25000:" + side,
        side=side,
        venue="NSE",
        index=True,
        symbol="NIFTY",
        lot=50,
        spot=spot,
        strike=25000,
        expiry="22-Dec-2026",
        source="fixture",
        ts=t,
        spot_ts=t,
        kind="live",
        delay=0,
        bid=price - 0.1,
        ask=price,
        bq=200,
        aq=100,
        volume=int(10000 + t - T),
        oi=5000,
        iv=15,
        skew=1,
        remaining=86400,
    )


@pytest.fixture
def db(tmp_path):
    with closing(l.connect(tmp_path)) as db:
        yield db


def scenario(db, side, style):
    sign = 1 if side == "CE" else -1
    prices = [0, 2, 3, 6, 5 if style == "aggressive" else 9]
    for i, p in enumerate(prices):
        l.ingest(db, [quote(T + i, side, 25000 + sign * p)], T + i)
    return l.read(db, "SELECT body FROM trials")


def test_undated_sensex_is_lookup_only(db):
    leg = dict(bid=100, ask=101, bid_qty=40, ask_qty=40, volume=100, oi=200, iv=15)
    chain = dict(symbol="SENSEX", expiry="24-Dec-2026", lot_size=20, spot=83010,
                 prov=dict(source="bse", kind="unavailable", as_of=None),
                 rows=[dict(strike=83000, call=leg, put=leg)])
    assert not l.snapshot(chain, T)
    rows = l.snapshot(chain, T, broker_lookup=True)
    assert {q["side"] for q in rows} == {"CE", "PE"}
    assert not any(l.valid(q, T) for q in rows)
    l.ingest(db, rows, T)
    assert not db.execute("SELECT 1 FROM ticks").fetchone()


def test_index_plan_survives_busy_stock_feed(db):
    import json
    original = scenario(db, "CE", "aggressive")
    for i in range(125):
        body = dict(original[0], id=f"stock{i}", k="NSE:ABC:22-Dec-2026:100:CE",
                    symbol="ABC", policy="adaptive", start=T+6, buy=False)
        db.execute("INSERT INTO trials VALUES (?,?,?,?,?,?,?)",
                   (body["id"], body["k"], "stock", "pending", T+6, T+100, json.dumps(body)))
    cards = desk.overview(db, T+7)["cards"]
    assert cards[0]["symbol"] == "NIFTY"
    assert len({row["id"] for row in cards}) == len(cards)


@pytest.mark.parametrize("side", ["CE", "PE"])
@pytest.mark.parametrize("symbol", ["NIFTY", "SENSEX"])
@pytest.mark.parametrize("style", ["aggressive", "confirmed"])
def test_index_signal_paths(db, symbol, side, style):
    from jarvis.markets.option_worker import dated_books
    sign = 1 if side == "CE" else -1
    for i, p in enumerate([0, 2, 3, 6, 5 if style == "aggressive" else 9]):
        now = T + 60*i
        q = quote(now, side, 25000 + sign*p)
        if symbol == "SENSEX":
            q.update(symbol=symbol, venue="BSE", ts=0, spot_ts=0, kind="unavailable",
                     source="bse:chain", k=q["k"].replace("NSE:NIFTY:", "BSE:SENSEX:"))
            for invalid in (None, now+1, now-301):
                assert not dated_books([q], invalid, now)
            broker = dict(q, source="Upstox", kind="live", ts=now, spot_ts=now)
            assert dated_books([broker], now-120, now) == [broker]
        books = dated_books([q], now, now)
        l.ingest(db, books, now)
    cards = desk.overview(db, now)["cards"]
    assert cards
    for r in cards:
        assert (r["symbol"], r["side"], r["style"]) == (symbol, side, style)
        assert r["stop"] < r["entry"] < min(r["targets"])
        assert not r["available"]
        if symbol == "SENSEX":
            assert r["stream"] == "delayed" and not l.valid(r, now)
            assert r["source"].endswith("/publication")


@pytest.mark.parametrize("side", ["CE", "PE"])
@pytest.mark.parametrize("style", ["aggressive", "confirmed"])
def test_matrix(db, side, style):
    rows = scenario(db, side, style)
    assert len(rows) == 42
    assert {r["style"] for r in rows} == {style}
    assert {(r["horizon"], r["policy"]) for r in rows} == {
        (h, p) for h in l.HORIZONS for p in l.EXITS + l.SINGLES
    }
    for r in rows:
        assert not r.get("buy")
        l.advance(db, r, quote(T + 5, side), T + 5)
        assert r["state"] == "open"
        l.advance(db, r, quote(T + 6, side, price=110), T + 6)
        l.advance(db, r, quote(T + 7, side, price=60), T + 7)
        assert r["net"] < 0 and r["stress"] < r["r"]
        assert r["exit_time"] == T + 7
        r["deadline"] = T + 8
        l.advance(db, r, quote(T + 8, side, price=200), T + 8)
        assert r["state"] == "closed" and not r["labels"]["profit"]
        assert r["labels"]["stop"] and not r["labels"]["tp1"]
    assert not desk.overview(db, T + 6)["events"]


def test_separate_exit_followup(db):
    rows = scenario(db, "CE", "aggressive")
    for r in rows:
        l.advance(db, r, quote(T + 5), T + 5)
        l.advance(db, r, quote(T + 6, price=180), T + 6)
        if r["policy"] == "book":
            assert r["net"] > 0
        l.advance(db, r, None, r["deadline"] + 11)
        assert r["state"] == "gap"
        if r["policy"] == "book":
            assert r["execution_verified"] and r["reason"] == "target"
            assert r["gap_reason"] == "deadline quote missing"


def test_buffered_stop_is_not_erased_by_rebound(db):
    rows = scenario(db, "CE", "aggressive")
    r = next(r for r in rows if r["policy"] == "book")
    l.advance(db, r, dict(quote(T+5), exit_only=True), T+5)
    assert r["state"] == "pending"
    path = [(T+i, quote(T+i, price=price)) for i, price in
            [(6, 100), (14, 70), (23, 180), (32, 180)]]
    l.advance_path(db, r, path, T+32)
    assert r["execution_verified"] and r["reason"] == "protective stop"
    assert r["exit_time"] == T+14 and r["net"] < 0


def test_real_interruption_stays_unverified(db):
    r = scenario(db, "CE", "aggressive")[0]
    l.advance_path(db, r, [(T+5, quote(T+5)), (T+36, quote(T+36, price=70))], T+36)
    assert r["gap"] and not r["execution_verified"]


def test_stale_and_duplicate(db):
    q = quote(T)
    assert not l.valid(q, T + 11)
    assert not l.valid(dict(q, spot_ts=T + 1), T)
    assert not l.valid(dict(q, aq=20), T)
    assert not l.valid(dict(q, bid=101), T)
    assert not l.valid(dict(q, kind="delayed"), T)
    l.ingest(db, [q, q], T)
    assert db.execute("select count(*) from ticks").fetchone()[0] == 1
    for i in range(1, 6):
        l.ingest(db, [quote(T + i, spot=25000 + i)], T + 60 + i)
    assert all(r["stream"] == "delayed" for r in l.read(db, "select body from trials"))
    assert not desk.overview(db, T + 70)["events"]


def test_manual_ledger(db):
    r = scenario(db, "PE", "confirmed")[0]
    with pytest.raises(ValueError):
        desk.action(db, dict(action="entered", id=r["id"], price=105, qty=50), T + 8)
    r["buy"] = True
    l.save(db, r)
    for _ in range(2):
        desk.action(db, dict(action="entered", id=r["id"], price=105, qty=50), T + 8)
    assert l.exposure(db, T + 8)[1] == 5250
    assert not l.size(r, dict(capital=300, risk=100, daily=100))
    desk.action(db, dict(action="exited", id=r["id"], price=110), T + 15)
    assert 0 < desk.overview(db, T + 15)["trades"][0]["pnl"] < 250
    assert (
        l.read(db, "SELECT body FROM trials WHERE id=?", (r["id"],))[0]["state"]
        == "pending"
    )


def test_scores():
    rows = [
        dict(
            labels=dict(direction=1, profit=0),
            prob=dict(direction=0.8, profit=0.3),
            base=dict(direction=0.5, profit=0.5),
        )
    ]
    m = metrics(rows)
    assert m["direction"]["brier"] == pytest.approx(0.04)
    assert m["profit"]["brier"] == pytest.approx(0.09)


def test_optional_brokers(db, monkeypatch):
    for name in brokers.BASE:
        monkeypatch.delenv("HM_" + name.upper() + "_TOKEN", raising=False)
    assert set(brokers.refresh(__import__("pathlib").Path("."), []).values()) == {
        "Not connected"
    }
    monkeypatch.setenv("HM_UPSTOX_TOKEN", "fixture")
    monkeypatch.setenv("HM_UPSTOX_ACCOUNT", "sample")
    from jarvis.markets import option_instruments

    monkeypatch.setattr(
        option_instruments, "catalogue", lambda *_: {"contract": {"option": "ref"}}
    )
    monkeypatch.setattr(
        brokers,
        "account",
        lambda n: (
            [],
            [
                dict(
                    trade_id="123",
                    tradingsymbol="INDEXCE",
                    instrument_token="ref",
                    price=100,
                )
            ],
        ),
    )
    for _ in range(2):
        brokers.sync(db, T)
    assert len(desk.overview(db, T)["fills"]) == 1


def test_delayed_direction_is_not_a_fill(db):
    for i, p in enumerate([0, 2, 3, 6, 5]):
        l.ingest(db, [quote(T + i, spot=25000 + p)], T + i + 45)
    assert db.execute("select count(*) from forecasts").fetchone()[0] == 6
    l.ingest(db, [quote(T + 349, spot=25020, price=112)], T + 395)
    desk.performance(db)
    metrics = l.get(db, "forecast_metrics")
    assert list(metrics.values())[0]["direction"] == 1
    assert not l.get(db, "performance")
    assert not db.execute("select 1 from trials where state='closed'").fetchone()


def test_live_alert_suppressed_on_stale_book(db):
    r = scenario(db, "CE", "confirmed")[0]
    r.update(buy=True, lots=1, selected=True, regime="up", style="confirmed")
    r["x"].update(pressure=0.2, volume=0.1)
    l.save(db, r)
    l.put(db, "settings", dict(capital=10000, daily=3000, risk=2500))
    l.put(db, "market", True)
    l.put(db, "session_checked", T)
    assert desk.actionable(db, r, T + 5)
    assert not desk.actionable(db, r, T + 8)
    l.put(db, "settings", dict(capital=1000, daily=100, risk=50))
    assert not desk.actionable(db, r, T + 5)


def test_index_conflict_blocks_dashboard_and_alert(db):
    r = scenario(db, "CE", "confirmed")[0]
    r.update(buy=True, selected=True, lots=1, regime="up")
    r["x"].update(pressure=.3, volume=.1)
    l.save(db, r)
    l.put(db, "market", True)
    l.put(db, "session_checked", T)
    l.put(db, "settings", dict(capital=30000, risk=1500, daily=3000))
    assert desk.actionable(db, r, T+5)
    opposite = dict(r, id="counter", side="PE", k=r["k"][:-2]+"PE", buy=False)
    l.save(db, opposite)
    assert not desk.actionable(db, r, T+5)
    assert not desk.visible(db, dict(event="BUY", id=r["id"], expires=T+8), T+5)
    assert desk.overview(db,T+5)["index_wait"] == "CE and PE disagree"


def test_separate_paper_budget_and_daily_stop(db):
    from jarvis.markets.index_decision import portfolio
    r = scenario(db, "CE", "confirmed")[0]
    r.update(regime="up", state="closed", net=-1500, end=T+10)
    r["x"].update(pressure=.3, volume=.1)
    assert not l.size(r,dict(capital=30000,risk=150,daily=300))
    runs = [dict(r, start=T+i, deadline=T+i+900, end=T+i+900) for i in (0,20,1000,2000)]
    summary = portfolio(runs, T+4000)
    assert summary["closed"] == 2 and summary["net"] == -3000
    assert not portfolio([r,dict(r,side="PE")],T+4000)["closed"]


def test_model_calibration_and_independent_labels():
    from jarvis.markets.option_forecast import FEATURES, score

    records = []
    for i in range(124):
        x = {k: (i % 2) for k in FEATURES}
        records.append(
            dict(day=i // 10, x=x, labels={"direction": i % 2, "premium": 1 - i % 2})
        )
    result = score(records, x)
    assert result["prob"]["direction"] > result["prob"]["premium"]
    assert "profit" not in result["prob"] and result["expected"] is None


def test_telegram_rejects_wrong_owner_and_duplicate_taps(db, monkeypatch):
    r = scenario(db, "CE", "confirmed")[0]
    r.update(buy=True)
    l.save(db, r)
    l.put(db, "settings", {"telegram": True})
    monkeypatch.setenv("HM_INDIA_TELEGRAM_OWNER", "11")
    monkeypatch.setenv("HM_INDIA_TELEGRAM_TOKEN", "fixture")
    owner = [12]

    def mock(method, **kw):
        if method == "getUpdates":
            return [
                {
                    "update_id": 1,
                    "callback_query": {
                        "id": "cb",
                        "from": {"id": owner[0]},
                        "data": "skipped " + r["id"],
                        "message": {"date": T + 6, "chat": {"id": 11}},
                    },
                }
            ]
        return {}

    monkeypatch.setattr(desk, "telegram_call", mock)
    desk.telegram(db, T + 7)
    assert not l.read(db, "select body from trades")
    owner[0] = 11
    desk.telegram(db, T + 8)
    desk.telegram(db, T + 9)
    assert len(l.read(db, "select body from trades")) == 1


def test_reconcile_exact_manual_fill_only(db):
    r = scenario(db, "CE", "aggressive")[0]
    r.update(buy=True)
    l.save(db, r)
    desk.action(db, dict(id=r["id"], action="entered", price=99, qty=50), T + 7)
    fill = dict(
        id="x",
        broker="sample",
        scope="scope",
        side="BUY",
        time=T + 8,
        k=r["k"],
        price=99,
        qty=25,
    )
    brokers.reconcile(db, fill)
    assert "linked" not in fill
    fill["qty"] = 50
    brokers.reconcile(db, fill)
    assert fill["linked"] == r["id"]
    assert len(l.read(db, "select body from trades")) == 1


def test_directory_mapping():
    from jarvis.markets.option_instruments import parse

    header = "exchange,segment,trading_symbol,instrument_type,underlying_symbol,expiry_date,strike_price,lot_size,tick_size"
    data = header + "\nNSE,FNO,NIFTY26D2225800CE,CE,NIFTY,2026-12-22,25800,65,.05"
    assert parse("Groww", data.encode())["NSE:NIFTY:22-Dec-2026:25800:CE"]["lot"] == 65
    assert not parse(
        "Groww",
        (data + "\nNSE,FNO,DIFFERENT,CE,NIFTY,2026-12-22,25800,65,.05").encode(),
    )
