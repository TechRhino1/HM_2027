import json
from datetime import datetime
import pytest

from jarvis.markets import india_paper as paper, india_lab as lab, india_sources as feeds
from jarvis.markets.india_models import setups
from jarvis.markets.india_validation import execution, charges, qualify
from jarvis.markets.data.nse import IST

NOW = datetime(2026,12,18,10,tzinfo=IST).timestamp()


def quote(ts, bid=100):
    return dict(kind="live",bid=bid,ask=bid+.1,bid_qty=100,ask_qty=100,ts=ts)


def idea():
    return dict(symbol="TEST",group="v1/stock",rule="Momentum",legs=[dict(key="s",side="BUY",qty=100)],
                time=NOW,option=False,until=NOW+1800,risk=100,stop=99,target=102)


def test_book_depth_times_and_costs():
    legs=idea()["legs"]
    q=quote(NOW)
    x=execution(legs,{"s":q},NOW,True,False)
    value=100.1*1.0005*100
    assert x["cash"]==pytest.approx(-value-charges(value,True,False))
    for update in [dict(ask_qty=1),dict(ts=NOW+1),dict(ts=NOW-31),dict(bid=101),
                   dict(delay_sec=900),dict(kind="close"),dict(ask=float("nan"))]:
        assert not execution(legs,{"s":dict(q,**update)},NOW,True,False)
    spread=legs+[dict(key="h",side="SELL",qty=50)]
    assert not execution(spread,{"s":q},NOW,True,True)
    assert not execution(spread,{"s":q,"h":quote(NOW-6)},NOW,True,True)
    assert execution(spread,{"s":q,"h":quote(NOW-3)},NOW,True,True)["cash"]<0


def test_forward_recovery_and_no_duplicate(tmp_path):
    db=paper.connect(tmp_path)
    with db:
        a=idea()
        paper.register(db,[a],{"s":quote(NOW)},NOW,True)
        paper.register(db,[idea()],{"s":quote(NOW)},NOW,True)
        assert len(paper.current(db))==1
        paper.advance(db,{"s":quote(NOW)},NOW+1)
        assert "fill" not in paper.current(db)[0]
        paper.advance(db,{"s":quote(NOW+5)},NOW+6)
    db.close()
    db=paper.connect(tmp_path)
    with db:
        assert paper.advance(db,{"s":quote(NOW+10)},NOW+10)[0]["net"]<0
        paper.advance(db,{"s":quote(NOW+20,103)},NOW+20)
        out=paper.register(db,[],{},NOW+21,True)
        assert out["counts"]==dict(pending=1,open=1,closed=1)
        assert out["closed_net"]>0 and out["confirmed_net"]==0
        assert not out["versions"]["v1/stock"]["qualified"]
    db.close()


def test_unknown_or_delayed_never_enters(tmp_path):
    db=paper.connect(tmp_path)
    for session,age in [(True,900),(False,0)]:
        a=idea()
        paper.register(db,[a],{"s":quote(NOW-age)},NOW,session)
        assert a["status"]=="Paper only" and not paper.current(db)
    db.close()


def test_qualification_and_stress():
    rows=[dict(id=i,start=i+1,end=i+1.5,day=str(i//2),r=.5,stress=.3,prob=.8,base=.5,
               eligible=True,mode="history" if i<150 else "forward") for i in range(200)]
    assert qualify(rows)["qualified"]
    assert not qualify(rows,180)["qualified"]
    assert not qualify(rows[:-1]+[rows[0]])["qualified"]
    assert not qualify([dict(r,stress=-.1) for r in rows])["qualified"]
    assert not qualify([dict(r,mode="delayed") for r in rows])["qualified"]
    assert not qualify(rows[:-30]+[dict(r,r=-1) for r in rows[-30:]])["qualified"]


def test_opening_ohlc_preserved():
    bars=[]
    for day in range(4):
        for i in range(4):
            bars.append(dict(time=NOW-2700+day*86400+i*300,open=100,low=99,high=104 if i==3 else 101,
                             close=103 if i==3 else 100,volume=0 if not i else 200 if i==3 and day==3 else 100))
    assert list(setups(bars,bars[-1]["time"]+300))[-1]["rule"]=="Opening breakout"
    assert not list(setups(bars,bars[-1]["time"]+299))


def test_read_only_and_stale_snapshot(tmp_path):
    from jarvis.markets.api import require_provenance
    assert lab.dashboard(tmp_path)["prov"]["kind"]=="unavailable"
    assert not list(tmp_path.iterdir())
    d=dict(updated=NOW,open=True,ideas=[dict(idea(),status="Confirmed",quote_ts=NOW)])
    lab.publish(tmp_path,d)
    state=lab.dashboard(tmp_path,NOW+31)
    require_provenance(state)
    assert state["ideas"][0]["status"]=="Watchlist"
    assert json.loads((tmp_path/"snapshot.json").read_text())["ideas"][0]["status"]=="Confirmed"


def test_watchlist_rank_and_book(tmp_path):
    assert not feeds.broker(tmp_path)
    (tmp_path/"books.json").write_text(json.dumps({"s":quote(NOW),"d":{"kind":"delayed"}}))
    assert list(feeds.broker(tmp_path))==["s"]
    assert not feeds.rank({"NSE:TEST":{"close":1,"average_volume_10d_calc":10,"Perf.W":1}})


def test_delayed_results_are_not_evidence(tmp_path):
    db=paper.connect(tmp_path)
    rows=[dict(symbol="TEST",entry=100,prov={"kind":"delayed"})]
    assert paper.delayed_research(db,rows,NOW)["pending"]==1
    rows[0]["entry"]=101
    x=paper.delayed_research(db,rows,NOW+1800)
    assert x["closed"]==1 and 0<x["net"]<1
    assert not paper.review(db,NOW+2000)[0]
    db.close()


def test_option_views_on_archived_chain():
    from pathlib import Path
    from jarvis.markets.data import nse
    from jarvis.markets.india_ideas import options
    fx=json.loads((Path(__file__).parent/"fixtures"/"nse_nifty_chain.json").read_text(encoding="utf8"))
    info=fx["contract_info"]
    chain=nse.parse_chain("NIFTY",info,fx["v3"],info["expiryDates"][0],"https://snapshot.invalid",True)
    capture=datetime(2026,11,18,11,11,12,tzinfo=IST).timestamp()
    books={}
    candidates=options(chain,capture,True,books)
    assert {"Long call","Long put"} <= {x["rule"] for x in candidates}
    assert any(len(x["legs"])>1 for x in candidates)
    for row in candidates:
        assert row["risk"]>0 and len(row["scenarios"])==3
        assert all(leg["key"] in books for leg in row["legs"])
    assert not options(chain,capture+4*3600,True,{})


def test_news_comparison_is_paired_and_does_not_promote(tmp_path):
    db=paper.connect(tmp_path)
    a=idea()
    a["news_signal"]="bullish"
    with db:
        paper.register(db,[a],{"s":quote(NOW)},NOW,True)
        paper.advance(db,{"s":quote(NOW+2)},NOW+2)
        paper.advance(db,{"s":quote(NOW+15,98)},NOW+15)
        p=paper.register(db,[],{},NOW+16,True)
        assert p["news_test"]=={"n":1,"base":.25,"news":.25}
        assert p["losses"]["Stop reached"]["n"]==1
        assert p["confirmed_net"]==0
    db.close()


def test_stale_worker_cannot_confirm(tmp_path):
    lab.publish(tmp_path,dict(updated=NOW,open=True,marks=[{"net":10}],
                              ideas=[dict(idea(),status="Confirmed",quote_ts=NOW+150)]))
    d=lab.dashboard(tmp_path,NOW+150)
    assert d["stale"] and not d["open"] and not d["marks"]
    assert d["ideas"][0]["status"]=="Watchlist"
