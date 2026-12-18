"""Exploratory crypto retest. Run with python -m tools.research.crypto_regimes."""
import json, sys
wide = "--wide" in sys.argv
from pathlib import Path
import numpy as np
import pandas as pd
from .hourly_selection import root, periods, bracket

out = Path('reports/crypto_wide' if wide else 'reports/crypto_regimes')
out.mkdir(exist_ok=True)
rows = []
for sym in ('BTCUSD','ETHUSD','SOLUSD','ETHBTC'):
    if wide and sym == 'BTCUSD':
        continue
    path = root/sym/f'{sym}_H1_365d.parquet'
    meta = json.loads(path.with_suffix('.manifest.json').read_text())
    assert meta['quality']['ok'] and not meta['synthetic']
    cfg = meta['meta']
    df = pd.read_parquet(path)
    t = pd.DatetimeIndex(pd.to_datetime(df.time,utc=True))
    assert t.is_unique and t.is_monotonic_increasing
    ny = t.tz_convert('America/New_York')
    c = df.close
    risk = ((3.0 if wide else 1.5)*(np.maximum(df.high,c.shift())-np.minimum(df.low,c.shift())).rolling(20).mean()).to_numpy()
    spread = np.where(df.spread>0,df.spread*cfg['point'],cfg['typical_spread_pips']*cfg['pip_size'])
    prices = [df[k].to_numpy() for k in ('open','high','low')]
    trend = c.diff(96).to_numpy()
    pathlen = c.diff().abs().rolling(24).sum().to_numpy()
    efficiency = (c.diff(24).abs()/pathlen).to_numpy()
    print(sym,'spread/risk percentiles',np.round(np.nanpercentile(spread/risk,[10,50,90]),3))
    for length in ((24,48,96) if wide else (12,24,48)):
        move = c.diff(length).to_numpy()
        for h in ((8,12,16) if wide else (4,8,12)):
            free = {}
            for i in np.flatnonzero(abs(move)>risk)+1:
                j = i+h
                if i<40 or j>=len(t) or not risk[i-1]>0 or (ny[i].hour-17)%24+h>=24 or t[i]-t[i-1]!=pd.Timedelta(hours=1):
                    continue
                fold = periods.searchsorted(t[i],side='right')-1
                if not 0<=fold<4 or t[j]>=periods[fold+1]:
                    continue
                side = int(np.sign(move[i-1]))
                cost = spread[i-1]/risk[i-1]
                if cost>.25:
                    continue
                rules = {'base':side,'tight':side if cost<=.10 else 0,
                         'aligned':side if side*trend[i-1]>0 else 0,
                         'efficient':side if efficiency[i-1]>=.25 else 0,
                         'fade':-side,'active':side if 12<=t[i].hour<18 else 0}
                cache = {}
                for name,d in rules.items():
                    if not d or i<free.get(name,40):
                        continue
                    if d not in cache:
                        cache[d] = [bracket(d,risk[i-1],*[p[i:j+1] for p in prices],spread[i:j+1]*k) for k in (0,1,2)]
                    rows.append((sym,f'{name}-{length}-{h}',fold,t[i],d,cost,efficiency[i-1],t[j]-t[i]!=pd.Timedelta(hours=h),*cache[d]))
                    free[name] = j
a=pd.DataFrame(rows,columns='symbol rule fold time side cost efficiency gap gross net stress'.split())
a.to_csv(out/'trades.csv',index=False)
if not wide:
    b=a.query("symbol=='BTCUSD' and rule=='base-24-8' and fold==1").copy()
    assert len(b)==111 and abs(b.net.sum()+13.34694)<.0001
    b['exit']=np.select([b.net<=-1,b.net>=2],['stop','target'],'timeout')
    b['week']=b.time.dt.strftime('%G-%V')
    for k in ['side','exit','week',b.efficiency>=.25]:
        print(b.groupby(k).net.agg(['size','sum']).round(3))
    print('wins',sum(b.net>0),'gross net stress',b[['gross','net','stress']].sum())
grid=a.groupby(['symbol','rule','fold']).agg(n=('net','size'),net=('net','sum'),stress=('stress','sum'),gaps=('gap','sum'))
grid.to_csv(out/'grid.csv')
results=[]
for sym,g in a.groupby('symbol'):
    for f in (1,2,3):
        tr=g[g.fold<f].groupby('rule').stress.agg(['size','mean','std'])
        score=(tr['mean']-tr['std']/np.sqrt(tr['size']))[tr['size']>=40]
        if score.empty:
            continue
        rule=score.idxmax()
        x=g[(g.rule==rule)&(g.fold==f)]
        results.append((sym,f,rule,score.max(),len(x),x.net.sum(),x.stress.sum()))
    q=g[g.fold>0].groupby('rule').agg(n=('net','size'),net=('net','sum'),stress=('stress','sum'))
    print(sym,q[q.n>=40].nlargest(3,'stress').round(2))
r=pd.DataFrame(results,columns='symbol fold rule training_score n net stress'.split())
r.to_csv(out/'selection.csv',index=False)
print(r.round(3).to_string(index=False))
