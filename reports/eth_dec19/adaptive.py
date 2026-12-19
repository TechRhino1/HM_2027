"""Run from repo root via python -m reports.eth_dec19.adaptive. Historical research only."""
from pathlib import Path
import json
import pandas as pd
import numpy as np
from tools.research.hourly_selection import root, periods, bracket
out=Path('reports/eth_dec19/adaptive')
out.mkdir(exist_ok=True)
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
                    rows.append((f'{name}-{length}-{width}-{h}',fold[i],t[i],t[j],d,t[j]-t[i]!=pd.Timedelta(hours=h),*returns))
                    free[name]=j
a=pd.DataFrame(rows,columns='rule fold time end side gap gross net stress'.split())
assert np.isfinite(a[['gross','net','stress']]).all().all()

a=a.sort_values(['time','rule']).reset_index(drop=True)
assert (a.end>a.time).all()
assert (a.groupby('rule').end.shift().fillna(t[0])<=a.time).all()
a.to_csv(out/'universe.csv.gz',index=False)
print('rules',a.rule.nunique(),'trades',len(a),flush=True)

