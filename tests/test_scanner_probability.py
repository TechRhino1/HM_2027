from types import SimpleNamespace
import pytest
from jarvis.intelligence.decision_engine import consistent_gate
from jarvis.intelligence.auto_tune_engine import _demo_style_prior


@pytest.mark.parametrize("rr", [2.8, 2.85, 3., 3.1, 3.24])
def test_nearby_target_does_not_manufacture_or_destroy_edge(rr):
    def rate(*args,tp):
        assert tp==3.
        return SimpleNamespace(n=500, bars=2400, style="SWING(H1)", win_rate=.25,
                               binary_equivalent=True, proxy=False)
    g=consistent_gate("BTCUSD","SWING","BUY",100,1,rr,.01,0,1,.03,base_rate_fn=rate)
    assert g["ev_r"] == pytest.approx(-.01)
    assert not g["passes"]


def test_style_prior_never_uses_holdout_to_rank(monkeypatch):
    from jarvis.backtesting import exit_geometry as eg
    from jarvis.config.settings import SETTINGS
    monkeypatch.setattr(SETTINGS.trading,"use_calibrated_entry_policy",False)
    monkeypatch.setattr(eg,"primary_style",lambda sym:"SWING")
    row=dict(trades=100,expectancy_r=.9,train_trades=30,train_expectancy_r=.02)
    monkeypatch.setattr(eg,"_engine_evidence",lambda sym:{"SWING":row})
    assert _demo_style_prior("USDCAD")==(.02,30,"SWING")
    row["refused"]="drift"
    assert _demo_style_prior("USDCAD") is None
    row.pop("refused")
    row["train_expectancy_r"]=-.01
    assert _demo_style_prior("USDCAD") is None


def test_cost_only_and_margin_only_are_not_called_no_break_even():
    rate = SimpleNamespace(n=20000,bars=480000,style="SWING(H1)",proxy=False,win_rate=.344)
    g=consistent_gate("BTCUSD","SWING","BUY",100,1,2,0,0,1,.03,base_rate_fn=lambda *a,**k:rate)
    assert not g["passes"] and g["ev_r"]>0
    assert "margin" in g["reason"]


def test_final_stop_rechecks_probability_even_at_same_target(monkeypatch):
    from jarvis.intelligence import decision_engine as de
    monkeypatch.setattr(de,"_gate_terminal",lambda:None)
    monkeypatch.setattr(de,"_live_rr_for_ev",lambda symbol,rr:rr)
    def reject(*args,**kw):
        assert args[4]==10 and args[5]==2 and args[9]==.03
        return dict(passes=False,reason="final stop too costly",ev_r=.04,p_used=.35)
    monkeypatch.setattr(de,"consistent_gate",reject)
    ctx=SimpleNamespace(symbol="BTCUSD",ask=10000.,bid=9999.,current_price=10000.,
        volatility=SimpleNamespace(atr=5,current_spread_pips=1.),liquidity=SimpleNamespace())
    gate=dict(passes=True,margin=.03)
    failures=[]
    result=de.DecisionEngine._phase_order_type_and_geometry(
        object.__new__(de.DecisionEngine),10020.,10000.,ctx,"TREND_FOLLOWING","BUY",50,False,
        "SWING",9990.,10010.,10020.,10030.,10010.,10.,False,SimpleNamespace(primary_regime=None),
        True,"PASS","EXECUTE",[],failures,None,2.,True,.1,.1,10.,.2,.45,2.,priced_gate=gate)
    assert not gate["passes"] and gate["repriced"]
    assert "FINAL_PROBABILITY_GATE" in failures and "NO_TRADE" in result


def test_revalidation_includes_all_registered_symbols():
    from tools import revalidate
    from jarvis.data.symbol_registry import all_symbols
    assert set(revalidate.SYMBOLS.split(",")) == {s.canonical for s in all_symbols()}


def test_broker_cash_index_alias_matches_swap_snapshot(tmp_path):
    from tools.audit_trade_quality import broker_swap
    (tmp_path/"real").mkdir()
    (tmp_path/"real"/"broker_specs.json").write_text('{"symbols":{"CA60Cash#":{"swap_mode":2}}}')
    assert broker_swap(str(tmp_path),"CA60")["swap_mode"]==2


def test_empty_audit_does_not_overwrite_evidence(tmp_path, monkeypatch):
    from tools import audit_trade_quality as audit
    import sys
    path=tmp_path/"audit.json"
    path.write_text("preserved")
    monkeypatch.setattr(sys,"argv",["audit","--symbols","ETHBTC","--out",str(path)])
    monkeypatch.setattr(audit,"load_symbol",lambda *args:(None,None))
    with pytest.raises(SystemExit,match="No measured trades"):
        audit.main()
    assert path.read_text()=="preserved"
