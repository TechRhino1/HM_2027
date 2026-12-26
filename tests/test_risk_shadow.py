import numpy as np
import pandas as pd
import pytest
from tools.research.risk_review import settle
from tools.research.risk_shadow import FILE, PATH, accepts
from tools.research.momentum_forward import enter, blank


def test_no_impossible_lock():
    path = np.array([[0, 1.2, -.1, .8], [.3, .4, -.2, .1], [.15]*4])
    assert settle(path, 5, True)[0] == .15
    path[1,0] = .8
    assert settle(path, 5, True)[0] == .5
    assert settle(path, 5, False)[0] == .15


def test_research_independent():
    assert PATH != FILE
    bars = pd.DataFrame(dict(time=np.arange(150)*3600, high=np.arange(150)+1,
                             low=np.arange(150)-1, close=np.arange(150), spread=1, tick_volume=50))
    assert accepts("XAUUSD", bars, 4.5)
    assert not accepts("XAUUSD", bars, 4.51)
    assert accepts("BTCUSD", bars, 3)
    bars.loc[149,"tick_volume"] = 49
    assert not accepts("BTCUSD", bars, 3)
    with pytest.raises(ValueError):
        accepts("XAUUSD", bars.tail(60), 3)
    for sym, expected in [("BTCUSD", {"reference"}), ("XAUUSD", {"reference", "filtered"})]:
        s = blank()
        enter(s, sym, 540000, (540001000, 150, 150.1), bars, .01, research_filter=accepts)
        assert set(s["open"]) == expected
