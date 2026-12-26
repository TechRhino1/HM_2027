"""Keep HM_start.py running: restart it with backoff whenever it exits non-zero, or hangs.

Usage: python tools/hm_supervisor.py [HM_start args...]   e.g.  python tools/hm_supervisor.py demo
Exit code 0 from the engine (clean Ctrl-C / SIGTERM shutdown) stops the supervisor.
During a restart backoff, close the window (or end the scheduled task) to stop it.

Hang probe (2026-11-27): a crash was the only thing restarted before; a hung engine (dead
orchestration loop, stopped monitor, no HTTP answer) sat there trading nothing. After a 5 min
start-up grace the supervisor polls /health every 30 s and restarts the engine only when the
endpoint is unreachable for 5 min, or the loop heartbeat is CRITICAL / the monitor stale for
10 min. Lesser warnings never restart it. A restart is safe for risk state: the daily-loss
lockout is rebuilt from the trade history and open positions keep their broker stops.
"""
import json
import logging
import os
import subprocess
import sys
import time
from types import SimpleNamespace
from urllib import error as urllib_error
from urllib import request as urllib_request

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if REPO_ROOT not in sys.path:
    sys.path.insert(0, REPO_ROOT)
from jarvis.common.envfile import load_env
LONG_RUN_S = 600  # a run this long counts as healthy and resets the backoff
STARTUP_GRACE_S = 300.0
PROBE_EVERY_S = 30.0
UNREACHABLE_S = 300.0
STALLED_S = 600.0
HUNG_EXIT = 75  # non-zero: the supervisor restarts with backoff
logger = logging.getLogger("HM_SUPERVISOR")


def heartbeat():
    if os.getenv("HM_WINDOWS_WATCH") == "1":
        from pathlib import Path
        import faulthandler
        path = Path(REPO_ROOT) / "data" / "logs"
        (path / f"supervisor-{os.getpid()}.beat").touch()
        faulthandler.dump_traceback_later(150, file=sys.stderr)


def explicit_demo(argv):
    modes = [str(arg).lower() for arg in argv if str(arg).lower() in
             {"live", "real", "paper", "sim", "test", "backtest", "demo", "broker_demo"}]
    return bool(modes and modes[-1] in ("demo", "broker_demo"))


def demo_identity():
    # Never import MT5 in the supervisor. Native initialization can block the GIL.
    try:
        py = os.path.join(os.path.dirname(sys.executable), "python.exe")
        if not os.path.exists(py):
            py = sys.executable
        result = subprocess.run(
            [py, "-B", "-m", "jarvis.common.demo_recovery"],
            cwd=REPO_ROOT, capture_output=True, timeout=35, check=True, text=True,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        ident = result.stdout.strip()
        if len(ident) == 64 and all(c in "0123456789abcdef" for c in ident):
            return ident
    except (OSError, subprocess.SubprocessError):
        pass
    return None


def health_url(argv) -> str:
    port = os.environ.get("JARVIS_PORT", os.environ.get("PORT", "8501"))
    for arg in argv:
        if str(arg).isdigit():
            port = arg
        elif str(arg).startswith("--port="):
            port = arg.split("=", 1)[1]
    return f"http://127.0.0.1:{port}/health"


def fetch_health(url: str):
    """The /health JSON (a 503 still carries one), or None when the engine does not answer."""
    try:
        with urllib_request.urlopen(url, timeout=10) as resp:
            body = json.loads(resp.read().decode("utf-8"))
            return body if isinstance(body, dict) and body else None
    except urllib_error.HTTPError as exc:
        try:
            body = json.loads(exc.read().decode("utf-8"))
            return body if isinstance(body, dict) and body else None
        except Exception:
            return None
    except Exception:
        return None


def hang_verdict(body, state: dict, now: float):
    """Why the engine counts as hung, or None. `state` carries first-seen times between probes."""
    if body is None:
        state.setdefault("unreachable", now)
        return (f"health endpoint unreachable for {now - state['unreachable']:.0f}s"
                if now - state["unreachable"] >= UNREACHABLE_S else None)
    state.pop("unreachable", None)
    loop = body.get("loop")
    stalled = (isinstance(loop, dict) and loop.get("status") == "CRITICAL") or bool(body.get("monitor_stale"))
    if not stalled:
        state.pop("stalled", None)
        return None
    state.setdefault("stalled", now)
    return (f"orchestration loop stalled or monitor stale for {now - state['stalled']:.0f}s"
            if now - state["stalled"] >= STALLED_S else None)


def run_with_probe(cmd, cwd, url, fetch=fetch_health, sleep=time.sleep, clock=time.monotonic, popen=subprocess.Popen):
    proc = popen(cmd, cwd=cwd)
    started, state = clock(), {}
    while proc.poll() is None:
        heartbeat()
        sleep(PROBE_EVERY_S)
        if proc.poll() is not None:
            break
        try:
            body = fetch(url)
        except Exception:
            logger.exception("Health probe failed")
            body = None
        if clock() - started < STARTUP_GRACE_S:
            continue
        if explicit_demo(cmd) and (not isinstance(body, dict) or body.get("engine_pid") != proc.pid):
            body = None
        why = hang_verdict(body, state, clock())
        if why:
            if proc.poll() is not None:
                break
            logger.error("HM engine hung (%s); terminating it for a restart", why)
            proc.terminate()
            try:
                proc.wait(timeout=30)
            except subprocess.TimeoutExpired:
                proc.kill()
                proc.wait()
            return SimpleNamespace(returncode=HUNG_EXIT)
    return SimpleNamespace(returncode=proc.returncode)


def supervise(argv, run=None, sleep=time.sleep, clock=time.monotonic) -> int:
    load_env()
    url = health_url(argv)
    if run is None:
        demo = explicit_demo(argv)
        if demo:
            from jarvis.common.single_instance import acquire_engine_lock
            acquire_engine_lock("demo_supervisor")
        pinned = os.getenv("HM_WATCH_PIN") if demo else None
        def run(cmd, cwd):
            nonlocal pinned
            env = dict(os.environ, HM_SUPERVISOR_PID=str(os.getpid()))
            if demo:
                current = demo_identity()
                if not current or (pinned and current != pinned):
                    logger.error("Verified demo account unavailable or changed. No engine started.")
                    return SimpleNamespace(returncode=76)
                pinned = current
                env.update(HM_SUPERVISED_DEMO="1", HM_DEMO_IDENTITY=pinned,
                           JARVIS_CONFIRM_LIVE="0", JARVIS_ENABLE_TUNNEL="0", PYTHONUNBUFFERED="1")
            def launch(args, cwd):
                child = subprocess.Popen(args, cwd=cwd, env=env)
                logger.info("Supervising engine PID %s at %s", child.pid, url)
                return child
            return run_with_probe(cmd, cwd, url, popen=launch)
    n = 0
    while True:
        heartbeat()
        started = clock()
        code = run([sys.executable, "HM_start.py", *argv], cwd=REPO_ROOT).returncode
        if code == 0:
            logger.info("HM engine exited cleanly; supervisor stopping")
            return 0
        if clock() - started > LONG_RUN_S:
            n = 0
        delay = min(300, 5 * 2 ** n)
        n = min(n + 1, 6)
        logger.warning("HM engine exited with code %s; restarting in %ss", code, delay)
        if os.getenv("HM_WINDOWS_WATCH") != "1":
            sleep(delay)
            continue
        while delay > 0:
            heartbeat()
            sleep(min(delay, 30))
            delay -= 30


def main(argv):
    logging.basicConfig(level=logging.INFO, format="[%(asctime)s] [%(levelname)s] [%(name)s] %(message)s")
    # Ctrl-C reaches both processes on a shared console; without this, subprocess.run
    # kills the engine 0.25s later, mid-shutdown. The engine exits 0, which stops us.
    import signal
    signal.signal(signal.SIGINT, signal.SIG_IGN)
    return supervise(argv)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
