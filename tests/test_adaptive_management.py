import time
from types import SimpleNamespace

import pytest

from jarvis.execution import adaptive as a
from jarvis.execution.adaptive_monitor import AdaptiveMonitor, exposure
from tools.research.adaptive_forward import observe


def trade(side="BUY"):
    return SimpleNamespace(type=side,magic=888999,is_manual=False,comment="HMA2_SWNG_TREN_DEMO",
        ticket=5,sl=90 if side=="BUY" else 110,open_price=100,current_price=106 if side=="BUY" else 94,
        tp=120 if side=="BUY" else 80,volume=.01,monitoring_mode="AUTO_PILOT",symbol="BTCUSD")


@pytest.mark.parametrize("side,expected", [("BUY",102),("SELL",98)])
def test_release_isolation(monkeypatch,side,expected):
    p=trade(side)
    row=dict(n=80,days=18,lower=.1,dd=2,base_dd=3,stress=2)
    forward=dict(row,source="matched_demo",complete=True)
    key=("BTCUSD","SWING",p.comment,side)
    def call(demo=True,new=True,sl=p.sl):
        return a.released_stop(p,"BTCUSD","SWING",a.Frame(.6,.6,.1,0,0,0),p.sl,sl,demo,new)
    assert call()==p.sl
    monkeypatch.setitem(a.RELEASES,key,dict(mode="lock_half",train=row,test=row,forward=forward))
    assert call()==expected
    assert call(False)==p.sl and call(new=False)==p.sl
    tighter=103 if side=="BUY" else 97
    assert call(sl=tighter)==tighter
    for k,v in (("source","proxy"),("complete",False),("n",2),("dd",4),("stress",-1),("lower",0)):
        assert not a.eligible(row,row,dict(forward,**{k:v}))
    p.is_manual=True
    assert call()==p.sl
    p.is_manual=False
    p.magic=3
    assert call()==p.sl


def test_gap_and_no_retroactive_stop():
    book={}
    a.advance(book,0,-.2,.7,a.Frame(.1,.7,.2,0,0,.1),2)
    assert book["lock_half"]["pending"] and "exit" not in book["lock_half"]
    a.advance(book,-.3,-.4,.1,a.Frame(0,.7,.2,0,0,.2),2)
    assert book["lock_half"]["exit"]==-.3
    a.advance(book,-1.3,-1.4,3,a.Frame(2,3,.2,0,0,.4),2)
    assert book["baseline"]["exit"]==-1.3


def test_invalidated_and_trend():
    assert a.floor("adaptive",a.Frame(-.6,0,.2,-.3,-.4,.4))==float("inf")
    assert a.floor("structure",a.Frame(2.,2.,.4,.3,.6,.1)) < a.floor("structure",a.Frame(2.,2.,.4,.3,0,.1))
    assert a.floor("staged",a.Frame(.5,.5,.1,0,0,.1))==.2


def test_preexisting_and_partial_are_incomplete():
    p=trade()
    m=AdaptiveMonitor()
    def update(age,split=False,demo=True):
        return m.update(p,"BTCUSD","SWING",90,p.current_price,1,age,90,split,demo)
    assert update(90,demo=False)==90 and not m.tracks
    assert update(90)==90
    assert not m.snapshot()["positions"][0]["complete"]
    p.current_price=101
    update(92)
    rows=m.pop(5,95)
    assert len(rows)==len(a.MODES)-1 and not any(r["complete"] for r in rows)
    assert next(r["shadow_r"] for r in rows if r["mode"]=="adaptive_v1_lock_half")==pytest.approx(.1)
    assert not m.pop(5,95)
    m.start=time.time()-60
    update(2,True)
    assert not m.pop(5,95)[0]["complete"]


def test_missing_protection_not_counted_as_safe():
    p,q=trade(),trade("SELL")
    q.ticket=6
    q.sl=0
    v=exposure([p,q],{5:10},{5:10},1000,str)
    assert v["unknown"]==v["unprotected"]==1 and v["clusters"]=={"crypto":16}


def test_forward_no_duplicate_or_gap_credit():
    bars=[dict(time=i*300,open=100,high=101,low=99,close=100,tick_volume=5,spread=1) for i in range(16)]
    bars[-1].update(high=103,close=102,tick_volume=10)
    s={}
    observe(s,bars,102,102.1,4802,.01,90)
    assert s["position"]["entry"]==102.1
    observe(s,bars,101,101.1,4805,.01,90)
    assert not s["position"]["book"]
    observe(s,[dict(b,time=b["time"]+600) for b in bars],101,101.1,5401,.01,90)
    assert s["gaps"]==1 and "position" not in s and not s.get("closed")
