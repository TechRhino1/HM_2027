from types import SimpleNamespace as NS
from unittest.mock import Mock
from datetime import datetime
import json

import pandas as pd
import pytest
from jarvis.forward_tests import session_trials as t, gold_asia as gold
from tools.research import session_forward as lab, observer_guard
from tools.research.momentum_forward import blank


def ts(hour):
    return int(datetime.fromisoformat(f"2026-12-21T{hour}:00:00+02:00").timestamp()*1000)


def test_early_and_normal_and_restart(monkeypatch):
    s = blank()
    monkeypatch.setattr(gold, "stop_pct_for_equity", lambda *a: .01)
    mt = NS(account_info=lambda: NS(equity=900))
    spec = NS(_asdict=lambda: {})
    lab.enter(mt,s,t.GOLD,ts("01"),3600,3601,spec,7200)
    s = json.loads(json.dumps(s))
    lab.enter(mt,s,t.GOLD,ts("01")+5000,3602,3603,spec,7200)
    assert len(s["open"]) == 2 and s["open"]["candidate"]["entry"] == 3601
    for hour, px in [("03",3610), ("10",3599)]:
        for p in s["open"].values():
            p["last"] = ts(hour)-5000
        lab.settle(s,t.GOLD,[(ts(hour),px,px+1)],ts(hour)/1000,spec)
        result = t.score(t.GOLD,s,ts(hour)/1000)
        assert result["candidate"]["n"] == int(hour == "10")
    assert s["closed"][0]["net"] > 0 > s["closed"][1]["net"]
    assert not result["qualified"]


def test_sol_trend_and_point_carry():
    bars = pd.DataFrame(dict(close=range(1,251)))
    spec = NS(swap_mode=1, swap_long=-5.03, swap_short=-5.03, point=.01, swap_rollover3days=7)
    daily = t.financing(spec,1)
    assert daily == pytest.approx(.0503)
    assert t.sol_filter(bars,1,3,.1,daily)
    assert not t.sol_filter(bars,-1,3,.1,daily)
    assert not t.sol_filter(bars,1,1,.1,daily)
    assert not t.sol_filter(bars,1,3,.4,daily)
    s = blank()
    s["open"]["reference"] = dict(variant="reference", side=-1, entry=55., risk=2.,
        opened=1000, last=1000, midnight=2000, spread_r=.05, carry=0)
    lab.settle(s,t.SOL,[(2000,54,54.1),(3000,45,45.1)],3,spec)
    assert s["closed"][0]["net"] == pytest.approx(4.5-.02-daily/2)
    spec.swap_mode = 2
    with pytest.raises(ValueError):
        t.financing(spec,1)


def test_status_recovers_even_when_next_entry_window_is_hours_away():
    now = ts("10")/1000
    s = dict(blank(), healthy=True, status="closed or stale", fresh=now-2)
    assert lab.display_status(t.SOL, s, now) == "waiting for H4 close"
    assert lab.display_status(t.GOLD, s, now) == "outside Asia entry window"
    assert lab.display_status(t.SOL, s, now+20) == "quote stale"
    s.update(healthy=False,status="missing ticks")
    assert lab.display_status(t.SOL, s, now) == "missing ticks"


def test_gold_release_and_gap():
    s = blank()
    for i in range(120):
        stamp = (i+1)*86400000
        for name, gross in [("candidate",.3),("reference",(-1)**i*.5)]:
            s["closed"].append(dict(opened=stamp,last=stamp+1000,variant=name,entry=3000.,
                spread_r=.01,carry=0.,net=gross-.02,stress=gross-.03,gross=gross,pct=gross))
    assert t.score(t.GOLD,s,130*86400)["qualified"]
    s["reset"] = 86400000
    assert not t.score(t.GOLD,s,130*86400)["qualified"]
    assert not t.released(NS(mode="live"),t.GOLD)


def test_early_never_closes_original(tmp_path):
    client = Mock(magic_number=888999)
    worker = gold.GoldAsiaForwardTest(NS(mode="demo",mt5_client=client),str(tmp_path))
    p = NS(comment=gold.TAG, magic=888999, symbol=t.GOLD, ticket=101)
    client.get_open_positions.return_value=[p]
    assert not worker._real_exit(early=True)
    client.close_position.assert_not_called()
    p.comment=gold.EARLY_TAG
    client.close_position.return_value={"status":"REJECTED"}
    assert not worker._real_exit(early=True)
    client.close_position.assert_called_once_with(101)


def test_guard_skips_active_observer(monkeypatch,tmp_path):
    monkeypatch.setattr(observer_guard,"ROOT",tmp_path)
    folder=tmp_path/"data/forward_tests"
    folder.mkdir(parents=True)
    (folder/"risk_shadow_v1.json").touch()
    modified = (folder/"risk_shadow_v1.json").stat().st_mtime
    monkeypatch.setattr(observer_guard.time, "time", lambda: modified - .01)
    child=Mock()
    monkeypatch.setattr(observer_guard.subprocess,"Popen",child)
    observer_guard.ensure()
    assert child.call_count == 5
    commands = {c.args[0][3]: c.args[0][4:] for c in child.call_args_list}
    assert commands == {"tools.research.exit_trials_dec27": [], "tools.research.session_forward": [], "tools.research.sol_spread_forward": [],
                        "tools.research.momentum_forward": ["--watch"], "tools.research.adaptive_forward": ["--watch"]}
    child.reset_mock()
    monkeypatch.setattr(observer_guard.time, "time", lambda: modified + 31)
    observer_guard.ensure()
    assert child.call_count == 6


@pytest.mark.parametrize("spread,expected", [(.25, {"cap10","cap15"}), (.5, {"cap15"}), (.8, set())])
def test_same_tick_sol_comparison(monkeypatch,spread,expected):
    from tools.research import sol_spread_forward as pair
    assert pair.FILE != t.FILE
    s = blank()
    stamp = ts("04")
    bars = pd.DataFrame(dict(close=range(1,251), time=[stamp//1000-14400*i for i in range(250,0,-1)]))
    mt = NS(TIMEFRAME_H4=4,copy_rates_from_pos=lambda *a:bars)
    spec = NS(swap_mode=1,swap_long=-5.03,swap_short=-5.03,point=.01,swap_rollover3days=7)
    monkeypatch.setattr(lab.sol,"evaluate",lambda b:dict(entry=1,atr=1.9))
    for ms in (0,5000):
        lab.enter(mt,s,t.SOL,stamp+ms,100,100+spread,spec,0,compare_spreads=True)
    assert set(s["open"]) == expected and len(s["signals"]) == 1
    lab.settle(s,t.SOL,[(stamp+6000,95,95+spread)],stamp/1000+6,spec)
    assert {k for k,v in pair.results(s).items() if v["n"]} == expected
    assert all(r["stress"] < r["net"] < 0 for r in s["closed"])
    assert not s["open"]


def test_sol_demo_requires_fresh_matched_evidence(monkeypatch,tmp_path):
    import MetaTrader5 as mt
    from jarvis.execution import broker_lock
    s = blank()
    now = 150 * 86400
    s.update(healthy=True, fresh=now)
    for i in range(120):
        stamp = (i+1)*86400000
        for name in (["reference"] if i%2 else ["reference","candidate"]):
            gross = -1. if i%2 else 4.5
            s["closed"].append(dict(opened=stamp,last=stamp+1000,variant=name,entry=50.,
                spread_r=.01,carry=.1,net=gross-.12,stress=gross-.13,gross=gross))
    account = NS(trade_mode=0,server="test",login=5)
    monkeypatch.setattr(t,"FILE",tmp_path/"evidence.json")
    monkeypatch.setattr(t.time,"time",lambda: now)
    monkeypatch.setattr(broker_lock,"locked",lambda fn: account if fn==mt.account_info else NS(connected=True))
    data = dict(updated=now, version=t.VERSION, account=t.identity(account), source="demo_ticks",
                symbols={t.SOL:s})
    def check():
        t.FILE.write_text(json.dumps(data))
        return t.released(NS(mode="demo"),t.SOL)
    assert check()
    account.login=6
    assert not check()
    account.login=5
    s["fresh"]=now-16
    assert not check()
    s["fresh"]=now
    s["closed"].append(s["closed"][-1])
    assert not check()
