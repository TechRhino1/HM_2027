"""Synthetic feeds only. Nothing here sends broker commands."""
from contextlib import closing
from datetime import datetime

import pytest

from jarvis.markets import index_quotes as feed, option_lab as lab

T = datetime(2026, 12, 21, 10, 30, tzinfo=lab.IST).timestamp()


def fixture():
    mapping, data = {}, {}
    for sym, price in (("NIFTY", 25550), ("SENSEX", 83200)):
        ex = feed.SPOTS[sym][:3]
        data[feed.SPOTS[sym]] = dict(timestamp=T*1000, last_price=price)
        for side in ("CE", "PE"):
            k = f"{ex}:{sym}:24-Dec-2026:{price}:{side}"
            token = ex + "_FO|" + side
            mapping[k] = dict(option=token, spot=feed.SPOTS[sym], lot=20, tick=.05)
            data[token] = dict(timestamp=lab.clock(T).isoformat(), volume=10000, oi=100,
                               depth=dict(buy=[dict(price=99.9, quantity=200)],
                                          sell=[dict(price=100, quantity=100)]))
    return mapping, data


def test_unpaired_held_leg_cannot_start_an_entry():
    mapping, data = fixture()
    data["BSE_FO|CE"]["timestamp"] = T-11
    rows = feed.paired_books(mapping, data, T, set(mapping))
    legs = [q for q in rows if q["symbol"] == "SENSEX"]
    assert len(legs) == 1 and legs[0]["side"] == "PE" and legs[0]["exit_only"]


def test_buffered_record_preserves_receipts(tmp_path, monkeypatch):
    mapping, data = fixture()
    with closing(lab.connect(tmp_path)) as db:
        lab.put(db, "market", True)
        lab.put(db, "session_checked", T)
        db.commit()
        backlog = []
        for offset in (0, 12, 24):
            for item in data.values():
                item["timestamp"] = (T+offset)*1000
            backlog.append((T+offset, feed.paired_books(mapping, data, T+offset)))
        monkeypatch.setattr(feed.time, "time", lambda: T+25)
        feed.record(db, backlog[-1][1], backlog[:-1], T+24)
        assert [r[0] for r in db.execute("SELECT DISTINCT received FROM ticks ORDER BY received")] == [T,T+12,T+24]
        assert not db.execute("SELECT 1 FROM trials").fetchone()


def test_busy_recorder_retries_original_receipt_without_stale_buy(tmp_path, monkeypatch):
    mapping, data = fixture()
    rows = feed.paired_books(mapping, data, T)
    assert rows
    with closing(lab.connect(tmp_path)) as writer, closing(lab.connect(tmp_path)) as reader:
        lab.put(writer, "market", True)
        lab.put(writer, "session_checked", T)
        writer.commit()
        writer.execute("BEGIN IMMEDIATE")
        reader.execute("PRAGMA busy_timeout=1")
        monkeypatch.setattr(feed.time, "time", lambda: T+15)
        stop = feed.threading.Event()
        monkeypatch.setattr(stop, "wait", lambda _: writer.rollback())
        feed.persist(reader, stop, rows, [], T)
        assert not writer.in_transaction
        assert tuple(reader.execute("SELECT count(*),min(received),max(received) FROM ticks").fetchone()) == (len(rows), T, T)
        assert not lab.get(reader, "index_feed")["books"]
        assert not reader.execute("SELECT 1 FROM trials").fetchone()


@pytest.mark.parametrize("bad", ["old", "future", "unaligned", "trade_only", "bad_depth", "missing"])
def test_invalid_books_are_isolated(bad):
    mapping, data = fixture()
    q = data["BSE_FO|CE"]
    if bad == "old":
        q["timestamp"] = T-11
    elif bad == "future":
        q["timestamp"] = T+1
    elif bad == "unaligned":
        q["timestamp"] = T-6
    elif bad == "trade_only":
        del q["timestamp"]
        q["last_trade_time"] = T
    elif bad == "bad_depth":
        q["depth"]["sell"] = []
    else:
        del data[feed.SPOTS["SENSEX"]]
    rows = feed.paired_books(mapping, data, T)
    assert [q["symbol"] for q in rows] == ["NIFTY", "NIFTY"]


@pytest.mark.parametrize("direction", [1,-1])
@pytest.mark.parametrize("style", ["aggressive","confirmed"])
def test_combined_quote_cycle(tmp_path, monkeypatch, direction, style):
    mapping, data = fixture()
    monkeypatch.setattr(feed, "contracts", lambda day: mapping)
    calls = []
    def quotes(name, keys):
        assert name == "Upstox"
        calls.append(keys)
        return {k:data[k] for k in keys}
    monkeypatch.setattr(feed.brokers, "quotes", quotes)
    spots = {}
    with closing(lab.connect(tmp_path)) as db:
        lab.put(db,"market",True)
        lab.put(db,"session_checked",T)
        db.commit()
        for i, move in enumerate([0,0,2,3,6,5 if style=="aggressive" else 9]):
            now = T + i*2
            monkeypatch.setattr(feed.time, "time", lambda: now)
            for d in data.values():
                d["timestamp"] = now*1000
                if "volume" in d:
                    d["volume"] += 10
            for sym, price in (("NIFTY",25550),("SENSEX",83200)):
                data[feed.SPOTS[sym]]["last_price"] = price + direction*move
            feed.cycle(db, spots)
        assert len(calls[0]) == 2 and all(len(x)==6 for x in calls[1:])
        assert db.execute("SELECT count(*) FROM ticks").fetchone()[0] == 20
        report = feed.desk.overview(db,now)
        assert set(report["index_feed"]["books"]) == set(feed.SPOTS)
        assert {r["symbol"] for r in report["cards"]} == set(feed.SPOTS)
        for r in report["cards"]:
            assert r["side"] == ("CE" if direction==1 else "PE")
            assert r["style"] == style and r["stream"] == "live"
            assert 0 < r["stop"] < r["entry"] < min(r["targets"])
            assert not r["available"]  # qualification and budget still required
