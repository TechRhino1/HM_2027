"""Research only. Use completed MT5 H1 bars in broker time; no overnight exposure."""
from pathlib import Path
import pandas as pd
import numpy as np
from itertools import product
from jarvis.forward_tests.gold_breakout_paper import bracket

out=Path('reports/crypto_dec20')
out.mkdir(exist_ok=True)
rows=[]
for sym in ('SOLUSD','ETHUSD','BTCUSD'):
    df=pd.read_parquet(f'reports/staging/{sym}_hourly_dec20.parquet')
    df=df[(df.time>='2021-09-18')&(df.time<'2026-12-19')].reset_index(drop=True)
    t=pd.DatetimeIndex(df.time)
    assert t.is_unique and t.is_monotonic_increasing
    o,h,l,c,sp=[df[k].to_numpy(float) for k in ['open','high','low','close','cost']]
    close=df.close
    atr=(np.maximum(df.high,close.shift())-np.minimum(df.low,close.shift())).rolling(20).mean()
    vol=close.pct_change().rolling(24).std()
    scale=(vol.rolling(720).median()/vol).clip(.25,1).to_numpy()
    trend=np.sign(close.diff(96))
    ema=close.ewm(span=12,adjust=False).mean()
    direction=np.sign(close-ema)
    signals={}
    for n in (24,48):
        change=close.diff(n)
        signals['momentum'+str(n)]=np.sign(change)*(change.abs()>2*atr)
        signals['breakout'+str(n)]=(close>df.high.shift().rolling(n).max()).astype(int)-(close<df.low.shift().rolling(n).min()).astype(int)
        signals['pullback'+str(n)]=direction*((direction==trend)&(direction!=direction.shift())&(direction*change>0))
    r=2*atr.to_numpy()
    hour=t.hour.to_numpy()
    dates=t.normalize().values
    ns=t.to_numpy().astype('datetime64[h]').astype(int)
    for (rule,signal),hours,session in product(signals.items(),[4,8],['all','afternoon']):
        free=0
        values=signal.fillna(0).to_numpy()
        for k in np.flatnonzero(values):
            i=k+1
            j=i+hours
            if i<max(800,free) or j>=len(t) or dates[i]!=dates[j] or (session=='afternoon' and not 12<=hour[i]<16):continue
            if ns[j]-ns[k]!=hours+1 or not (r[k]>0 and np.isfinite(scale[k])): continue
            if not 0<sp[i]<=.15*r[k]: continue
            # Unknown exit spreads use at least the entry spread and the trailing 90th percentile.
            spread=sp[i:j+1]
            if min(spread)<=0:
                spread=np.where(spread>0,spread,max(sp[i],np.quantile(sp[i-168:i],.9)))
            d=int(values[k])
            gains=[bracket(d,r[k],o[i:j+1],h[i:j+1],l[i:j+1],spread*m) for m in (1,2)]
            for name,w in [('flat',1.),('scaled',scale[k])]:
                rows.append((sym,f'{rule}_{hours}_{session}_{name}',t[i],d,w,w*gains[0],w*gains[1]))
            free=j
x=pd.DataFrame(rows,columns='symbol rule time side size net stress'.split())
x['window']=np.select([x.time.dt.year<=2024,x.time.dt.year==2025],['train','2025'],default='2026')
summary=[]
for (sym,rule,window),g in x.groupby(['symbol','rule','window']):
    eq=np.r_[0,g.net.cumsum()]
    summary.append([sym,rule,window,len(g),g.net.sum(),g.stress.sum(),(np.maximum.accumulate(eq)-eq).max(),
                    g.stress.sum()-g.stress.max(),g.stress.mean()-g.stress.std()/np.sqrt(len(g))])
z=pd.DataFrame(summary,columns='symbol rule window n net double_spread drawdown stress_ex_best score'.split())
z.to_csv(out/'results.csv',index=False)
picks=z.query("window=='train' and n>=100").sort_values('score',ascending=False).drop_duplicates('symbol')
selected=z.merge(picks[['symbol','rule']])
selected.to_csv(out/'selection.csv',index=False)
print(selected.round(3).to_string(index=False))
print('stable',z.groupby(['symbol','rule']).filter(lambda g:len(g)==3 and min(g.n)>=25 and min(g.net)>0 and min(g.stress_ex_best)>0).shape)
x.merge(picks[['symbol','rule']]).to_csv(out/'trades.csv',index=False)

