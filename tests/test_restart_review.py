from types import SimpleNamespace as NS
from tools.research.restart_review import BROKER_CUTOFF, review


def fill(pid, offset, entry, pnl=0, volume=.1, magic=888999):
    return NS(position_id=pid, time=BROKER_CUTOFF+offset, type=int(entry>0), entry=entry,
              volume=volume, price=1.1, symbol="EURUSD", magic=magic, profit=pnl, fee=-.1, reason=4)


def test_only_new_bot_positions_are_measured():
    fills = [fill(1, -20, 0), fill(1, 10, 1, 50),
             fill(2, 0, 0), fill(2, 2, 1, -5, .05), fill(2, 3, 1, 2, .05, magic=0),
             fill(3, 1, 0, magic=0), fill(3, 3, 1, 100)]
    report = review(fills, [], {2: {"strategy": "test"}})
    assert report["closed"] == report["losses"] == 1
    assert report["net"] == -3.3
    assert report["loss_details"][0]["strategy"] == "test"
    assert report["loss_details"][0]["exit_fills"] == 2


def test_partial_and_existing_trades_are_separate():
    fills = [fill(1, -10, 0), fill(2, 10, 0), fill(2, 12, 1, -5, .05)]
    positions = [NS(identifier=i, profit=1, swap=0, sl=1) for i in (1, 2)]
    report = review(fills, positions, {})
    assert report["closed"] == 0 and report["mean"] is None
    assert len(report["carried_open"]) == len(report["new_open"]) == 1
    assert report["new_open"][0]["booked_on_open"] == -5.2
    assert review(fills, positions[:1], {})["incomplete"] == ["EURUSD"]


def test_manual_stop_is_not_a_strategy_win():
    order = fill(4, 0, 0)
    order.comment = "HMAlgo2_ManualDesk"
    report = review([order, fill(4, 10, 1, 3)], [], {})
    assert report["closed"] == report["wins"] == report["net"] == 0
    assert report["manual_closed"] == 1 and report["manual_net"] == 2.8
