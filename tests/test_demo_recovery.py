from types import SimpleNamespace
from unittest.mock import Mock
import subprocess
import sys
import pytest

from tools import hm_supervisor as sup
from jarvis.common import demo_recovery as rec


def test_explicit_demo_only():
    assert sup.explicit_demo(["8501", "demo"])
    assert not sup.explicit_demo(["demo", "live"])
    assert not sup.explicit_demo([])


def test_hung_process_is_reaped_and_clean_stop_is_respected(monkeypatch, tmp_path):
    # An actual isolated sleeping Python process. No engine or MT5 calls.
    monkeypatch.setattr(sup, "STARTUP_GRACE_S", 0)
    monkeypatch.setattr(sup, "PROBE_EVERY_S", .05)
    monkeypatch.setattr(sup, "UNREACHABLE_S", .1)
    children = []
    def launch(*args, **kw):
        children.append(subprocess.Popen(*args, **kw))
        return children[-1]
    def run(cmd, cwd):
        if children:
            assert children[0].poll() is not None
        script = 'import time; time.sleep(10)' if not children else 'pass'
        return sup.run_with_probe([sys.executable, '-c', script, 'demo'], tmp_path, '',
                                  fetch=lambda url: {'engine_pid': -1 if len(children) == 1
                                                     else children[-1].pid}, popen=launch)
    assert sup.supervise(['demo'], run=run, sleep=lambda delay: None) == 0
    assert len(children) == 2 and children[0].returncode != 0


def test_retry_does_not_change_accounts(monkeypatch):
    from jarvis.common import single_instance
    monkeypatch.setattr(single_instance, "acquire_engine_lock", Mock())
    identity = Mock(side_effect=['a'*64, None, 'b'*64, 'a'*64])
    run = Mock(side_effect=[SimpleNamespace(returncode=1), SimpleNamespace(returncode=0)])
    monkeypatch.setattr(sup, 'demo_identity', identity)
    monkeypatch.setattr(sup, 'run_with_probe', run)
    assert sup.supervise(['demo'], sleep=lambda delay: None) == 0
    assert identity.call_count == 4 and run.call_count == 2


def test_unverified_order_and_restart_replay_blocked(monkeypatch, tmp_path):
    from jarvis.execution import mt5_client as mod
    account = SimpleNamespace(trade_mode=0, login=123, server='demo')
    api = SimpleNamespace(account_info=lambda: account, ACCOUNT_TRADE_MODE_DEMO=0, order_send=Mock())
    monkeypatch.setattr(mod, 'mt5', api)
    monkeypatch.setenv('HM_SUPERVISED_DEMO', '1')
    monkeypatch.setenv('HM_DEMO_IDENTITY', rec.identity(api))
    req = {'symbol':'BTCUSD'}
    assert rec.reserve_entry(api, req, 600, tmp_path)
    monkeypatch.setattr(rec,'RUN','new-process')
    assert not rec.reserve_entry(api, req, 600, tmp_path)
    assert rec.reserve_entry(api, req, 0, tmp_path)
    for mode in [2,1,None]:
        account.trade_mode=mode
        assert not rec.matches(api)
        with pytest.raises(RuntimeError):
            mod.MT5Client._broker_send(SimpleNamespace(mode='demo'), req)
    api.account_info=lambda: None
    assert not rec.matches(api)
    api.order_send.assert_not_called()


def test_presend_never_waits_for_calendar_and_rejects_cold_cache(monkeypatch):
    from jarvis.market import news
    from datetime import datetime, timezone
    now=datetime.now(timezone.utc)
    getter=Mock(return_value=[])
    monkeypatch.setattr(news.GLOBAL_NEWS_ENGINE, 'get_news_calendar', getter)
    assert news.is_entry_blackout('BTCUSD', now, pre_send=True)
    getter.assert_called_once_with(max_wait=0.)
    getter.return_value=[dict(source='live_feed',time_quality='exact',timestamp_iso=now.isoformat(),
                              impact='HIGH',affected_pairs=['BTCUSD'])]
    assert news.is_entry_blackout('BTCUSD', now, pre_send=True)
    getter.return_value[0]['affected_pairs']=['USDCHF']
    assert not news.is_entry_blackout('BTCUSD', now, pre_send=True)

