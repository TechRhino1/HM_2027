"""Demo-only forward test of hourly_selection momentum-12-3-0.05."""
import logging
import time
from pathlib import Path

import numpy as np
import pandas as pd

from jarvis.config.settings import SETTINGS
from jarvis.data.broker_time import server_epoch_to_utc
from jarvis.execution.broker_lock import locked
from .base import _LeadBase, forward_test_enabled

log = logging.getLogger(__name__)


def signal(df):
    c = df.close
    tr = np.maximum(df.high, c.shift()) - np.minimum(df.low, c.shift())
    risk = 1.5 * tr.rolling(20).mean().iloc[-1]
    move = c.iloc[-1] - c.iloc[-13]
    if not np.isfinite([risk, move]).all() or risk <= 0 or abs(move) <= risk:
        return 0, risk
    return int(np.sign(move)), float(risk)


class GoldMomentum(_LeadBase):
    TAG = "FT_GM12"
    STRATEGY = "XAUUSD_H1_MOMENTUM"
    STYLE = "DAY_TRADING"
    SYMBOLS = ("XAUUSD",)
    next_poll = 0

    def step(self):
        if self.orch.mode != "demo" or time.monotonic() < self.next_poll:
            return
        self.next_poll = time.monotonic() + 10
        try:
            reason = self._poll()
            if reason != getattr(self, "last_reason", None):
                log.info("%s XAUUSD demo %s", self.TAG, reason)
                self.last_reason = reason
        except Exception:
            log.exception("%s demo poll failed", self.TAG)
            self.next_poll += 50

    def _poll(self):
        import MetaTrader5 as mt5

        sym = self.SYMBOLS[0]
        client = self.orch.mt5_client
        account = locked(mt5.account_info)
        if not account or account.trade_mode != mt5.ACCOUNT_TRADE_MODE_DEMO:
            return "demo account unconfirmed"
        positions = locked(mt5.positions_get, symbol=client.resolve_symbol_name(sym))
        if positions is None:
            return "positions unavailable"
        now = pd.Timestamp.now(tz="UTC")
        hour = now.floor("h")
        for pos in positions:
            if pos.magic == client.magic_number and pos.comment == f"{self.TAG}_{sym}":
                start = pd.Timestamp(server_epoch_to_utc(pos.time, mt5, (sym,))).floor("h")
                if hour >= start + pd.Timedelta(hours=3):
                    self._close(pos, "TIME_3H")
                return "managing position"
        if positions or not forward_test_enabled(self.orch) or not SETTINGS.forward_tests.gated:
            return "occupied or disabled"
        if now - hour >= pd.Timedelta(minutes=3) or self._last_bar.get(sym) == hour:
            return "waiting for next hour"
        ny = hour.tz_convert("America/New_York")
        if ny.weekday() == 5 or (ny.weekday() == 6 and ny.hour < 18) or (
            ny.weekday() == 4 and ny.hour >= 14
        ) or (ny.hour - 17) % 24 + 3 >= 24:
            return "weekend or rollover"
        df = self.orch.data_feed.fetch_rates(sym, timeframe="H1", num_bars=60, include_current_bar=False)
        if df is None or len(df) < 21 or df.attrs.get("data_source") != "LIVE_MT5":
            return "waiting for broker data"
        if pd.to_datetime(df.time.iloc[-1], utc=True) != hour - pd.Timedelta(hours=1):
            return "waiting for fresh completed H1"
        side, risk = signal(df)
        if not side:
            self._last_bar[sym] = hour
            return f"{hour} no momentum"
        point = client.get_symbol_trading_spec(sym)["point"]
        tick = client.get_tick(sym)
        if not tick or not 0 <= tick["age_s"] <= 10 or not 0 < tick["bid"] < tick["ask"]:
            return "waiting for fresh quote"
        if not (0 < df.spread.iloc[-1]*point <= risk*.05 and tick["ask"]-tick["bid"] <= risk*.05):
            return "spread outside limit"
        if self._halted():
            return "risk halt"
        # Reserve before submission, including ambiguous broker outcomes and restarts.
        state = Path("data/forward_tests") / f"gm12_{account.login}.txt"
        state.parent.mkdir(parents=True, exist_ok=True)
        epoch = int(hour.timestamp())
        if state.exists() and epoch - int(state.read_text()) < 10800:
            return "three-hour cooldown"
        state.write_text(str(epoch))
        self._last_bar[sym] = hour
        self._enter(sym, side, tick["ask" if side > 0 else "bid"], risk, 2.)
        return "entry evaluated"
