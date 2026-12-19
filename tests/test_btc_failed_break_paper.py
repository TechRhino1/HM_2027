import json
from types import SimpleNamespace
import pandas as pd
from jarvis.forward_tests.btc_failed_break_paper import BitcoinFailedBreakPaper, signal


def bars():
    t=pd.date_range(end='2026-12-20 02:00',periods=50,freq='h',tz='UTC')
    df=pd.DataFrame(dict(time=t,open=100.,high=101.,low=99.,close=100.,spread=10,volume=30))
    df.loc[48,['low','close','volume']]=[98.,100.5,40]
    return df


def test_direction_cost_volume():
    x=bars().iloc[:-1].copy()
    assert signal(x)[0]==1
    x.loc[48,['high','close']]=[102.,99.5]
    assert signal(x)[0]==-1
    x.loc[48,'spread']=1000
    assert signal(x) is None
    x.loc[48,['spread','volume']]=[10,30]
    assert signal(x) is None


def test_paper_restart_and_stop_first(tmp_path):
    df=bars()
    t=df.time.iloc[-1]
    paper=BitcoinFailedBreakPaper(SimpleNamespace(),tmp_path)
    paper.record(df,t,7200)
    assert json.loads(paper.state.read_text())['pending']['side']==1
    df.loc[49,['high','low']]=[130,80]
    more=df.tail(1).loc[df.tail(1).index.repeat(12)].copy()
    more.time=pd.date_range(start=t+pd.Timedelta(hours=1),periods=12,freq='h')
    full=pd.concat([df,more],ignore_index=True)
    for _ in range(2):
        BitcoinFailedBreakPaper(SimpleNamespace(),tmp_path).record(full,full.time.iloc[-1],7200)
    assert json.loads(paper.path.read_text())['net_r']==-1


def test_missed_bar_rollover_and_live_mode(tmp_path):
    x=bars()
    paper=BitcoinFailedBreakPaper(SimpleNamespace(mode='live'),tmp_path)
    paper.step()
    assert not paper.state.exists()
    paper.record(x,x.time.iloc[-1]+pd.Timedelta(minutes=4),7200)
    assert 'pending' not in json.loads(paper.state.read_text())
    x.time+=pd.Timedelta(hours=10)
    paper.record(x,x.time.iloc[-1],7200)
    assert 'pending' not in json.loads(paper.state.read_text())

