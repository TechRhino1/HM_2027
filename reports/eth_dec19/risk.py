"""ETHUSD conditional risk overlays on previously frozen signals. No new entries."""
from pathlib import Path
import pandas as pd
import numpy as np
from itertools import product
out=Path('reports/eth_dec19/adaptive')
a=pd.read_csv(out/'trades.csv',parse_dates=['entry','end'])
df=pd.read_parquet('data/market/real/ETHUSD/ETHUSD_H1_365d.parquet')
df.index=pd.to_datetime(df.time,utc=True)
c=df.close
vol=c.pct_change().rolling(24).std()
target=vol.rolling(24*30).median()
features=pd.DataFrame({'trend':c.diff(96),'scale':(target/vol).clip(.25,1.)}).shift()
rows=[]
for method in ('original','expd_14d_top1_rank','fixed'):
    x=a[a.method==method].sort_values('entry')
    assert (x.end.shift().dropna().values<=x.entry.iloc[1:].values).all()
    for trend,scale,loss in product([0,1],repeat=3):
        name='+'.join(k for k,v in zip(['trend','vol','guard'],[trend,scale,loss]) if v) or 'base'
        for scenario in ('net','stress'):
            history=[]
            for r in x.itertuples():
                f=features.loc[r.entry]
                assert np.isfinite(f).all()
                if trend and f.trend*r.side<=0: continue
                size=f.scale if scale else 1.
                # Half risk when the five most recent completed outcomes sum to -1R or worse.
                if loss and len(history)>=5 and sum(history[-5:])<=-1: size*=.5
                raw=getattr(r,scenario)
                history.append(raw)
                rows.append((method,name,scenario,r.fold,r.entry,r.end,size,raw*size))
b=pd.DataFrame(rows,columns='method overlay scenario fold entry end risk pnl'.split())
b.to_csv(out/'risk_trades.csv',index=False)
s=[]
for key,g in b.groupby(['method','overlay','scenario']):
    eq=np.r_[0,g.pnl.cumsum()]
    byweek=g.groupby((g.entry-pd.Timestamp('2026-06-17',tz='UTC')).dt.days//7).pnl.sum()
    s.append((*key,len(g),g.risk.sum(),g.pnl.sum(),(np.maximum.accumulate(eq)-eq).max(),g.pnl.sum()-byweek.max(),*[g[g.fold==i].pnl.sum() for i in (1,2,3)]))
z=pd.DataFrame(s,columns='method overlay scenario n exposure total dd ex_week first second third'.split())
z.to_csv(out/'risk.csv',index=False)
print(z.query("method=='original'").round(2).to_string(index=False))
print(z.query("method!='original' and overlay in ['base','trend+vol+guard','guard']").round(2).to_string(index=False))

