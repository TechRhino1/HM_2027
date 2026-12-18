from types import SimpleNamespace as NS
from concurrent.futures import Future
import time

import numpy as np
import pandas as pd
import pytest

from jarvis.learning.walk_forward import PurgedKFold, purged_cv_score, walk_forward_optimize
from jarvis.intelligence.winrate_targeting import WRTargetCalibrator
from jarvis.risk.position_sizing import PositionSizer
from jarvis.execution.entry_policy import evaluate_entry


def test_prefixes_never_use_future_or_skip_tail():
    folds = PurgedKFold(4, 0.05).split(107)
    assert len(folds) == 4
    assert all(train[-1] + 2 < test[0] for train, test in folds)
    assert folds[-1][1][-1] == 106


def test_metric_tie_and_missing_folds():
    x = np.arange(100)
    out = purged_cv_score(x, np.ones(100), lambda a, b, c: np.full(len(c), .5))
    assert out['oos_accuracy'] == 1
    def score(p, x, y):
        return (np.inf if x[-1] == 99 else 10) if p['bad'] else 1
    res = walk_forward_optimize([{'bad': True}, {'bad': False}], score, x, x)
    assert res['best_params'] == {'bad': False}


def test_sparse_bars_do_not_reset_position_or_leak_exit():
    cal = WRTargetCalibrator(folds=2, embargo_frac=0)
    windows, test = cal._fold_windows(6, [1, 3, 5, 8, 10, 14])[-1]
    assert windows == [(1, 8)] and test == (10, 14)
    outs = [NS(entry_idx=i, exit_idx=j, ai_score=.7) for i, j in [(1, 4), (3, 4), (5, 11)]]
    assert cal._select_windows(outs, windows, .6) == outs[:1]


@pytest.mark.parametrize("score,threshold,exp", [
    (np.nan, .5, .2), (.6, np.nan, .2), (.6, .5, np.nan), (.6, .5, -.01), (.6, .5, 0)
])
def test_calibrated_profile_refusals(score, threshold, exp):
    profile = NS(geometry=NS(min_score=threshold), oos_trades=40,
                 oos_expectancy_r=exp, expectancy_r=.9)
    assert not evaluate_entry(quality_gate=NS(passed=True, checks={}),
                              score=score, regime='X', profile=profile).allowed


def test_loss_side_conversion_and_invalid_lots():
    from jarvis.data.symbol_registry import get_dollar_risk_per_price_unit
    info = dict(name='EURUSD', trade_tick_value_loss=1.1, trade_tick_value=1, trade_tick_size=.00001)
    assert get_dollar_risk_per_price_unit('EURUSD', info) == pytest.approx(110000)
    for bad in [dict(volume_min=.5, volume_max=.1), dict(volume_min=np.nan)]:
        assert PositionSizer.calculate_lot_size(1000, 1.1, 1.099, .5, {**info, **bad}) == 0
    assert PositionSizer.calculate_lot_size(1000, np.nan, 1.099, .5, info) == 0


def test_closed_cache_obeys_requested_age(monkeypatch):
    from jarvis.market.data_feed import DataFeedEngine
    feed = DataFeedEngine()
    feed._cache['EURUSD_H1_True'] = {'timestamp': time.time()-3, 'df': pd.DataFrame({'x': range(6)})}
    monkeypatch.setattr(feed, '_do_fetch_rates', lambda *a: 'fresh')
    assert feed.fetch_rates('EURUSD', 'H1', 3, max_age_sec=1) == 'fresh'


def test_cancel_expired_queue(monkeypatch):
    from jarvis.application import orchestrator as mod
    orch = mod.JarvisOrchestrator.__new__(mod.JarvisOrchestrator)
    orch.symbols = ['EURUSD']
    orch.opportunity_arbiter = NS(rank_and_select_best=lambda *a, **kw: (None, []))
    pending = Future()
    monkeypatch.setattr(mod._executor, 'submit', lambda *a: pending)
    def expire(*args, **kwargs):
        raise TimeoutError()
    monkeypatch.setattr(mod, 'as_completed', expire)
    orch.scan_all_modes(symbols=orch.symbols, styles=['SWING'])
    assert pending.cancelled()


def test_nonfinite_holdout_or_training_cannot_pass():
    from jarvis.backtesting.exit_geometry import cell_refusal
    row = dict(trades=100, expectancy_r=.2, train_trades=100, train_expectancy_r=.1)
    for field in ('expectancy_r', 'train_expectancy_r'):
        assert cell_refusal('EURUSD', 'SWING', {**row, field: np.nan}, 20, .01)


def test_holdout_labels_never_affect_learned_policy(monkeypatch):
    from jarvis.intelligence import winrate_targeting as wr
    from jarvis.backtesting.trade_simulator import Geometry
    geom = Geometry(tp_r=1.5, be_trigger_r=None, fast_cash_r=None, max_bars=24)
    monkeypatch.setattr(wr, 'default_geometry_grid', lambda **kwargs: [geom])
    cal = WRTargetCalibrator(folds=4, min_trades=5)
    cands = pd.DataFrame({'bar_idx': np.arange(100)*2, 'score': np.full(100, .7)})
    def run(sign):
        def simulate(**kwargs):
            return [NS(entry_idx=2*i, exit_idx=2*i+1, ai_score=.7, regime='TREND',
                       pnl_r=(1 if i < 80 else sign), is_win=(i < 80 or sign > 0),
                       result='TP' if i < 80 or sign > 0 else 'SL') for i in range(100)]
        monkeypatch.setattr(wr, 'simulate_all_candidates', simulate)
        return cal.calibrate_symbol(df=pd.DataFrame(), candidates=cands, symbol='EURUSD')
    win, loss = run(1), run(-1)
    assert win.geometry == loss.geometry
    assert win.regime_edge == loss.regime_edge
    assert win.regime_geometry == loss.regime_geometry
    assert win.score_calibration == loss.score_calibration
    assert win.oos_trades == loss.oos_trades == 20
    assert win.oos_expectancy_r == 1 and loss.oos_expectancy_r == -1

