"""Side-neutral risk units. Research never issues broker commands."""
from __future__ import annotations

import math
from dataclasses import dataclass

MODES = ("baseline", "be_half", "be_one", "lock_half", "lock_one", "cut_half",
         "staged", "structure", "invalidation", "adaptive")
FIXED = {"be_half": (.5, 0.), "be_one": (1., 0.), "lock_half": (.5, .2),
         "lock_one": (1., .5)}
# No scanner study, proxy breakout or old demo sample can authorize an exit.
# Only independently reviewed matched demo cohorts can be released here.
RELEASES = {}


@dataclass(frozen=True)
class Frame:
    current: float
    peak: float
    atr: float
    support: float
    momentum: float
    age: float  # elapsed fraction of the intended horizon, never actual exit time

    @property
    def failed(self):
        return self.current < self.support and self.momentum < -max(.1, .5 * self.atr)

    @property
    def strong(self):
        return self.momentum >= max(.15, .5 * self.atr) and self.peak - self.current < .25


def floor(mode, f):
    """Proposed next stop in R. An invalidation is a next-quote paper exit."""
    if mode in FIXED:
        trigger, lock = FIXED[mode]
        return lock if f.peak >= trigger else -1.
    if mode == "cut_half":
        return -.5
    if mode == "baseline":
        return -1.
    if mode not in MODES:
        raise ValueError(mode)
    stale = f.age >= .75 and f.current < -.2 and f.peak < .25 and f.momentum < 0
    if mode in ("adaptive", "invalidation") and (f.failed or stale):
        return math.inf
    if mode == "invalidation":
        return -1.
    staged = .5 if f.peak >= 1 else .2 if f.peak >= .5 else -1.
    trail = max(f.support - .15 * f.atr, f.peak - max(.4, (2 if f.strong else 1.25) * f.atr))
    if mode == "structure":
        return trail if f.peak >= 1 else -1.
    if f.peak >= 1.5:
        staged = max(staged, trail)
    return staged


def confirmed_floor(state, frame):
    """BTC paper challenger. Keep hard stops and staged protection active."""
    prior = state.pop("breach", None)
    if prior is not None and frame.current < prior and frame.current < 0 and frame.momentum < 0:
        return math.inf
    if floor("invalidation", frame) == math.inf:
        state["breach"] = frame.support if frame.failed else -.2
    # A previous peak alone is insufficient to make an unreachable new lock
    # an exit. Arm it only when the completed bar still permits the stop.
    proposed = floor("staged", frame)
    return proposed if proposed < frame.current else state["stop"]


def advance(book, opening, low, high, frame, target, *, compare_btc=False):
    """Executable-side R bar. Previous stops first, gap through fills at open.
    No retrospective fills at newly discovered highs. Only update after close.
    """
    for mode in (("baseline", "adaptive", "confirmed") if compare_btc else MODES):
        state = book.setdefault(mode, {"stop": -.5 if mode == "cut_half" else -1.})
        if "exit" in state:
            continue
        if state.get("pending"):
            state["exit"] = opening
        elif opening >= target:
            state["exit"] = target
        elif low <= state["stop"]:
            state["exit"] = min(opening, state["stop"])
        elif high >= target:
            state["exit"] = target
        else:
            new = confirmed_floor(state, frame) if mode == "confirmed" else floor(mode, frame)
            if new >= frame.current and new > state["stop"]:
                state["pending"] = True
            elif new < frame.current:
                state["stop"] = max(state["stop"], new)


def eligible(train, test, forward):
    """Screen paired, cost-stressed improvements in three independent windows."""
    for row, minimum in ((train, 60), (test, 40), (forward, 40)):
        if not row or row.get("n", 0) < minimum or row.get("days", 0) < 15:
            return False
        if not (row.get("stress", 0) > 0 and row.get("lower", 0) > 0
                and row.get("dd", math.inf) <= row.get("base_dd", -1)):
            return False
    return forward.get("source") == "matched_demo" and forward.get("complete") is True


def released_stop(pos, symbol, style, frame, initial, current_sl, demo, fresh_entry):
    """Tighten only. Existing, manual, FT and non-demo positions stay untouched."""
    if (not demo or not fresh_entry or pos.magic != 888999 or pos.is_manual or
            pos.type not in ("BUY", "SELL") or pos.monitoring_mode != "AUTO_PILOT"
            or not pos.comment.startswith("HMA2_") or "manualdesk" in pos.comment.lower()):
        return current_sl
    record = RELEASES.get((symbol, style, pos.comment, pos.type))
    if not record or record["mode"] not in FIXED or not eligible(
            record["train"], record["test"], record["forward"]):
        return current_sl
    side = 1 if pos.type == "BUY" else -1
    risk = side * (pos.open_price - initial)
    lock = floor(record["mode"], frame)
    proposed = pos.open_price + side * risk * lock
    if (risk > 0 and lock >= 0 and current_sl > 0 and pos.sl > 0 and proposed > 0
            and side * (pos.current_price - proposed) > 0
            and side * (proposed - current_sl) > 0 and side * (proposed - pos.sl) > 0):
        return proposed
    return current_sl
