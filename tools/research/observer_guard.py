"""Lightweight demo supervisor for the independent paper readers."""
import logging
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
READERS = {"risk_shadow": "risk_shadow_v1.json", "session_forward": "session_trials_v1.json"}


def ensure():
    for module, filename in READERS.items():
        try:
            path = ROOT / "data/forward_tests" / filename
            if path.exists():
                # A reader can replace the file between clock and stat calls.
                # Read mtime first and tolerate subsecond filesystem skew.
                modified = path.stat().st_mtime
                if -1 <= time.time()-modified <= 30:
                    continue
            subprocess.Popen([sys.executable, "-B", "-m", "tools.research."+module],
                             cwd=ROOT, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
                             stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        except OSError:
            logging.exception("Paper observer unavailable %s", module)


def supervise():
    while True:
        ensure()
        time.sleep(60)
