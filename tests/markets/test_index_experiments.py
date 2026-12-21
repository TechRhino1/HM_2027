from contextlib import closing
from datetime import datetime

import pytest
from jarvis.markets import index_experiments as exp, option_lab as lab

T = datetime(2026,12,22,10,0,tzinfo=lab.IST).timestamp()


def signal(**changes):
    row = dict(id="A", k="NSE:NIFTY:22-Dec-2026:25550:CE", symbol="NIFTY",
               side="CE", source=exp.SOURCE, stream="live", mode="forward", role="original",
               horizon=15, policy="book", style="confirmed", regime="up",
               start=T, deadline=T+900, expires=T+60, venue="NSE", lot=65, entry=100,
               bq=130, aq=130, ask=100, bid=99.9, spot=25550, risk=850,
               x=dict(pressure=.4, volume=.003, spread=.001, delta=.5, volatility=.002,
                      impulse=.0002, high_vol=.3, trend=.6, breakout=.0001))
    return dict(row, **changes)


def focus(state):
    return next(r for r in state["runs"] if r["rule"]=="trend" and
                r["minutes"]==15 and r["exit"]=="book")


def test_persist_and_settle_once(tmp_path):
    with closing(lab.connect(tmp_path)) as db:
        exp.record(db,T,[signal()])
        db.commit()
    with closing(lab.connect(tmp_path)) as db:
        outcome = signal(state="closed", net=100, stress=.08, labels={"direction":1},
                         execution_verified=True, fill=100, exit=102)
        for _ in range(2):
            exp.record(db,T+900,outcomes={"A":outcome})
        view=exp.snapshot(db)
        assert len(view["runs"])==27
        r=focus(view)
        assert (r["net"],r["stress"],r["closed"],r["correct"])==(100,68,1,1)
        assert r["sides"]["NIFTY CE"]["wins"]==1
        assert not db.execute("SELECT 1 FROM alerts").fetchone()


@pytest.mark.parametrize("changes",[dict(stream="delayed"),dict(mode="replay"),
    dict(role="alternative"),dict(source="BSE"),dict(risk=1500),dict(aq=1),dict(blocked=True)])
def test_not_eligible(changes):
    s=exp.initial()
    exp.select(s,[signal(**changes)],T)
    assert not any(r["pending"] for r in s["runs"])


def test_conflict_gap_and_next_day():
    s=exp.initial()
    exp.select(s,[signal(),signal(side="PE",id="B")],T)
    r=focus(s)
    assert r["conflicts"]==1 and not r["pending"]
    exp.select(s,[signal()],T)
    exp.settle(s,{"A":signal(state="gap",net=500)},T+910)
    exp.select(s,[signal(start=T+1000)],T+1000)
    assert not r["pending"] and r["net"]==0 and r["loss"]==3000
    exp.select(s,[signal(start=T+86400)],T+86400)
    assert r["pending"]=="A" and exp.review(r)=="Incomplete quotes"


def test_regime_range_and_cost_filter():
    r=signal(style="aggressive",regime="range")
    r["x"]["breakout"]=-.0001
    assert exp.accepts(r,"regime") and not exp.accepts(r,"trend")
    r["x"]["high_vol"]=.8
    assert not exp.accepts(r,"regime")
    r["x"].update(high_vol=.2,volatility=.00001,breakout=0)
    assert not exp.accepts(r,"reclaim")


def test_three_independent_periods_required():
    r=focus(exp.initial())
    r.update(days=[dict(n=2,gaps=0,stress=100) for _ in range(30)],net=4000,stress=3000)
    assert exp.review(r)=="Ready for independent review"
    r["days"][15]["stress"]=-1000
    assert exp.review(r)=="Inconsistent after costs"
