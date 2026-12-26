"""Demo-only momentum and volume breakout forward tests."""
import logging
import time
from pathlib import Path

import numpy as np
import pandas as pd

from jarvis.config.settings import SETTINGS
from jarvis.data.broker_time import server_epoch_to_utc
from jarvis.execution.broker_lock import locked
from .base import _LeadBase, forward_test_enabled
from . import momentum_trials as trials

log = logging.getLogger(__name__)


def signal(df, length=12):
    c = df.close
    tr = np.maximum(df.high, c.shift()) - np.minimum(df.low, c.shift())
    risk = 1.5 * tr.rolling(20).mean().iloc[-1]
    move = c.iloc[-1] - c.iloc[-length-1]
    if not np.isfinite([risk, move]).all() or risk <= 0 or abs(move) <= risk:
        return 0, risk
    return int(np.sign(move)), float(risk)


class _BarForwardTest(_LeadBase):
    next_poll = 0
    PERIOD = "1h"
    ENTRY_SECONDS = 180
    HISTORY = 60
    CHECK_CONNECTION = False

    def evaluate(self, df):
        return signal(df, self.LENGTH)

    def step(self):
        if self.orch.mode != "demo" or time.monotonic() < self.next_poll:
            return
        self.next_poll = time.monotonic() + 10
        try:
            reason = self._poll()
            if reason != getattr(self, "last_reason", None):
                log.info("%s %s demo %s", self.TAG, self.SYMBOLS[0], reason)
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
        if self.CHECK_CONNECTION:
            terminal = locked(mt5.terminal_info)
            if not terminal or not terminal.connected:
                # Cached account and position data survive a disconnect. Do
                # not resolve broker time from stale ticks, consume an entry
                # or repeatedly submit a known-impossible close. The next
                # connected poll re-reads positions and handles overdue exits.
                return "MT5 offline; rechecking positions on reconnect"
        positions = locked(mt5.positions_get, symbol=client.resolve_symbol_name(sym))
        if positions is None:
            return "positions unavailable"
        now = pd.Timestamp.now(tz="UTC")
        bar = now.floor(self.PERIOD)
        original_tag = f"{self.TAG}_{sym}"
        candidate_tag = trials.TAGS.get(sym) if self.CHECK_CONNECTION else None
        for pos in positions:
            if pos.magic == client.magic_number and (pos.comment == original_tag or
                                                    (candidate_tag and pos.comment == candidate_tag)):
                start = pd.Timestamp(server_epoch_to_utc(pos.time, mt5, (sym,))).floor(self.PERIOD)
                if bar >= start + pd.Timedelta(minutes=self.HOLD_MIN):
                    self._close(pos, self.EXIT_REASON)
                return "managing position"
        if positions or not forward_test_enabled(self.orch) or not SETTINGS.forward_tests.gated:
            return "occupied or disabled"
        if now - bar >= pd.Timedelta(seconds=self.ENTRY_SECONDS) or self._last_bar.get(sym) == bar:
            return "waiting for next bar"
        if not self.entry_hour(bar):
            return "outside session or rollover"
        df = self.orch.data_feed.fetch_rates(sym, timeframe=self.TF, num_bars=self.HISTORY, include_current_bar=False)
        if df is None or len(df) < max(21, self.LENGTH+1) or df.attrs.get("data_source") != "LIVE_MT5":
            return "waiting for broker data"
        if pd.to_datetime(df.time.iloc[-1], utc=True) != bar - pd.Timedelta(self.PERIOD):
            return f"waiting for fresh completed {self.TF}"
        side, risk = self.evaluate(df)
        if not side:
            self._last_bar[sym] = bar
            return f"{bar} no qualifying signal"
        point = client.get_symbol_trading_spec(sym)["point"]
        tick = client.get_tick(sym)
        if not tick or not 0 <= tick["age_s"] <= 10 or not 0 < tick["bid"] < tick["ask"]:
            return "waiting for fresh quote"
        if not (0 < df.spread.iloc[-1]*point <= risk*self.CAP and tick["ask"]-tick["bid"] <= risk*self.CAP):
            return "spread outside limit"
        if self._halted():
            return "risk halt"
        # No parallel order path. Both versions share the slot, reservation,
        # timeout handling, sizing and the original pre-send risk checks.
        upgraded = bool(candidate_tag and self.orch.mode == "demo"
                        and trials.released(sym, account, now.timestamp()))
        if upgraded and not trials.confirms(sym, df, side, risk):
            self._last_bar[sym] = bar
            return "validated momentum filter declined signal"
        # Reserve before submission, including ambiguous broker outcomes and restarts.
        state = Path("data/forward_tests") / f"{self.STATE}_{account.login}.txt"
        state.parent.mkdir(parents=True, exist_ok=True)
        epoch = int(bar.timestamp())
        # Hold time governs exits. Once flat, each new completed bar is eligible.
        if state.exists() and epoch <= int(state.read_text()):
            return "signal bar already attempted"
        state.write_text(str(epoch))
        self._last_bar[sym] = bar
        kwargs = {"comment": candidate_tag} if upgraded else {}
        result = self._enter(sym, side, tick["ask" if side > 0 else "bid"], risk, 2., **kwargs)
        if not result:
            return "entry skipped or unconfirmed"
        if result.get("status") == "BLOCKED" and result.get("pre_send_rejected"):
            # No broker call occurred. Re-evaluate once on the next poll with
            # a fresh quote and all checks, still inside the entry window.
            retry = result.get("timeout_only") and getattr(self, "_retry_bar", None) != bar
            if retry:
                self._retry_bar = bar
                self._last_bar.pop(sym, None)
                state.write_text(str(epoch - 1))
                return "verifier timeout, rechecking once"
            return f"pre-send rejected: {result.get('reason') or 'reason unavailable'}"
        return f"entry {result.get('status', 'unconfirmed')}"


class GoldMomentum(_BarForwardTest):
    CHECK_CONNECTION = True
    HOLD_MIN, EXIT_REASON = 180, "TIME_3H"
    TAG = "FT_GM12"
    STRATEGY = "XAUUSD_H1_MOMENTUM"
    STYLE = "DAY_TRADING"
    SYMBOLS = ("XAUUSD",)
    LENGTH, HOLD, CAP, STATE = 12, 3, .05, "gm12"

    @staticmethod
    def entry_hour(hour):
        ny = hour.tz_convert("America/New_York")
        if ny.weekday() == 5 or (ny.weekday() == 6 and ny.hour < 18) or (
            ny.weekday() == 4 and ny.hour >= 14
        ) or (ny.hour - 17) % 24 + 3 >= 24:
            return False
        return True


class BitcoinMomentum(_BarForwardTest):
    """crypto_regimes active-48-8. Crypto also trades on weekends."""
    CHECK_CONNECTION = True
    HOLD_MIN, EXIT_REASON = 480, "TIME_8H"
    TAG = "FT_BM48"
    STRATEGY = "BTCUSD_H1_SESSION_MOMENTUM"
    STYLE = "DAY_TRADING"
    SYMBOLS = ("BTCUSD",)
    LENGTH, HOLD, CAP, STATE = 48, 8, .25, "bm48"

    @classmethod
    def entry_hour(cls, hour):
        ny = hour.tz_convert("America/New_York")
        return 12 <= hour.hour < 18 and (ny.hour - 17) % 24 + cls.HOLD < 24


class Ger40Breakout(_BarForwardTest):
    # Match the M5 volume_break study using only completed bars.
    TAG = "FT_GV5"
    STRATEGY = "GER40_M5_VOLUME_BREAKOUT"
    STYLE = "SCALP"
    SYMBOLS = ("GER40",)
    TF = "M5"
    PERIOD = "5min"
    ENTRY_SECONDS = 45
    HISTORY = 180
    LENGTH = 35
    HOLD_MIN, EXIT_REASON = 30, "TIME_30M"
    CAP, STATE = .20, "gv5"

    @staticmethod
    def entry_hour(bar):
        return bar.weekday() < 5 and 7 <= bar.hour < 11

    def evaluate(self, df):
        volume = df.volume.iloc[-36:]
        if not np.isfinite(volume).all() or volume.iloc[-1] <= volume.median():
            return 0, 0
        close = df.close
        prior = df.iloc[-13:-1]
        side = int(close.iloc[-1] > prior.high.max()) - int(close.iloc[-1] < prior.low.min())
        if not side:
            return 0, 0
        times = pd.DatetimeIndex(pd.to_datetime(df.time, utc=True))
        if not times.is_monotonic_increasing or not times.is_unique:
            return 0, 0
        boundary = (times[-1] + pd.Timedelta(minutes=5)).floor("h")
        hourly = pd.Series(close.to_numpy(), index=times).resample("1h", closed="left", label="right").last().dropna()
        completed = hourly.loc[:boundary]
        if len(completed) < 7 or completed.index[-1] != boundary or side * (completed.iloc[-1] - completed.iloc[-7]) <= 0:
            return 0, 0
        tr = np.maximum(df.high, close.shift()) - np.minimum(df.low, close.shift())
        risk = 2 * tr.rolling(20).mean().iloc[-1]
        return (side, float(risk)) if np.isfinite(risk) and risk > 0 else (0, 0)
