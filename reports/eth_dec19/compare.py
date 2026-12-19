"""Run python -m reports.eth_dec19.adaptive first, then python -m reports.eth_dec19.compare."""
from pathlib import Path
import numpy as np
import pandas as pd
from tools.research.hourly_selection import periods
out=Path("reports/eth_dec19/adaptive")
a=pd.read_csv(out/"universe.csv.gz",parse_dates=["time","end"])
# Freeze a rule set at each decision time. Use only trades whose full holding
# horizon expired before that time. Keep the historical three evaluation blocks.
base='tight-24-3-12'
audit=[]
ledger=[]
names=set()
def simulate(label, window, step, count, strict, purge, fixed=False):
    names.add(label)
    # Each sleeve has its own holding period. Allow reductions in total risk
    # when fewer than count rules qualify. Never reallocate a busy sleeve.
    free=[periods[0]]*count
    for f in (1,2,3):
        start,stop=periods[f:f+2]
        while start<stop:
            until=min(start+pd.Timedelta(days=step),stop)
            cutoff=start-pd.Timedelta(hours=purge)
            lo=max(periods[0],start-pd.Timedelta(days=window))
            key=(lo,cutoff)
            if key not in cache:
                train=a[(a.time>=lo)&(a.end<cutoff)]
                assert train.end.max()<start
                s=train.groupby('rule').agg(n=('net','size'),net=('net','sum'),best=('net','max'),
                                             mean=('stress','mean'),sd=('stress','std'))
                s['score']=s['mean']-s.sd/np.sqrt(s.n)
                cache[key]=s.sort_values('score',ascending=False,kind='stable')
            s=cache[key]
            ok=s[(s.n>=(30 if window==90 else 60))&(s.net>s.best)&(s['mean']>0)&(s.net>0)]
            if strict: ok=ok[ok.score>0]
            picks=[base] if fixed else list(ok.head(count).index)
            audit.append((label,f,start,until,lo,cutoff,len(ok),'|'.join(picks)))
            for slot,rule in enumerate(picks):
                trades=byrule[rule]
                block=trades[(trades.time>=max(start,free[slot]))&(trades.time<until)]
                if len(block):
                    free[slot]=block.end.iloc[-1]
                    ledger.extend((label,slot,f,r.time,r.end,rule,r.side,r.gap,1/count,r.net/count,r.stress/count)
                                  for r in block.itertuples())
            start=until
cache={}
byrule=dict(tuple(a.groupby('rule')))
simulate('fixed',999,62,1,False,0,True)
simulate('original',999,62,1,False,0)
for w in (90,180,999):
    for step in (14,28,62):
        for n in (1,3):
            for strict in (False,True):
                label=f"{w if w!=999 else 'exp'}d_{step}d_top{n}_{'strict' if strict else 'rank'}"
                simulate(label,w,step,n,strict,24)
pd.DataFrame(audit,columns='method fold start stop history_start cutoff eligible picks'.split()).to_csv(out/'choices.csv',index=False)
b=pd.DataFrame(ledger,columns='method slot fold entry end rule side gap weight net stress'.split())
b=b.sort_values(['method','entry','slot'])
assert (b.groupby(['method','slot']).end.shift().fillna(periods[0])<=b.entry).all()
b.to_csv(out/'trades.csv',index=False)
assert abs(b[b.method=='fixed'].net.sum()-8.202211)<.001
assert abs(b[b.method=='original'].net.sum()-4.985)<.005
def measure(x):
    # Drawdown based on realized returns at scheduled horizons, simultaneous
    # exits combined. Identical entry times count once for sample checks.
    pnl=x.groupby('end').net.sum()
    eq=np.r_[0,pnl.cumsum()]
    return dict(entries=x.entry.nunique(),legs=len(x),exposure=x.weight.sum(),net=x.net.sum(),
                stress=x.stress.sum(),extra_cost=x.stress.sum()-.02*x.weight.sum(),
                no_gap=x[~x.gap].net.sum(),dd=(np.maximum.accumulate(eq)-eq).max(),
                ex_best=x.net.sum()-max(0.,x.groupby('entry').net.sum().max() if len(x) else 0.))
data=[]
for method in sorted(names):
    x=b[b.method==method]
    for part,xx in [('all',x),('early',x[x.fold<3])]+[(str(f),x[x.fold==f]) for f in (1,2,3)]:
        data.append(dict(method=method,period=part,**measure(xx)))
z=pd.DataFrame(data)
z.to_csv(out/'results.csv',index=False)
# Candidate selection uses only first two evaluation blocks, positive stressed P&L
# in both and at least 15 distinct entry times in each.
m=z[~z.method.isin(['original','fixed'])]
early=m[m.period.isin(['1','2'])].groupby('method').agg(worst=('stress','min'),n=('entries','min'),total=('stress','sum'))
short=early[(early.n>=15)&(early.worst>0)].sort_values('total',ascending=False)
short.to_csv(out/'candidates.csv')
print('early qualifiers',len(short))
print('best diagnostic by early stress with n>=15',early[early.n>=15].nlargest(3,'total'))
show=['original','fixed']+list(short.head(1).index)+list(early[early.n>=15].nlargest(1,'total').index)
print(z[z.method.isin(show)&(z.period!='early')].round(3).to_string(index=False))
print('all-period diagnostics')
print(m[m.period=='all'].nlargest(4,'stress').round(3).to_string(index=False))
print('profitable at normal and stressed spreads',len(m[(m.period=='all')&(m.net>0)&(m.stress>0)]))

