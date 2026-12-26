"""Lightweight demo supervisor for the independent paper readers."""
import logging
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
READERS = {
    "exit_trials_dec27": "data/forward_tests/exit_study_v1.json",
    "risk_shadow": "data/forward_tests/risk_shadow_v1.json",
    "session_forward": "data/forward_tests/session_trials_v1.json",
    "sol_spread_forward": "data/forward_tests/sol_spread_pair_v1.json",
    "adaptive_forward": "reports/adaptive/forward.json",
    "momentum_forward": "data/forward_tests/momentum_trials_v1.json",
}


def ensure():
    for module, filename in READERS.items():
        try:
            path = ROOT / filename
            if path.exists():
                # A reader can replace the file between clock and stat calls.
                # Read mtime first and tolerate subsecond filesystem skew.
                modified = path.stat().st_mtime
                if -1 <= time.time()-modified <= 30:
                    continue
            args = [sys.executable, "-B", "-m", "tools.research."+module]
            if module in ("adaptive_forward", "momentum_forward"):
                args.append("--watch")
            subprocess.Popen(args,
                             cwd=ROOT, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
                             stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        except OSError:
            logging.exception("Paper observer unavailable %s", module)


def supervise():
    while True:
        ensure()
        time.sleep(60)
