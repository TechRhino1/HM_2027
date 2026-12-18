import pandas as pd
import pytest

from jarvis.backtesting.engine import floor_volume
from jarvis.data.mt5_history import validate_real_market_data
from jarvis.data.symbol_registry import resolve
from jarvis.intelligence.symbol_profile_config import get_symbol_profile_config


@pytest.mark.parametrize("symbol,step", [("CA60Cash#", .1), ("NETH25", .1), ("CHN50", .01)])
def test_index_profile(symbol, step):
    p = get_symbol_profile_config(symbol)
    s = resolve(symbol)
    assert p.asset_class == "INDEX"
    assert p.contract_size == s.contract_size == 1
    assert p.pip_size == s.pip_size
    assert p.min_volume == p.volume_step == step


def test_cash_index_reopens_do_not_mask_real_gaps():
    times = [d + pd.Timedelta(hours=h) for d in pd.bdate_range("2026-01-01", periods=40)
             for h in (6, 10, 14, 18)]
    df = pd.DataFrame(dict(time=times, open=11, high=12, low=10, close=11))
    assert validate_real_market_data(df, "CA60", "INDEX", 240).ok
    assert not validate_real_market_data(df, "BTCUSD", "CRYPTO", 240).ok
    assert not validate_real_market_data(df[df.time.dt.hour != 10], "CA60", "INDEX", 240).ok


def test_floor_volume_never_rounds_up():
    assert floor_volume(.0199, .01) == .01
    assert floor_volume(.0099, .01) == 0
    assert floor_volume(.025, .001) == .025
    assert floor_volume(.3, .1) == .3
    with pytest.raises(ValueError):
        floor_volume(.1, 0)


def test_shadow_closed_bars_gap_and_tie(tmp_path):
    from jarvis.forward_tests.gold_breakout_paper import GoldBreakoutPaper, bracket
    import numpy as np
    import json
    ts = pd.date_range("2026-12-21", periods=34, freq="h", tz="UTC")
    df = pd.DataFrame(dict(time=ts, open=100., high=101., low=99., close=100., spread=10.))
    df.loc[20, ["high", "close"]] = [103.,102.]
    obj = GoldBreakoutPaper(None, tmp_path)
    obj.record(df.iloc[:21], ts[21] - pd.Timedelta(minutes=1))
    assert not obj.state_path.exists()
    obj.record(df.iloc[:21], ts[21])
    assert json.loads(obj.state_path.read_text())["pending"]["side"] == 1
    obj.record(df.iloc[:33], ts[33])
    assert not obj.path.exists()
    obj.record(df, ts[-1] + pd.Timedelta(hours=1))
    GoldBreakoutPaper(None,tmp_path).record(df, ts[-1]+pd.Timedelta(hours=1))
    row = json.loads(obj.path.read_text())
    assert row["stress_r"] < row["net_r"] < 0
    opens = np.full(13, 100.)
    assert bracket(1,1,opens,opens+3,opens-2,np.zeros(13)) == -1
    assert bracket(-1,1,opens,opens+2,opens-3,np.zeros(13)) == -1
    gaps = opens.copy()
    gaps[1] = 97
    assert bracket(1,1,gaps,opens,opens,np.zeros(13)) == -3
