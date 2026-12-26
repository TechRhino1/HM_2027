"""Forward tests pass the same hard risk gates as the main engine (plan Phase 4).

2026-11-25: four EURUSD shorts stacked because forward tests sent orders directly,
skipping the risk engine, the per-symbol cap, and (for two of them) the news gate.
"""
from types import SimpleNamespace
from unittest.mock import MagicMock, patch
import pytest

from jarvis.data.schemas import AccountSnapshot, PositionSnapshot
from jarvis.forward_tests.research_leads import gated_forward_entry
from jarvis.observability import decision_journal as dj
from jarvis.risk.risk_engine import RiskEngine
from jarvis.risk import trade_guard as tg

ACCOUNT = AccountSnapshot(login=1, server="demo", balance=10_000.0, equity=10_000.0, margin=0.0,
                          free_margin=10_000.0, margin_level=0.0, leverage=100)


def _ft_pos(ticket, tag):
    return PositionSnapshot(ticket=ticket, symbol="EURUSD#", type="SELL", volume=0.01, open_price=1.0947,
                            current_price=1.0947, sl=1.1015, tp=0.0, profit=0.0, swap=0.0, commission=0.0,
                            open_time="2026-11-25 14:23:00", magic=888999, comment=tag)


def _orch(positions):
    o = SimpleNamespace(mode="demo", risk_engine=RiskEngine(is_backtest=True), mt5_client=MagicMock(),
                        state_manager=SimpleNamespace(is_safe_mode=False), execution_engine=MagicMock())
    o.mt5_client.get_account_snapshot.return_value = ACCOUNT
    o.mt5_client.get_open_positions.return_value = list(positions)
    o.mt5_client.get_symbol_trading_spec.return_value = {"volume_min": 0.01, "volume_step": 0.01,
                                                         "trade_contract_size": 100000.0, "point": 0.00001,
                                                         "trade_tick_value": 1.0, "trade_tick_size": 0.00001}
    o.mt5_client.send_market_order.return_value = {"status": "FILLED", "ticket": 99, "position_id": 99, "price": 1.0947}
    o.execution_engine._pre_send_verify.return_value = None
    return o


def test_third_stacked_forward_test_entry_is_refused_and_journaled(monkeypatch):
    from jarvis.config.settings import SETTINGS
    monkeypatch.setattr(SETTINGS.forward_tests, "max_real_positions", 0)  # exercise the per-symbol cap itself
    o = _orch([_ft_pos(1, "FT_TR_EURUSD_H4_T1"), _ft_pos(2, "FT_TR_EURUSD_H4_T3")])
    dj._LAST.clear()
    with patch.object(dj, "record_dispatch") as rec:
        res = gated_forward_entry(o, "EURUSD", "SELL", 0.01, stop=1.1015, tp=0.0, ref=1.0947,
                                  comment="FT_ESW_EURUSD", style="SWING", strategy="ESW")
    assert res["status"] == "BLOCKED" and "HARD_SYMBOL_LIMIT" in res["reason"]
    o.mt5_client.send_market_order.assert_not_called()
    row = rec.call_args[0][0]
    assert row["origin"] == "forward_test:FT_ESW_EURUSD" and row["blocked_by"] == "HARD_SYMBOL_LIMIT"


def test_clean_forward_test_entry_still_sends_its_own_order():
    o = _orch([])
    tg._RECENT_SENDS.clear()
    with patch.object(dj, "record_dispatch"):
        res = gated_forward_entry(o, "EURUSD", "SELL", 0.01, stop=1.1015, tp=0.0, ref=1.0947,
                                  comment="FT_ESW_EURUSD", style="SWING", strategy="ESW")
    assert res["status"] == "FILLED"
    kwargs = o.mt5_client.send_market_order.call_args.kwargs
    assert kwargs["comment"] == "FT_ESW_EURUSD" and kwargs["tp_price"] == 0.0  # geometry untouched
    o.execution_engine._pre_send_verify.assert_called_once()
    assert tg._RECENT_SENDS  # recorded for the duplicate rule


def test_verifier_block_stops_a_forward_test_entry():
    o = _orch([])
    o.execution_engine._pre_send_verify.return_value = {"status": "BLOCKED", "reason": "VERIFIER_BLOCKED_RISK: x"}
    with patch.object(dj, "record_dispatch"):
        res = gated_forward_entry(o, "EURUSD", "BUY", 0.01, stop=1.0900, tp=0.0, ref=1.0947,
                                  comment="FT_TR_EURUSD_H4_T1")
    assert res["status"] == "BLOCKED"
    o.mt5_client.send_market_order.assert_not_called()


def test_drawdown_halt_blocks_forward_tests_too():
    o = _orch([])
    with patch.object(o.risk_engine.drawdown_guard, "check_limits",
                      return_value={"passed": False, "breaches": ["Max Weekly Loss breached (10.49% >= 10.00%)."]}), \
         patch.object(dj, "record_dispatch"):
        res = gated_forward_entry(o, "EURUSD", "BUY", 0.01, stop=1.0900, tp=0.0, ref=1.0947,
                                  comment="FT_TR_EURUSD_H4_T1")
    assert res["status"] == "BLOCKED" and "Weekly" in res["reason"]
    assert res["pre_send_rejected"] is True


@pytest.mark.parametrize("strategy,hour", [("GoldMomentum",12), ("BitcoinMomentum",12), ("Ger40Breakout",8)])
def test_forward_entry_rechecks_next_bar_after_block(monkeypatch, tmp_path, strategy, hour):
    import sys
    import pandas as pd
    from jarvis.config.settings import SETTINGS
    from jarvis.forward_tests import gold_momentum

    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(SETTINGS.forward_tests, "gated", True)
    monkeypatch.setattr(gold_momentum, "forward_test_enabled", lambda _: True)
    terminal = SimpleNamespace(ACCOUNT_TRADE_MODE_DEMO=0, terminal_info=lambda: SimpleNamespace(connected=True), account_info=lambda: SimpleNamespace(
        login=1, trade_mode=0), positions_get=lambda **_: ())
    monkeypatch.setitem(sys.modules, "MetaTrader5", terminal)
    strategy_class = getattr(gold_momentum, strategy)
    period = pd.Timedelta(strategy_class.PERIOD)
    bar = pd.Timestamp("2026-12-21", tz="UTC") + pd.Timedelta(hours=hour)
    monkeypatch.setattr(pd.Timestamp, "now", staticmethod(lambda **_: bar))
    orch = _orch([])
    orch.mt5_client.get_tick.return_value = dict(bid=3642.53, ask=3642.83, age_s=0.5)
    orch.mt5_client.get_symbol_trading_spec.return_value = {"point": .01}
    orch.data_feed = MagicMock()
    def broker_bars(*_, **__):
        frame = pd.DataFrame({
            "time": pd.date_range(end=bar-period, periods=60, freq=period),
            "spread": [30]*60,
        })
        frame.attrs["data_source"] = "LIVE_MT5"
        return frame
    orch.data_feed.fetch_rates.side_effect = broker_bars
    monkeypatch.setattr(strategy_class, "evaluate", lambda *_: (-1, 20.85))
    monkeypatch.setattr(strategy_class, "_halted", lambda _: False)
    engine = strategy_class(orch)
    reason = "DAILY_LOSS_BUDGET: projected loss exceeds 5%"
    orch.risk_engine.authorize_forward_test = MagicMock(
        return_value={"authorized": False, "reasons": [reason]})
    with patch.object(dj, "record_dispatch"):
        assert reason in engine._poll()
        orch.mt5_client.send_market_order.assert_not_called()
        assert engine._poll() == "waiting for next bar"
        assert strategy_class(orch)._poll() == "signal bar already attempted"
        bar += period
        # Same account remains blocked. The next fresh signal reaches the risk gate again.
        assert reason in strategy_class(orch)._poll()
    assert orch.risk_engine.authorize_forward_test.call_count == 2


def test_entry_bracket_is_repriced_to_the_live_quote():
    """ETHUSD #2007190343: signal close 1631.18, fill 1638.57, stop left anchored to the close."""
    o = _orch([])
    o.mt5_client.get_tick.return_value = {"bid": 1.0950, "ask": 1.0952, "age_s": 0.5}
    tg._RECENT_SENDS.clear()
    with patch.object(dj, "record_dispatch"):
        res = gated_forward_entry(o, "EURUSD", "SELL", 0.01, stop=1.1015, tp=1.0800, ref=1.0947,
                                  comment="FT_ESW_EURUSD", style="SWING", strategy="ESW")
    assert res["status"] == "FILLED"
    kw = o.mt5_client.send_market_order.call_args.kwargs
    assert abs(kw["sl_price"] - (1.1015 + 0.0003)) < 1e-9  # same 0.0068 distance from the bid
    assert abs(kw["tp_price"] - (1.0800 + 0.0003)) < 1e-9
    assert abs(kw["reference_price"] - 1.0950) < 1e-9


def test_stale_signal_is_skipped_when_price_ran_half_a_stop_away():
    o = _orch([])
    o.mt5_client.get_tick.return_value = {"bid": 1.0990, "ask": 1.0992, "age_s": 0.5}  # +0.0043 vs 0.0068 stop
    with patch.object(dj, "record_dispatch") as rec:
        res = gated_forward_entry(o, "EURUSD", "SELL", 0.01, stop=1.1015, tp=0.0, ref=1.0947,
                                  comment="FT_TR_EURUSD_H4_T1")
    assert res["status"] == "BLOCKED" and res["reason"].startswith("STALE_SIGNAL")
    o.mt5_client.send_market_order.assert_not_called()
    assert rec.call_args[0][0]["blocked_by"] == "STALE_SIGNAL"


def test_demo_limit_allows_gold_after_btc_and_sol_and_blocks_fifth(monkeypatch):
    from jarvis.config.settings import SETTINGS
    monkeypatch.setattr(SETTINGS.forward_tests, "max_real_positions", 2)
    monkeypatch.setattr(SETTINGS.forward_tests, "max_demo_positions", 4)
    assert SETTINGS.forward_tests.position_limit("live") == 2
    assert SETTINGS.forward_tests.position_limit("paper") == 2
    for count in (2, 3, 4):
        positions = [_ft_pos(i, tag) for i, tag in enumerate(
            ["FT_BM48_BTCUSD", "FT_SOL_H4", "FT_GV5_GER40", "FT_IBS"][:count])]
        orch = _orch(positions)
        orch.risk_engine.authorize_forward_test = MagicMock(return_value={"authorized": True})
        with patch.object(dj, "record_attempt"), patch.object(tg, "note_sent"):
            result = gated_forward_entry(orch, "XAUUSD", "SELL", .01, 3647, 3581, 3625,
                                         comment="FT_GM12_XAUUSD")
        if count < 4:
            assert result["status"] == "FILLED"
            orch.risk_engine.authorize_forward_test.assert_called_once()
        else:
            assert result["reason"].startswith("MAX_REAL_POSITIONS")
            orch.mt5_client.send_market_order.assert_not_called()


def test_only_one_real_forward_test_position_at_a_time(monkeypatch):
    """2026-12-02: max_real_positions = 1 (min lots at $449 imply -50% years). Shadow is unaffected."""
    from jarvis.config.settings import SETTINGS
    monkeypatch.setattr(SETTINGS.forward_tests, "max_demo_positions", 0)
    monkeypatch.setattr(SETTINGS.forward_tests, "max_real_positions", 1)
    o = _orch([_ft_pos(1, "FT_UJST")])                      # USDJPY carry already holds the one slot
    with patch.object(dj, "record_dispatch") as rec:
        res = gated_forward_entry(o, "US500", "BUY", 0.1, stop=7300.0, tp=0.0, ref=7400.0,
                                  comment="FT_IBS", style="D1_SWING", strategy="INDEX_IBS_D1")
    assert res["status"] == "BLOCKED" and res["reason"].startswith("MAX_REAL_POSITIONS")
    o.mt5_client.send_market_order.assert_not_called()
    assert rec.call_args[0][0]["blocked_by"] == "MAX_REAL_POSITIONS"


def test_manual_positions_do_not_use_the_slot_and_zero_disables_the_cap(monkeypatch):
    from jarvis.config.settings import SETTINGS
    monkeypatch.setattr(SETTINGS.forward_tests, "max_demo_positions", 0)
    monkeypatch.setattr(SETTINGS.forward_tests, "max_real_positions", 1)
    manual = _ft_pos(7, "")                                  # opened by hand: no FT_ comment
    o = _orch([manual])
    res = gated_forward_entry(o, "EURUSD", "SELL", 0.01, stop=1.1015, tp=0.0, ref=1.0947,
                              comment="FT_X", style="SWING", strategy="X")
    assert not str(res.get("reason", "")).startswith("MAX_REAL_POSITIONS")
    monkeypatch.setattr(SETTINGS.forward_tests, "max_real_positions", 0)
    o = _orch([_ft_pos(1, "FT_UJST")])
    res = gated_forward_entry(o, "US500", "BUY", 0.1, stop=7300.0, tp=0.0, ref=7400.0,
                              comment="FT_IBS", style="D1_SWING", strategy="INDEX_IBS_D1")
    assert not str(res.get("reason", "")).startswith("MAX_REAL_POSITIONS")
