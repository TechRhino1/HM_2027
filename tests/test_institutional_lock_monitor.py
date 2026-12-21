"""The live monitor on trading.exit_mode="institutional_lock": banks half at +1R when the position can
be split, floors a min-lot position at +0.3R, and runs no discretionary layer (2026-11-24 replay)."""
import pytest

from jarvis.execution.exit_policy import ExitPolicy, institutional_lock
from tests.test_exit_state_and_clamp_fixes import _monitor
from jarvis.data.schemas import PositionSnapshot
from jarvis.execution.position_monitor import JARVIS_MAGIC_NUMBER

pytestmark = pytest.mark.usefixtures("managed_gold_exit")


@pytest.mark.parametrize("mode,tag,price,expected", [
    ("demo", "FT_GAS", 3676.40, None),
    ("demo", "FT_GAS", 3689.93, 3679.17),
    ("demo", "FT_GM12_XAUUSD", 3676.40, None),
    ("demo", "FT_GM12_XAUUSD", 3677.30, 3663.76),  # 8% breakeven buffer exceeds 5% floor
    ("demo", "FT_GM12_XAUUSD", 3689.93, 3667.52),
    ("live", "FT_GM12_XAUUSD", 3689.93, None),
    ("live", "FT_GAS", 3689.93, None),
])
def test_gold_asia_wide_stop(monkeypatch, mode, tag, price, expected):
    from types import SimpleNamespace
    from jarvis.forward_tests import modes
    from jarvis.config.settings import SETTINGS
    monkeypatch.setattr(modes, "_ENGINE", SimpleNamespace(mode=mode))
    monkeypatch.setattr(SETTINGS.trading, "exit_mode", "institutional_lock")
    mon, client = _monitor({"sl": 3629.18, "volume_initial": 0.01})
    client.get_symbol_trading_spec.return_value = {"volume_min": 0.01, "volume_step": 0.01}
    ctx, _ = mon._ctx_cache["XAUUSD"]
    ctx.current_price, ctx.bid, ctx.ask = price, price, price + .24
    mon._get_context = lambda *a, **k: ctx
    mon._fold_bar_extremes = lambda *a, **k: None
    pos = _buy(.01, price)
    pos.symbol, pos.comment = "GOLD.i#", tag
    pos.open_price, pos.sl, pos.tp, pos.profit = 3661.20, 3629.18, 0, price - 3661.20
    mon._manage_single_position(pos)
    assert mon._initial_sl[401] == 3629.18
    assert mon._exit_policy[401].be_at_r == 1
    client.close_position.assert_not_called()
    stops = [c.kwargs.get("sl", c.args[1] if len(c.args) > 1 else None)
             for c in client.modify_position.call_args_list]
    if expected is None:
        assert not stops
    else:
        assert stops and stops[-1] == pytest.approx(expected, abs=.02)


def _buy(volume, price):
    # entry 2400, original stop 2390 -> 1R = 10
    return PositionSnapshot(ticket=401, symbol="XAUUSD", type="BUY", volume=volume, open_price=2400.0,
                            current_price=price, sl=2390.0, tp=2440.0, profit=(price - 2400.0) * volume,
                            swap=0.0, commission=0.0, open_time="2020-01-01T00:00:00+00:00", magic=JARVIS_MAGIC_NUMBER)


def _run(volume, price):
    mon, client = _monitor({"sl": 2390.0, "volume_initial": volume})
    client.get_symbol_trading_spec.return_value = {"volume_min": 0.01, "volume_step": 0.01}
    ctx, ts = mon._ctx_cache["XAUUSD"]
    ctx.current_price, ctx.bid, ctx.ask = price, price - 0.1, price + 0.1   # the monitor prices off the context
    mon._exit_policy[401] = institutional_lock(ExitPolicy.for_symbol("XAUUSD", trade_style="SWING"))
    mon._manage_single_position(_buy(volume, price))
    return client


def test_splittable_position_banks_half_and_locks_above_entry():
    client = _run(1.0, 2411.0)  # +1.1R
    vols = [c.kwargs.get("volume") for c in client.close_position.call_args_list]
    assert 0.5 in vols
    sls = [c.kwargs.get("sl", c.args[1] if len(c.args) > 1 else None) for c in client.modify_position.call_args_list]
    assert any(s and s > 2400.0 for s in sls)


def test_min_lot_position_is_floored_not_split():
    client = _run(0.01, 2411.0)
    assert not [c for c in client.close_position.call_args_list if c.kwargs.get("volume")]
    sls = [c.kwargs.get("sl", c.args[1] if len(c.args) > 1 else None) for c in client.modify_position.call_args_list]
    assert any(s and s >= 2403.0 for s in sls)   # +0.3R floor (or the 0.7R trail above it)


def test_legacy_partial_still_banks_half_of_a_splittable_lot():
    """The 0.02 hardcode is gone; the broker min lot/step below it decides (2026-11-26)."""
    import dataclasses
    mon, client = _monitor({"sl": 2390.0, "volume_initial": 0.02})
    client.get_symbol_trading_spec.return_value = {"volume_min": 0.01, "volume_step": 0.01}
    ctx, _ = mon._ctx_cache["XAUUSD"]
    ctx.current_price, ctx.bid, ctx.ask = 2411.0, 2410.9, 2411.1
    mon._exit_policy[401] = dataclasses.replace(ExitPolicy.for_symbol("XAUUSD", trade_style="SWING"),
                                                profit_locks=True, fast_cash_r=1.0, fast_cash_volume_pct=0.5)
    mon._manage_single_position(_buy(0.02, 2411.0))
    assert 0.01 in [c.kwargs.get("volume") for c in client.close_position.call_args_list]


def test_legacy_partial_skips_an_unsplittable_min_lot():
    import dataclasses
    mon, client = _monitor({"sl": 2390.0, "volume_initial": 0.01})
    client.get_symbol_trading_spec.return_value = {"volume_min": 0.01, "volume_step": 0.01}
    ctx, _ = mon._ctx_cache["XAUUSD"]
    ctx.current_price, ctx.bid, ctx.ask = 2411.0, 2410.9, 2411.1
    mon._exit_policy[401] = dataclasses.replace(ExitPolicy.for_symbol("XAUUSD", trade_style="SWING"),
                                                profit_locks=True, fast_cash_r=1.0, fast_cash_volume_pct=0.5)
    mon._manage_single_position(_buy(0.01, 2411.0))
    assert not [c for c in client.close_position.call_args_list if c.kwargs.get("volume")]


def _policy_for(symbol, comment, live_px, peak_px):
    """The stop the live monitor asks for on a min-lot SELL (entry 46398.05, 1R = 930.26) after a peak."""
    from types import SimpleNamespace
    mon, client = _monitor({"sl": 47328.31, "volume_initial": 0.01})
    ctx, ts = mon._ctx_cache["XAUUSD"]
    ctx.current_price, ctx.bid, ctx.ask = live_px, live_px - 1.0, live_px
    mon._get_context = lambda *a, **k: ctx
    mon._fold_bar_extremes = lambda *a, **k: None
    mon._highest_favorable_price[401] = peak_px
    mon._peak_mfe[401] = 46398.05 - peak_px
    pos = PositionSnapshot(ticket=401, symbol=symbol, type="SELL", volume=0.01, open_price=46398.05,
                           current_price=live_px, sl=47328.31, tp=41761.75, profit=0.0, swap=0.0, commission=0.0,
                           open_time="2020-01-01T00:00:00+00:00", magic=JARVIS_MAGIC_NUMBER, comment=comment)
    mon._manage_single_position(pos)
    sls = [c.kwargs.get("sl", c.args[1] if len(c.args) > 1 else None) for c in client.modify_position.call_args_list]
    return mon._exit_policy[401], sls


def test_engine_crypto_trails_one_r_behind_the_peak(monkeypatch):
    """BTCUSD #2028120313 (2026-12-15) peaked at +2.9R and its stop never moved."""
    from jarvis.config.settings import SETTINGS
    monkeypatch.setattr(SETTINGS.trading, "exit_mode", "institutional_lock")
    monkeypatch.setattr(SETTINGS.trading, "exit_hold_symbols", ["BTCUSD", "ETHUSD", "SOLUSD"])
    pol, sls = _policy_for("BTCUSD#", "HMA2_SWNG_TREN_DEMO", 43700.0, 43677.35)
    assert (pol.be_at_r, pol.trail_r) == (1.5, 1.0)
    assert sls and sls[-1] == pytest.approx(43677.35 + 930.26, abs=1.0)
    _, early = _policy_for("BTCUSD#", "HMA2_SWNG_TREN_DEMO", 45200.0, 45150.0)   # peak +1.34R: not yet
    assert not early


def test_forward_test_exits_by_symbol(monkeypatch):
    """Overnight SOL forward test holds; the gold Asia trade locks at +1R and trails 0.7R behind the peak."""
    from jarvis.config.settings import SETTINGS
    monkeypatch.setattr(SETTINGS.trading, "exit_mode", "institutional_lock")
    monkeypatch.setattr(SETTINGS.trading, "exit_hold_symbols", ["BTCUSD", "ETHUSD", "SOLUSD"])
    pol, sls = _policy_for("SOLUSD#", "FT_SOL_H4", 43700.0, 43677.35)
    assert pol.be_at_r == float("inf") and not sls
    pol, sls = _policy_for("GOLD.i#", "FT_GAS", 43700.0, 43677.35)
    assert (pol.be_at_r, pol.trail_r) == (1.0, 0.7) and sls
