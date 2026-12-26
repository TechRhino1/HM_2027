"""Synthetic fixtures are isolated from the forward evidence file."""
import sys
import json
from types import SimpleNamespace as NS
from unittest.mock import Mock

import pandas as pd
import pytest

from jarvis.forward_tests import momentum_trials as trial, gold_momentum as gm
from tools.research.momentum_forward import blank, enter, settle


def frame():
    return pd.DataFrame(dict(close=range(100,160), high=range(101,161), low=range(99,159),
                             time=range(0,216000,3600), tick_volume=[100]*60, spread=[1]*60))


def test_filters():
    bars=frame()
    assert trial.confirms("XAUUSD",bars,1,3)
    assert not trial.confirms("XAUUSD",bars,-1,3)
    assert not trial.confirms("GER40",bars,1,3)
    assert trial.confirms("BTCUSD",bars,1,3)
    bars.loc[59,"tick_volume"]=79
    assert not trial.confirms("BTCUSD",bars,1,3)
    bars.loc[59,"tick_volume"]=80
    assert trial.confirms("BTCUSD",bars,1,3)
    bars.loc[59,"close"]=161
    assert not trial.confirms("BTCUSD",bars,1,3)
    assert not trial.confirms("BTCUSD",bars.drop(columns="tick_volume"),1,3)


def test_no_duplicate_and_no_backward_fill():
    s=blank()
    bars=frame()
    enter(s,"XAUUSD",216000,(216001000,160,160.1),bars,.01)
    enter(s,"XAUUSD",216000,(216002000,161,161.1),bars,.01)
    assert len(s["open"])==2 and s["open"]["candidate"]["entry"]==160.1
    ticks=[(216000000+i*1000,163.2,163.3) for i in (2,60,120,180,240,299)]
    assert settle(s,ticks,216299)
    assert s["open"]["candidate"]["stop"]==-1
    assert settle(s,[(216300000,162.5,162.6),(216301000,161,161.1)],216301)
    assert list(s["open"])==["reference"]
    assert s["closed"][0]["reason"]=="lock"
    assert s["closed"][0]["net"]==pytest.approx(.28)
    assert not settle(s,[(216400000,161,161.1)],216400)
    assert not s["open"] and len(s["gaps"])==1 and not trial.verdict(s)["qualified"]


def test_volume_exclusion_and_short_target():
    s=blank()
    bars=frame()
    bars["close"]=300-bars.close
    bars["high"]=bars.close+1
    bars["low"]=bars.close-1
    bars.loc[59,"tick_volume"]=25
    enter(s,"BTCUSD",216000,(216001000,141,141.1),bars,.01)
    assert list(s["open"])==["reference"]
    assert settle(s,[(216002000,134.8,135.1)],216002)
    assert not s["closed"]
    assert settle(s,[(216003000,134.8,135)],216003)
    assert s["closed"][0]["net"]==1.98


def evidence():
    s=blank()
    for d in range(60):
        for name,value in [("candidate",.4),("reference",-.1)]:
            start=(d+1)*86400000
            s["closed"].append(dict(variant=name,opened=start,last=start+1000,net=value+.02,stress=value))
    return s


def test_proof_guards(tmp_path,monkeypatch):
    account=NS(server="demo",login=42,trade_mode=0)
    s=evidence()
    assert trial.verdict(s)["qualified"]
    assert not trial.verdict(dict(s,closed=s["closed"][:-1]))["qualified"]
    assert not trial.verdict(dict(s,reset=86400000))["qualified"]
    now=61*86400
    s.update(fresh=now,healthy=True)
    demo=tmp_path/"trials.json"
    monkeypatch.setattr(trial,"PATH",demo)
    demo.write_text(json.dumps(dict(source="demo_ticks",version=trial.VERSION,updated=now,
                                     account=trial.identity(account),symbols={"XAUUSD":s})))
    assert trial.released("XAUUSD",account,now)
    assert not trial.released("BTCUSD",account,now)
    assert not trial.released("XAUUSD",account,now+31)
    assert not trial.released("XAUUSD",NS(server="demo",login=43,trade_mode=0),now)
    assert not trial.released("XAUUSD",NS(server="demo",login=42,trade_mode=2),now)
    demo.write_text("bad")
    assert not trial.released("XAUUSD",account,now)


@pytest.mark.parametrize("side,direction",[("BUY",1),("SELL",-1)])
def test_protection_is_pinned_to_new_tags(side,direction):
    initial=100-10*direction
    p=NS(ticket=44,type=side,comment="FT_GM12_XAUUSD",is_manual=False,sl=initial,
         open_price=100,current_price=100+11*direction)
    armed={}
    def stop(now,demo=True):
        return trial.protective_stop(p,"XAUUSD",initial,initial,11,now,armed,demo)
    assert stop(301)==initial and not armed
    p.comment=trial.TAGS["XAUUSD"]
    assert stop(301,False)==initial and not armed
    assert stop(301)==initial and stop(599)==initial
    assert stop(600)==100+5*direction
    p.sl=100+7*direction
    assert stop(601)==initial  # existing broker clamp preserves tighter SL


@pytest.mark.parametrize("cls",[gm.BitcoinMomentum,gm.GoldMomentum])
def test_new_entries_only(cls,tmp_path,monkeypatch):
    monkeypatch.chdir(tmp_path)
    now=pd.Timestamp("2026-12-21T12:00:02Z")
    monkeypatch.setattr(pd.Timestamp,"now",staticmethod(lambda **_:now))
    monkeypatch.setattr(gm,"forward_test_enabled",lambda _:True)
    monkeypatch.setattr(gm.SETTINGS.forward_tests,"gated",True)
    positions=[]
    api=NS(ACCOUNT_TRADE_MODE_DEMO=0,account_info=lambda:NS(trade_mode=0,login=1),
           terminal_info=lambda:NS(connected=True),positions_get=lambda **_:positions)
    monkeypatch.setitem(sys.modules,"MetaTrader5",api)
    bars=frame()
    bars.time=pd.date_range(end=now.floor("h")-pd.Timedelta(hours=1),periods=60,freq="h")
    bars.attrs["data_source"]="LIVE_MT5"
    client=Mock(magic_number=888999)
    client.get_tick.return_value=dict(age_s=.1,bid=160,ask=160.1)
    client.get_symbol_trading_spec.return_value=dict(point=.01)
    engine=cls(NS(mode="demo",mt5_client=client,data_feed=NS(fetch_rates=lambda *a,**k:bars)))
    engine._halted=lambda:False
    engine._enter=Mock(return_value=dict(status="FILLED"))
    monkeypatch.setattr(trial,"released",lambda *_:True)
    sym=cls.SYMBOLS[0]
    positions.append(NS(magic=888999,comment=cls.TAG+"_"+sym,time=1))
    monkeypatch.setattr(gm,"server_epoch_to_utc",lambda *_:now)
    assert engine._poll()=="managing position"
    engine._enter.assert_not_called()
    positions.clear()
    assert engine._poll()=="entry FILLED"
    assert engine._enter.call_args.kwargs=={"comment":trial.TAGS[sym]}
    engine._poll()
    assert engine._enter.call_count==1
    positions.append(NS(magic=888999,comment=trial.TAGS[sym],time=1))
    monkeypatch.setattr(trial,"released",lambda *_:False)
    monkeypatch.setattr(gm,"server_epoch_to_utc",lambda *_:now-pd.Timedelta(hours=9))
    engine._close=Mock()
    engine._poll()
    engine._close.assert_called_once_with(positions[0],cls.EXIT_REASON)
