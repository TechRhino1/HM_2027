import sys
from types import SimpleNamespace
from unittest.mock import Mock

import pandas as pd
import pytest

from jarvis.forward_tests import gold_momentum as gm
from tools.research import adaptive_forward as paper
from tools.research.metal_btc_check import outcome


@pytest.mark.parametrize("strategy", [gm.GoldMomentum, gm.BitcoinMomentum])
def test_offline_exit_does_not_submit_or_consume_entry(strategy, monkeypatch):
    client = Mock(magic_number=888999)
    engine = strategy(SimpleNamespace(mt5_client=client, mode="demo"))
    engine._close = Mock()
    account = SimpleNamespace(trade_mode=0)
    info = SimpleNamespace(connected=False)
    pos = SimpleNamespace(magic=888999,comment=strategy.TAG+"_"+strategy.SYMBOLS[0],time=1)
    api = SimpleNamespace(ACCOUNT_TRADE_MODE_DEMO=0, account_info=lambda:account,
                          terminal_info=lambda:info,positions_get=Mock(return_value=(pos,)))
    monkeypatch.setitem(sys.modules,"MetaTrader5",api)
    monkeypatch.setattr(gm,"server_epoch_to_utc",lambda *_:pd.Timestamp.now(tz="UTC")-pd.Timedelta(days=1))
    assert "offline" in engine._poll()
    api.positions_get.assert_not_called()
    engine._close.assert_not_called()
    assert not engine._last_bar
    info.connected=True
    engine._poll()
    engine._close.assert_called_once_with(pos,strategy.EXIT_REASON)
    account.trade_mode=2
    assert "unconfirmed" in engine._poll()
    assert engine._close.call_count==1
    assert not gm.Ger40Breakout.CHECK_CONNECTION


@pytest.mark.parametrize("failures",[1,3,10])
def test_windows_reader_contention(tmp_path,monkeypatch,failures):
    path=tmp_path/"snapshot.json"
    path.write_text("{}")
    replace=paper.os.replace
    def busy(src,dst):
        nonlocal failures
        assert path.read_text()=="{}"
        if failures:
            failures-=1
            raise PermissionError()
        replace(src,dst)
    monkeypatch.setattr(paper.os,"replace",busy)
    monkeypatch.setattr(paper.time,"sleep",lambda _:None)
    if failures>6:
        with pytest.raises(PermissionError):
            paper.atomic(path,{"ok":True})
        assert path.read_text()=="{}"
    else:
        paper.atomic(path,{"ok":True})
        assert paper.json.loads(path.read_text())=={"ok":True}


def test_lock_only_after_complete_bar_and_adverse_gap():
    assert outcome([[0,1.2,-.8,.7],[-.2,.9,-.3,.8],[1,1,1,1]],"one")==(-.2,2)
    assert outcome([[0,2.2,-1.2,.8],[1,1,1,1]],"one")==(-1.,1)


def test_gap_retains_unverified_trade_without_credit(monkeypatch):
    monkeypatch.setattr(paper,"atomic",lambda *_:None)
    monkeypatch.setattr(paper,"broker_utc_offset",lambda *_args,**kwargs:7200)
    api=SimpleNamespace(ACCOUNT_TRADE_MODE_DEMO=0,account_info=lambda:SimpleNamespace(
        trade_mode=0,login=1,server="demo"),symbol_info_tick=lambda _:None)
    s={"position":{"entry":20}}
    state={"updated":1,"symbols":{"BTCUSD":s}}
    for _ in range(2):
        paper.poll(api,state,{"BTCUSD":("BTCUSD#",.01)})
    assert s["gaps"]==1 and "position" not in s and "closed" not in s
    assert s["incomplete"][0]["position"]["entry"]==20
