"""SOLUSD H4 replay on completed broker time bars. Run with python -m tools.research.sol_h4_replay."""
import sys
from itertools import product
from pathlib import Path
import numpy as np
import pandas as pd
from jarvis.forward_tests.solusd_h4_trend import evaluate

if '--refresh' in sys.argv:
    import MetaTrader5 as mt5
    if not mt5.initialize(): raise RuntimeError('terminal unavailable')
    try:
        if mt5.account_info().trade_mode!=mt5.ACCOUNT_TRADE_MODE_DEMO: raise RuntimeError('demo required')
        for tf in ('H1','H4'):
            x=pd.DataFrame(mt5.copy_rates_from_pos('SOLUSD#',getattr(mt5,'TIMEFRAME_'+tf),1,50000))
            x.time=pd.to_datetime(x.time,unit='s')
            x.to_parquet('reports/staging/sol_research_'+tf+'.parquet')
    finally: mt5.shutdown()
out=Path('reports/sol_h4_dec20')
out.mkdir(exist_ok=True)
def bars(tf):
    x=pd.read_parquet('reports/staging/sol_research_'+tf+'.parquet').set_index('time')
    assert x.index.is_unique and x.index.is_monotonic_increasing
    return x
h=bars('H1')
a=bars('H4')
c=a.close
fast=c.ewm(span=20,adjust=False).mean()
slow=c.ewm(span=50,adjust=False).mean()
long=c.ewm(span=200,adjust=False).mean()
cross=(fast>slow)!=(fast.shift()>slow.shift())
sig=[]
for i in np.flatnonzero(cross):
    if i<249: continue
    v=evaluate(a.iloc[i-249:i+1])
    if not v['entry']: continue
    when=a.index[i]+pd.Timedelta(hours=4)
    sig.append((when,v['entry'],v['atr'],v['entry']*(c.iloc[i]-long.iloc[i])>0))
print('latest',sig[-1])
o,hi,lo=h.open.to_numpy(),h.high.to_numpy(),h.low.to_numpy()
sp=h.spread.to_numpy()*.01
dates=h.index.normalize().values.astype('datetime64[D]').astype(int)
def replay(trend,cap,atr_mult,target,hold,delay,stress):
    free=0
    for when,d,atr,aligned in sig:
        if when>=pd.Timestamp('2026-12-19') or (trend and not aligned): continue
        i=h.index.get_indexer([when+pd.Timedelta(hours=delay)])[0]
        if i<free or i<0 or sp[i]<=0 or sp[i]>1.05: continue
        price=o[i]+(sp[i] if d>0 else 0)
        r=min(atr_mult*atr,price*.06)+sp[i]
        if sp[i]>cap*r: continue
        end=min(len(h)-1,h.index.searchsorted(when+pd.Timedelta(hours=delay+hold)),
                h.index.searchsorted(pd.Timestamp('2025-01-01' if when.year<2025 else '2026-01-01' if when.year==2025 else '2026-12-19'))-1)
        if end<=i: continue
        idx=slice(i,end+1)
        adj=sp[idx]*stress if d<0 else 0
        entry=price+(stress-1)*sp[i]*(d>0)
        adverse=(lo[idx] if d>0 else hi[idx])+adj
        favorable=(hi[idx] if d>0 else lo[idx])+adj
        hits=np.flatnonzero(((adverse-entry)*d<=-r)|((favorable-entry)*d>=target*r))
        k=int(hits[0]) if len(hits) else end-i
        j=i+k
        start=(o[j]+(stress*sp[j] if d<0 else 0)-entry)*d/r
        if start<=-1: gross=start
        elif not len(hits) or j==end:
            gross=min(target,start)
        elif start>=target: gross=target
        elif (adverse[k]-entry)*d<=-r: gross=min(-1,start)
        else: gross=target
        carry=.0503*(dates[j]-dates[i])/r
        yield when,d,j-i,gross,carry,gross-carry
        free=j+1
rows=[]
for rule in list(product([False,True],[1,.10,.06],[1.5,2],[2,3,4.5],[48,120,9999],[0,2])):
    for stress in [1,2]:
        for t,d,hours,gross,carry,net in replay(*rule,stress):
            rows.append((*rule,stress,t,d,hours,gross,carry,net))
keys='trend cap atr target hold delay'.split()
x=pd.DataFrame(rows,columns=keys+'spread time side hours gross carry net'.split())
x['year']=x.time.dt.year
x['period']=np.select([x.year<=2024,x.year==2025],['train','check'],default='late')
x['rule']=x[keys].astype(str).agg('_'.join,axis=1)
def summary(x):
    eq=np.r_[0,x.net.cumsum()]
    return dict(n=len(x),net=x.net.sum(),dd=(np.maximum.accumulate(eq)-eq).max(),carry=x.carry.sum(),
                hours=x.hours.sum(),ex_best=x.net.sum()-x.net.max(),score=x.net.mean()-x.net.std()/np.sqrt(len(x)))
z=pd.DataFrame([dict(rule=k,spread=s,period=p,**summary(q)) for (k,s,p),q in x.groupby(['rule','spread','period'])])
z.to_csv(out/'grid.csv',index=False)
baseline='False_1.0_2.0_4.5_9999_0'
train=z.query("period=='train' and spread==2 and n>=35 and ex_best>0 and net>0").sort_values('score',ascending=False)
print('eligible',len(train))
best=train.rule.head(1).tolist()
print('top',best)
short=[baseline,baseline[:-1]+'2','False_0.1_2.0_4.5_9999_0','True_1.0_2.0_4.5_9999_0']+best
print(z[z.rule.isin(short)].round(3).to_string(index=False))
x[x.rule.isin(short)].to_csv(out/'trades.csv',index=False)
print('positive all',z.groupby('rule').filter(lambda g:len(g)==6 and g.net.min()>0 and g.n.min()>=10).rule.nunique())

