import json
import sqlite3
from contextlib import closing

from jarvis.markets import option_lab as lab, option_worker as worker, option_desk as desk
from tests.markets.test_option_desk import T, quote, db, scenario


def test_stale_open_flag_cannot_authorize_buy_or_keep_feed_connected(db):
    lab.put(db,"market",True)
    lab.put(db,"session_checked",T)
    lab.put(db,"index_feed",{"at":T+95,"status":"Connected"})
    assert lab.session_current(db,T+89)
    assert not lab.session_current(db,T+90)
    assert not lab.session_current(db,T-1)
    assert desk.overview(db,T+95)["index_feed"]["status"]=="Session unverified"
    close=T+6*3600
    lab.put(db,"session_checked",close)
    assert not lab.session_current(db,close)
    assert desk.overview(db,close)["health"]["session"]=="Closed"


def test_read_only_desk_survives_locked_writer_and_error_recovery(tmp_path, monkeypatch):
    monkeypatch.setattr(worker, "directory", lambda: tmp_path)
    with closing(lab.connect(tmp_path)) as writer, closing(lab.connect(tmp_path)) as observer:
        lab.put(writer,"settings",dict(capital=30000,risk=150,daily=300))
        writer.commit()
        writer.execute("BEGIN IMMEDIATE")
        lab.put(writer,"settings",dict(capital=1))
        observer.execute("PRAGMA busy_timeout=10")
        worker.safe_status(observer,"health",dict(last_error="busy"))
        assert worker.api()["settings"]["capital"] == 30000
        writer.rollback()
        worker.safe_status(observer,"health",dict(at=T))
        assert lab.get(observer,"health") == {"at":T}


def test_prediction_cohorts_are_separate(db):
    scenario(db,"CE","confirmed")
    for i, delta in enumerate([0,2,3,6,9]):
        q=quote(T+i,spot=25000+delta)
        q.update(k=q["k"].replace("NSE:NIFTY","BSE:SENSEX"),symbol="SENSEX",venue="BSE")
        lab.ingest(db,[q],T+i)
    for table in ("forecasts","trials"):
        scopes={r[0].split("/")[0] for r in db.execute("SELECT DISTINCT family FROM "+table)}
        assert scopes == {"cepe-2-NIFTY","cepe-2-SENSEX"}


def test_reversed_validation_period_rejects_model():
    from jarvis.markets.option_forecast import score
    rows=[dict(day=i//10,x={"trend":i%2},labels={"direction":(i%2 if i<100 else 1-i%2)})
          for i in range(120)]
    result=score(rows[::-1],{"trend":1})
    assert result["methods"]["direction"]=="base rate"
