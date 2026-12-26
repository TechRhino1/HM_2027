"""Two isolated demo tick experiments. Never eligible for order placement."""
import json
import time

import numpy as np
from jarvis.data.broker_time import broker_utc_offset
from jarvis.forward_tests.momentum_trials import PATH, identity, summarize
from tools.research.adaptive_forward import atomic
from tools.research.momentum_forward import MARKETS, blank, observe

FILE = PATH.with_name("risk_shadow_v1.json")


def accepts(symbol, bars, risk):
    if symbol == "BTCUSD":
        v = bars.tick_volume.iloc[-21:]
        if len(v) != 21 or not (np.isfinite(v) & (v > 0)).all():
            raise ValueError("invalid volume")
        return bool(v.iloc[-1] >= v.iloc[:-1].median())
    if symbol != "XAUUSD":
        raise ValueError("unknown instrument")
    prev = bars.close.shift()
    tr = np.maximum(bars.high, prev) - np.minimum(bars.low, prev)
    prior = 1.5 * tr.rolling(20).mean().iloc[-121:-1]
    if len(prior) != 120 or not (np.isfinite(prior) & (prior > 0)).all():
        raise ValueError("invalid range")
    return bool(risk <= 1.5 * prior.median())


def status():
    if not FILE.exists():
        return
    try:
        data = json.loads(FILE.read_text())
        print("Research only, age seconds", round(time.time()-data["updated"]))
        for symbol, s in data["symbols"].items():
            scores = {}
            for name in ("reference", "filtered"):
                scores[name] = summarize([r for r in s["closed"] if r["variant"] == name
                                          and r["opened"] > s.get("reset", 0)])[0]
            print(symbol, s["status"], "open", list(s["open"]), "gaps", len(s["gaps"]), scores)
    except (OSError, ValueError, KeyError, TypeError):
        print("Research status unavailable")


def watch(mt, path, version, symbols, observe_tick):
    def account():
        a = mt.account_info()
        if not a or a.trade_mode != mt.ACCOUNT_TRADE_MODE_DEMO:
            raise RuntimeError("demo required")
        return identity(a)
    data = json.loads(path.read_text()) if path.exists() else dict(
        version=version, source="demo_ticks", account=account(), symbols={k: blank() for k in symbols})
    while True:
        if data["version"] != version or account() != data["account"]:
            raise RuntimeError("trial mismatch")
        t = mt.terminal_info()
        offset = broker_utc_offset(mt, symbols=["BTCUSD#"]) if t and t.connected else None
        for symbol, s in data["symbols"].items():
            if offset is None:
                s.update(healthy=False, status="offline")
                continue
            try:
                observe_tick(mt, s, symbol, time.time(), offset)
            except (ValueError, TypeError, RuntimeError, AttributeError, KeyError, IndexError) as exc:
                s.update(healthy=False, status="feed error " + type(exc).__name__)
        if account() != data["account"]:
            raise RuntimeError("demo changed")
        data["updated"] = time.time()
        try:
            atomic(path, data)
        except PermissionError:
            pass
        time.sleep(5)


def main(path, version, symbols, observe_tick):
    import msvcrt
    import MetaTrader5 as mt
    path.parent.mkdir(exist_ok=True, parents=True)
    with path.with_suffix(".lock").open("a+b") as lock:
        msvcrt.locking(lock.fileno(), msvcrt.LK_NBLCK, 1)
        if not mt.initialize(timeout=10000):
            raise RuntimeError("terminal unavailable")
        try:
            watch(mt, path, version, symbols, observe_tick)
        finally:
            mt.shutdown()


if __name__ == "__main__":
    from functools import partial
    main(FILE, "risk-shadow-1", MARKETS, partial(observe, research_filter=accepts))
