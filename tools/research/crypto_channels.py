"""Run with python -m tools.research.crypto_channels. Offline only."""
import json
from pathlib import Path
from time import perf_counter
import numpy as np
import pandas as pd
from .hourly_selection import root, periods, bracket

out = Path('reports/crypto_channels')
out.mkdir(exist_ok=True)
rows = []
for sym in ('ETHUSD', 'SOLUSD', 'ETHBTC'):
    path = root/sym/f'{sym}_H1_365d.parquet'
    meta = json.loads(path.with_suffix('.manifest.json').read_text())
    assert meta['quality']['ok'] and not meta['synthetic']
    cfg = meta['meta']
    df = pd.read_parquet(path)
    t = pd.DatetimeIndex(pd.to_datetime(df.time, utc=True))
    assert t.is_unique and t.is_monotonic_increasing
    ny = t.tz_convert('America/New_York')
    c = df.close
    atr = (np.maximum(df.high,c.shift())-np.minimum(df.low,c.shift())).rolling(20).mean().to_numpy()
    spread = np.where(df.spread>0,df.spread*cfg['point'],cfg['typical_spread_pips']*cfg['pip_size'])
    prices = [df[k].to_numpy() for k in ('open','high','low')]
    hour = pd.Timedelta(hours=1)
    for h in (8,12,16):
        start = perf_counter()
        fold = periods.searchsorted(t,side='right')-1
        ok = np.zeros(len(t),dtype=bool)
        ok[40:-h] = (((ny.hour[40:-h]-17)%24+h<24) &
                      (t[40:-h]-t[39:-h-1]==hour) & (fold[40:-h]>=0) &
                      (fold[40:-h]<4) & (fold[40:-h]==fold[40+h:]))
        fast = perf_counter()-start
        if sym=='ETHUSD' and h==12:
            start = perf_counter()
            slow = []
            for i in range(40,len(t)-h):
                if (ny[i].hour-17)%24+h>=24 or t[i]-t[i-1]!=hour:
                    continue
                f = periods.searchsorted(t[i],side='right')-1
                if 0<=f<4 and t[i+h]<periods[f+1]:
                    slow.append(i)
            elapsed = perf_counter()-start
            assert np.array_equal(slow,np.flatnonzero(ok))
            print('eligibility seconds',elapsed,fast,len(slow))
        for multiple in (3,4):
            risk = multiple*atr
            cache = {}
            valid = ok & np.roll((risk>0)&(spread<=.25*risk),1)
            for window in (24,48,96):
                breakout = (c>df.high.shift().rolling(window).max()).astype(int)-(c<df.low.shift().rolling(window).min()).astype(int)
                move = c.diff(window)
                signals = {'break':breakout,'fade':-breakout,'momentum':np.sign(move).where(abs(move)>risk,0)}
                for name,signal in signals.items():
                    side = np.roll(signal.to_numpy(),1)
                    for cap in (.1,.25):
                        free = 40
                        for i in np.flatnonzero(valid & (side!=0) & np.roll(spread<=cap*risk,1)):
                            if i<free:
                                continue
                            d = int(side[i])
                            j = i+h
                            if (i,d) not in cache:
                                cache[i,d] = [bracket(d,risk[i-1],*[p[i:j+1] for p in prices],spread[i:j+1]*k) for k in (0,1,2)]
                            rows.append((sym,f'{name}-{window}-{h}-{multiple}-{cap}',fold[i],t[i],t[j]-t[i]!=h*hour,*cache[i,d]))
                            free = j
a = pd.DataFrame(rows,columns='symbol rule fold time gap gross net stress'.split())
old = pd.read_csv('reports/crypto_wide/trades.csv')
for sym in a.symbol.unique():
    for window in (24,48,96):
        for h in (8,12,16):
            for cap,base in [(.1,'tight'),(.25,'base')]:
                x = a[(a.symbol==sym)&(a.rule==f'momentum-{window}-{h}-3-{cap}')]
                y = old[(old.symbol==sym)&(old.rule==f'{base}-{window}-{h}')]
                assert x.time.astype(str).tolist()==y.time.tolist()
                assert np.allclose(x[['net','stress']],y[['net','stress']])
a.groupby(['symbol','rule','fold']).agg(n=('net','size'),gross=('gross','sum'),net=('net','sum'),stress=('stress','sum'),gaps=('gap','sum')).to_csv(out/'grid.csv')
results = []
for sym,g in a.groupby('symbol'):
    for f in (1,2,3):
        train = g[g.fold<f].groupby('rule').stress.agg(['size','mean','std'])
        scores = (train['mean']-train['std']/np.sqrt(train['size']))[train['size']>=40]
        if scores.empty:
            continue
        rule = scores.idxmax()
        test = g[(g.rule==rule)&(g.fold==f)]
        results.append((sym,f,rule,scores.max(),len(test),test.net.sum(),test.stress.sum(),test.gap.sum()))
    q = g[g.fold>0].groupby('rule').agg(n=('net','size'),gross=('gross','sum'),net=('net','sum'),stress=('stress','sum'),gaps=('gap','sum'))
    print(sym,q[q.n>=40].nlargest(2,'stress').round(2))
r = pd.DataFrame(results,columns='symbol fold rule score n net stress gaps'.split())
r.to_csv(out/'selection.csv',index=False)
print(r.round(3).to_string(index=False))
