"""Demo-only supervision primitives. Diagnostic stacks contain no locals."""
import faulthandler
import hashlib
import os
from pathlib import Path
import threading
import time
import uuid

ROOT = Path(__file__).resolve().parents[2]
RUN = uuid.uuid4().hex
_lock = threading.Lock()
_trace = None


def arm_diagnostics():
    """Native timer still runs if a Python thread cannot acquire the GIL."""
    global _trace
    with _lock:
        if _trace is None:
            logs = ROOT / "data" / "logs"
            logs.mkdir(parents=True, exist_ok=True)
            _trace = (logs / f"demo_hang_{os.getpid()}.stackdump").open("ab")
            faulthandler.enable(file=_trace, all_threads=True)
        faulthandler.dump_traceback_later(150, file=_trace, repeat=True)


def identity(api):
    account = api.account_info()
    if not account or getattr(account, "trade_mode", None) != api.ACCOUNT_TRADE_MODE_DEMO:
        return None
    if not getattr(account, "login", None) or not getattr(account, "server", None):
        return None
    return hashlib.sha256(f"{account.server}:{account.login}".encode()).hexdigest()


def matches(api):
    fingerprint = identity(api)
    return bool(fingerprint and fingerprint == os.environ.get("HM_DEMO_IDENTITY"))


def verify_terminal():
    import MetaTrader5 as api
    return bool(api.initialize(timeout=15000) and matches(api))


def reserve_entry(api, request, window, directory=None):
    """Called under the broker lock before the first send. A lost response may be a fill."""
    if not matches(api):
        return False
    directory = Path(directory) if directory else ROOT / "data" / "logs" / "demo_entries"
    directory.mkdir(parents=True, exist_ok=True)
    key = hashlib.sha256((os.environ["HM_DEMO_IDENTITY"] + ":" + request["symbol"]).encode()).hexdigest()
    marker = directory / key
    now = time.time()
    if marker.exists():
        run, timestamp = marker.read_text().split()
        if run != RUN and now - float(timestamp) < window:
            return False
    # Persist before submitting, including before a timeout or process loss.
    temp = marker.with_suffix(".tmp")
    with temp.open("w") as stream:
        stream.write(f"{RUN} {now}")
        stream.flush()
        os.fsync(stream.fileno())
    os.replace(temp, marker)
    return True


if __name__ == "__main__":
    import MetaTrader5 as api
    if not api.initialize(timeout=15000):
        raise SystemExit(1)
    try:
        value = identity(api)
        if not value:
            raise SystemExit(1)
        print(value)
    finally:
        api.shutdown()

