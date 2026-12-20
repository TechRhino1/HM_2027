"""Local read-only dashboard summary. Never expose logs or account details."""
import json
import re
from pathlib import Path


def snapshot(root=Path(".")):
    staging = root / "reports/staging"
    result = {}
    try:
        paper = json.loads((root / "data/forward_tests/lab_btc_failed_break_12h_shadow.state.json").read_text())
        result["btc"] = {"last": paper.get("last"), "status": "pending" if paper.get("pending") else paper.get("status")}
    except (OSError, ValueError, AttributeError):
        pass
    try:
        log = max(staging.glob("revalidate_????????_??????.log"))
        stamp = log.stem.split("_", 1)[1]
        summary = staging / f"revalidation_{stamp}.json"
        phase = "initializing"
        done = total = failures = 0
        for line in log.read_text(encoding="utf-8", errors="replace").splitlines():
            if line.startswith("$ ") and "run_mode_backtest.py" in line:
                phase = "training" if "/train " in line.replace(chr(92), "/") else "holdout"
                done = total = 0
            if match := re.match(r"(\d+) jobs ", line):
                total = int(match[1])
            if match := re.match(r"\[(\d+)/(\d+)\] (.*)", line):
                done, total = int(match[1]), int(match[2])
                failures += int(match[3].startswith("FAIL"))
        if summary.exists():
            phase = str(json.loads(summary.read_text()).get("outcome", "unknown")).split(":")[0][:40]
        elif not (staging / "revalidate.lock").exists():
            phase = "incomplete"
        result.update(run=stamp, phase=phase, done=done, total=total, failures=failures)
    except (OSError, ValueError, AttributeError):
        pass
    return result
