import json
from types import SimpleNamespace
import pytest
from jarvis.intelligence import decision_engine as engine
from jarvis.intelligence.honest_base_rates import get_base_rate


def test_target_prior_is_width_specific_and_excludes_proxy(monkeypatch):
    def rate(symbol,style,tp):
        return SimpleNamespace(proxy=symbol=="UNMEASURED",tp=tp)
    monkeypatch.setattr(engine,"get_honest_base_rate",rate)
    assert engine._target_prior("ETHUSD","SWING",2.9).tp == 3
    assert engine._target_prior("ETHUSD","SWING",5.5) is None
    assert engine._target_prior("UNMEASURED","SWING",1.5) is None


@pytest.mark.parametrize("style,bars", [("SCALP(M5)",2880),("DAY_TRADING(M15)",960),
                                        ("SWING(H1)",240),("H4_SWING(H4)",60),("D1_SWING(D1)",10)])
def test_effective_observations_are_days(style,bars):
    def rate(*args, **kwargs):
        return SimpleNamespace(n=200, bars=bars, proxy=False, style=style, win_rate=.45)
    result=engine.consistent_gate("ETHUSD","SWING","BUY",2000,50,2,1,0,.1,.03,base_rate_fn=rate)
    assert result["n_eff"] == 10


def test_symbol_and_style_aliases_and_missing_report(tmp_path):
    path = tmp_path/"report.json"
    block = {"tp2.0_costs":{"n":55,"win_rate":.39}}
    path.write_text(json.dumps({"styles":{"DAY_TRADING(M15)":{"NAS100":block,"ETHUSD":block}}}))
    assert get_base_rate("US100Cash#","DAY",str(path),tp=2).symbol=="NAS100"
    assert get_base_rate("ETHEREUM","INTRADAY",str(path),tp=2).symbol=="ETHUSD"
    assert get_base_rate("ETHUSD","DAY",str(tmp_path/"missing.json"),tp=2) is None
    path.unlink()
    assert get_base_rate("ETHUSD","DAY",str(path),tp=2) is None


@pytest.mark.parametrize("spread", [-1, float("nan"), float("inf")])
def test_bad_cost_cannot_pass(spread):
    g = engine.consistent_gate("SOLUSD","SWING","BUY",55,2,2,spread,0,.05,.03)
    assert not g["passes"] and "cost" in g["reason"]


def test_blend_uses_dispatched_target_once(monkeypatch):
    from unittest.mock import Mock
    obj=Mock()
    obj.hypothesis_engine.construct_hypotheses.return_value.primary_probability=.6
    obj.calibrator.calibrate_probability.return_value=.6
    obj.ml_predictor.predict_win_probability.return_value=.6
    obj.ml_predictor.training_steps=10
    ctx=SimpleNamespace(symbol="XAUUSD",trade_style="DAY_TRADING")
    lookup=Mock(return_value=SimpleNamespace(n=100,win_rate=.4,proxy=False,expectancy_r=.1,
                                              symbol="XAUUSD",window_days=365))
    monkeypatch.setattr(engine, "get_honest_base_rate",lookup)
    monkeypatch.setattr(engine, "_live_rr_for_ev",lambda *args:2.5)
    monkeypatch.setattr(engine, "_trade_cost_r",lambda *args:.05)
    result=engine.DecisionEngine._compute_blended_probability(
        obj,ctx,None,{},SimpleNamespace(penalty_score=0),"SELL",1.5,10)
    lookup.assert_called_once_with("XAUUSD","DAY_TRADING",tp=2.5)
    assert obj.ml_predictor.extract_feature_vector.call_args.kwargs["target_rr"]==2.5
    assert result[2]==round(result[0]*2.5-result[1]-.05,2)
