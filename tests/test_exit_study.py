from types import SimpleNamespace as NS
from datetime import datetime
import pandas as pd
import pytest
from tools.research import exit_trials_dec27 as study, session_forward as lab
from tools.research.momentum_forward import blank
from jarvis.execution.adaptive import advance, Frame


def ts(hour):
    return int(datetime.fromisoformat(f"2026-12-21T{hour}:00:00+02:00").timestamp()*1000)


def test_financing_projection_only_changes_entry(monkeypatch):
    s = blank()
    stamp = ts("04")
    bars = pd.DataFrame(dict(close=range(1,251), time=[stamp//1000-14400*i for i in range(250,0,-1)]))
    mt = NS(TIMEFRAME_H4=4,copy_rates_from_pos=lambda *a:bars)
    spec = NS(swap_mode=1,swap_long=-5.,swap_short=-5.,point=.01,swap_rollover3days=7)
    monkeypatch.setattr(lab.sol,"evaluate",lambda b:dict(entry=1,atr=.75))
    lab.enter(mt,s,study.SOL,stamp,100,100.15,spec,0,study=True)
    assert set(s["open"])=={"cap10_d1","cap15_d1","cap15_d1_120h_3R","cap15_d1_120h_4.5R"}
    assert s["open"]["cap15_d1_120h_3R"]["deadline"] == stamp+120*3600000
    for p in s["open"].values():
        p["midnight"]=stamp+1000
    lab.settle(s,study.SOL,[(stamp+1000,98,98.15)],stamp/1000+1,spec)
    assert all(r["carry"]==pytest.approx(.05/1.65) for r in s["closed"])
    assert study.results(study.SOL,s)["cap15_d5"]["n"]==0


def test_timed_exits_keep_original_slots_independent():
    s=blank()
    for name, target, deadline in [("fixed",4.5,None),("short",3.,2000),("long",4.5,2000)]:
        s["open"][name]=dict(variant=name,target=target,deadline=deadline,side=1,risk=1.,
            entry=100.,midnight=999999,carry=.2,spread_r=.1,last=1000,opened=1000)
    lab.settle(s,study.SOL,[(1500,103.1,103.2),(2000,101.,101.1)],2,None)
    assert list(s["open"])==["fixed"]
    assert [(r["variant"],r["reason"]) for r in s["closed"]]==[("short","target"),("long","time")]
    assert s["closed"][1]["net"]==pytest.approx(.78)


@pytest.mark.parametrize("ratio,deadline",[(1.4,"03"),(.7,"10")])
def test_gold_decision_frozen_at_entry(monkeypatch,ratio,deadline):
    s=blank()
    mt=NS(account_info=lambda:NS(equity=900))
    monkeypatch.setattr(lab.gold,"stop_pct_for_equity",lambda *a:.01)
    monkeypatch.setattr(study,"gold_regime",lambda *a:ratio)
    lab.enter(mt,s,study.GOLD,ts("01"),3600,3601,NS(_asdict=lambda:{}),7200,study=True)
    assert s["open"]["volatility"]["deadline"]==ts(deadline)
    assert set(s["open"])==set(study.ARMS[study.GOLD])
    for hour in ("03","10"):
        for p in s["open"].values():
            p["last"]=ts(hour)-5000
        lab.settle(s,study.GOLD,[(ts(hour),3602,3603)],ts(hour)/1000,None)
        assert study.results(study.GOLD,s)["early"]["n"]==int(hour=="10")


def test_single_break_recovers_but_double_break_exits():
    for close in (.3,-.45):
        book={}
        advance(book,0,-.5,.1,Frame(-.4,.1,.2,-.2,-.4,.4),2,compare_btc=True)
        assert book["adaptive"]["pending"] and not book["confirmed"].get("pending")
        advance(book,-.3,-.6,.3,Frame(close,.3,.2,-.4,close,.5),2,compare_btc=True)
        assert bool(book["confirmed"].get("pending"))==(close<0)
        advance(book,-1.1,-1.2,.3,Frame(close,.3,.2,-.4,close,.6),2,compare_btc=True)
        assert book["confirmed"]["exit"]==-1.1


def test_exits_do_not_hit_unavailable_floor():
    book={}
    advance(book,0,-.1,.7,Frame(.1,.7,.2,-1,0,.1),2,compare_btc=True)
    assert book["adaptive"]["pending"] and book["confirmed"]["stop"]==-1
    assert not book["confirmed"].get("pending")
    assert study.FILE != study.SESSION
