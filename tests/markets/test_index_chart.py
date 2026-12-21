import json
import pytest
from tests.markets.test_option_desk import T, db, quote
from jarvis.markets.index_chart import SessionChart


def test_session_chart(db):
    chart = SessionChart()
    for i, (ts, price) in enumerate([(T,100),(T+10,104),(T+60,101),(T+180,98)]):
        q = dict(quote(ts,spot=25000+i,price=price),source="Upstox/indices")
        db.execute("INSERT INTO ticks VALUES(?,?,?,?)",(q["k"],ts,ts,json.dumps(q)))
    spot = chart.read(db,"NIFTY","",60,T+190)
    assert len(spot["bars"]) == 3
    assert spot["bars"][0]["close"] == 25001
    premium = chart.read(db,"NIFTY",q["k"],60,T+190)
    assert premium["bars"][0]["high"] == pytest.approx(103.95)
    assert len(chart.read(db,"NIFTY",q["k"],300,T+190)["bars"]) == 1
    assert chart.read(db,"SENSEX","",60,T+190)["bars"] == []
    with pytest.raises(ValueError):
        chart.read(db,"SENSEX",q["k"],60,T+190)
    with pytest.raises(ValueError):
        chart.read(db,"NIFTY","",0,T+190)
    assert chart.read(db,"NIFTY","",60,T+86400)["bars"] == []


def test_recent_first_then_backfill_without_losing_new_quotes(db, monkeypatch):
    import threading
    chart = SessionChart()
    jobs = []
    monkeypatch.setattr(threading.Thread, "start", lambda th: jobs.append(th))
    for i in range(1820):
        q = dict(quote(T+i,spot=25000+i),source="Upstox/indices")
        db.execute("INSERT INTO ticks VALUES(?,?,?,?)",(q["k"],T+i,T+i,json.dumps(q)))
    db.commit()
    first = chart.read(db,"NIFTY","",60,T+1820)
    assert first["loading_history"] and first["bars"][0]["open"] == 25020
    chart.publish([dict(quote(T+1821,spot=27000),source="Upstox/indices")])
    jobs.pop().run()
    complete = chart.read(db,"NIFTY","",60,T+1822)
    assert not complete["loading_history"] and not complete["incomplete_history"]
    assert complete["bars"][0]["open"] == 25000
    assert complete["bars"][-1]["close"] == 27000
    chart.publish([dict(quote(T+6*3600,spot=29000),source="Upstox/indices")])
    assert chart.read(db,"NIFTY","",60,T+7*3600)["ts"] == T+1821
