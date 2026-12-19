from pathlib import Path
import json
import pandas as pd
import numpy as np
from tools.research.hourly_selection import root, periods, bracket
out=Path('reports/eth_dec19')
out.mkdir(exist_ok=True)
old=pd.read_csv('reports/crypto_wide/trades.csv').query("symbol=='ETHUSD' and rule=='tight-24-12'").copy()
old.time=pd.to_datetime(old.time,utc=True)
old['month']=old.time.dt.strftime('%Y-%m')
old['exit']=np.select([old.net<=-1,old.net>=2],['stop','target'],'timed')
old['trend']=np.where(old.efficiency>=.25,'efficient','choppy')
for key in ['fold','side','exit','month','trend']:
    x=old if key=='fold' else old.query('fold==0')
    s=x.groupby(key).agg(n=('net','size'),wins=('net',lambda a:(a>0).sum()),gross=('gross','sum'),net=('net','sum'),stress=('stress','sum'))
    s.to_csv(out/f'original_{key}.csv')
    print(s.round(3))
path=root/'ETHUSD'/'ETHUSD_H1_365d.parquet'
meta=json.loads(path.with_suffix('.manifest.json').read_text())
assert meta['quality']['ok'] and not meta['synthetic']
cfg=meta['meta']
df=pd.read_parquet(path)
t=pd.DatetimeIndex(pd.to_datetime(df.time,utc=True))
assert t.is_unique and t.is_monotonic_increasing
ny=t.tz_convert('America/New_York')
c=df.close
atr=(np.maximum(df.high,c.shift())-np.minimum(df.low,c.shift())).rolling(20).mean().to_numpy()
sp=np.where(df.spread>0,df.spread*cfg['point'],cfg['typical_spread_pips']*cfg['pip_size'])
prices=[df[k].to_numpy() for k in ('open','high','low')]
fold=periods.searchsorted(t,side='right')-1
trend=c.diff(96).to_numpy()
eff=(c.diff(24).abs()/c.diff().abs().rolling(24).sum()).to_numpy()
vol=df.tick_volume if 'tick_volume' in df else df.volume
busy=(vol>vol.shift().rolling(48).median()).to_numpy()
rows=[]
for length in [12,24,48,72]:
    move=c.diff(length).to_numpy()
    for width in [2,3,4]:
        risk=width*atr
        for h in [6,12,16]:
            free={}
            for i in np.flatnonzero(abs(move)>risk)+1:
                j=i+h
                k=i-1
                if i<40 or j>=len(t) or not risk[k]>0 or (ny[i].hour-17)%24+h>=24 or t[i]-t[k]!=pd.Timedelta(hours=1):
                    continue
                if not 0<=fold[i]<4 or fold[j]!=fold[i]: continue
                d=int(np.sign(move[k]))
                cost=sp[k]/risk[k]
                if cost>.10: continue
                rules={'tight':True,'lowcost':cost<=.06,'confirm':d*trend[k]>0,'volume':busy[k],
                       'efficient':eff[k]>=.25,'moderate':eff[k]<.25,'liquid':12<=t[i].hour<18,
                       'weekday':t[i].weekday()<5,'volume_confirm':busy[k] and d*trend[k]>0}
                names=[n for n,ok in rules.items() if ok and i>=free.get(n,40)]
                if not names: continue
                returns=[bracket(d,risk[k],*[p[i:j+1] for p in prices],sp[i:j+1]*m) for m in (0,1,2)]
                for name in names:
                    rows.append((f'{name}-{length}-{width}-{h}',fold[i],t[i],d,t[j]-t[i]!=pd.Timedelta(hours=h),*returns))
                    free[name]=j
a=pd.DataFrame(rows,columns='rule fold time side gap gross net stress'.split())
assert np.isfinite(a[['gross','net','stress']]).all().all()
base='tight-24-3-12'
def stats(x):
    eq=np.r_[0,x.net.cumsum()]
    return dict(n=len(x),net=x.net.sum(),stress=x.stress.sum(),dd=(np.maximum.accumulate(eq)-eq).max(),
        score=x.stress.mean()-x.stress.std()/np.sqrt(len(x)),gaps=x.gap.sum(),without_best=x.net.sum()-x.net.max())
grid=pd.DataFrame([dict(rule=r,fold=f,**stats(x)) for (r,f),x in a.groupby(['rule','fold'])])
grid.to_csv(out/'grid.csv',index=False)
train=grid.query('fold==0 and n>=60 and stress>0 and net>0 and without_best>0').sort_values('score',ascending=False)
print('rules',a.rule.nunique(),'train candidates',len(train))
print(train.head(4).round(3).to_string(index=False))
chosen=[base]+train.rule.head(3).tolist()
print(grid[grid.rule.isin(chosen)].round(3).to_string(index=False))
a[a.rule.isin(chosen)].to_csv(out/'shortlist_trades.csv',index=False)
walk=[]
for f in [1,2,3]:
    tr=pd.DataFrame([dict(rule=r,**stats(x)) for r,x in a[a.fold<f].groupby('rule')])
    tr=tr.query('n>=60 and net>0 and stress>0 and without_best>0').sort_values('score',ascending=False)
    if len(tr):
        r=tr.iloc[0].rule
        walk.append(dict(rule=r,fold=f,training_score=tr.iloc[0].score,**stats(a[(a.rule==r)&(a.fold==f)])))
w=pd.DataFrame(walk)
print(w.round(3).to_string(index=False))
w.to_csv(out/'walk.csv',index=False)
print('stable',grid.groupby('rule').filter(lambda x:len(x)==4 and x.iloc[0].n>=60 and min(x.n)>=15 and min(x.net)>0 and min(x.stress)>0).rule.unique())

