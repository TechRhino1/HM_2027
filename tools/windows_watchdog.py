"""One independent Task Scheduler probe. No order or terminal API calls."""
import logging
import os
from pathlib import Path
import subprocess
import sys
import time
import psutil

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from tools.hm_supervisor import demo_identity, fetch_health
from jarvis.common.single_instance import AlreadyRunningError, acquire_engine_lock

DATA = ROOT / "data"
LOG = DATA / "logs"
OFF = DATA / "engine_keepalive.off"
_CONSOLE_PY = Path(sys.executable).with_name("python.exe")
PYTHON_EXE = _CONSOLE_PY if _CONSOLE_PY.exists() else Path(sys.executable)


def monitor_orphan(p):
    # Only manage our own demo child. Never replace a responsive engine.
    if p.parent() or Path(p.cwd()) != ROOT or Path(p.exe()) != PYTHON_EXE:
        return
    if not (LOG / f"supervisor-{p.ppid()}.beat").exists():
        return
    marker = DATA / f".watch-orphan-{p.pid}-{int(p.create_time())}"
    health = fetch_health("http://127.0.0.1:8501/health")
    if health and health.get("engine_pid") != p.pid:
        return
    if health and not health.get("monitor_stale") and (health.get("loop") or {}).get("status") != "CRITICAL":
        marker.unlink(missing_ok=True)
        return
    if not marker.exists():
        marker.touch()
    elif time.time() - marker.stat().st_mtime >= 600 and not OFF.exists():
        if demo_identity() == (DATA / ".watch-demo").read_text().strip() and not p.parent():
            logging.error("Orphan demo engine %s unhealthy for ten minutes", p.pid)
            p.terminate()


def check():
    if OFF.exists():
        return
    try:
        acquire_engine_lock("windows_watchdog", str(DATA))
    except AlreadyRunningError:
        logging.info("Another watchdog probe is active; skipping duplicate check")
        return
    engines = []
    for p in psutil.process_iter(["name"]):
        if not (p.info["name"] or "").lower().startswith("python"):
            continue
        try:
            args = p.cmdline()
            if not any(Path(a).name.lower() in ("hm_supervisor.py", "hm_start.py") for a in args):
                continue
            beat = LOG / f"supervisor-{p.pid}.beat"
            if args[1:] == ["HM_start.py", "demo"]:
                engines.append(p)
                continue
            if (args[1:] == ["-B", str(ROOT / "tools" / "hm_supervisor.py"), "demo"]
                    and Path(p.exe()) == PYTHON_EXE and beat.exists()
                    and p.create_time() <= beat.stat().st_mtime < time.time()-240):
                logging.error("Stale managed supervisor %s; stopping parent only", p.pid)
                p.terminate()
                p.wait(10)
                return
            logging.info("Existing HM process %s; no duplicate launch", p.pid)
            return
        except psutil.NoSuchProcess:
            continue
    if engines:
        if len(engines) == 1:
            monitor_orphan(engines[0])
        return
    if fetch_health("http://127.0.0.1:8501/health"):
        return
    pin = DATA / ".watch-demo"
    identity = demo_identity()
    if not identity or not pin.exists() or pin.read_text().strip() != identity:
        logging.error("Demo identity unavailable or changed")
        return
    if OFF.exists():
        return
    with (LOG / "supervised-demo.log").open("ab") as output:
        child = subprocess.Popen([str(PYTHON_EXE), "-B", str(ROOT / "tools" / "hm_supervisor.py"), "demo"],
            cwd=ROOT, stdin=subprocess.DEVNULL, stdout=output, stderr=subprocess.STDOUT,
            creationflags=subprocess.CREATE_NO_WINDOW, env=dict(os.environ, HM_WINDOWS_WATCH="1",
            HM_WATCH_PIN=identity, PYTHONIOENCODING="utf-8"))
        logging.info("Launched demo supervisor %s", child.pid)


if __name__ == "__main__":
    logging.basicConfig(filename=LOG / "windows-watchdog.log", level=logging.INFO,
                        format="%(asctime)s %(message)s")
    try:
        check()
    except Exception:
        logging.exception("Probe failed")
        raise
