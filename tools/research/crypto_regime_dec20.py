"""Offline H1 study. Run python -m tools.research.crypto_regime_dec20 on the Dec 20 broker snapshot."""
from pathlib import Path
import pandas as pd
import numpy as np
from itertools import product
from jarvis.forward_tests.gold_breakout_paper import bracket
out=Path('reports/crypto_regime_dec20')
out.mkdir(exist_ok=True)
old=pd.read_csv('reports/crypto_confirm_dec20/selected_trades.csv',parse_dates=['time'])
data={}
for sym in ['SOLUSD','ETHUSD','BTCUSD']:
    df=pd.read_parquet(f'reports/staging/{sym}_hourly_dec20.parquet').set_index('time')
    assert df.index.is_unique and df.index.is_monotonic_increasing
    data[sym]=df.loc['2021-09-18':'2026-12-18']
rr=pd.concat({s:d.close.pct_change(fill_method=None) for s,d in data.items()},axis=1,sort=True)
rows=[]
prior=[]
for s,df in data.items():
    if s=="BTCUSD":continue
    t=df.index
    c=df.close
    atr=(np.maximum(df.high,c.shift())-np.minimum(df.low,c.shift())).rolling(20).mean()
    risk=(2*atr).to_numpy()
    o,h,l,sp=[df[k].to_numpy(float) for k in ('open','high','low','cost')]
    def outcome(i,j,d,spread):
        return bracket(d,risk[i-1],o[i:j+1],h[i:j+1],l[i:j+1],spread)
    for row in old[(old.symbol==s)&(old.time.dt.year>=2025)].itertuples():
        i=t.get_loc(row.time)
        j=i+12
        spread=sp[i:j+1]
        if min(spread)<=0: spread=np.where(spread>0,spread,max(sp[i],np.quantile(sp[i-168:i],.9)))
        assert abs(outcome(i,j,row.side,spread)-row.net)<1e-7
        gross=outcome(i,j,row.side,spread*0)
        prior.append((s,row.time,row.side,gross,gross-row.net,row.net,row.stress))
    ret=c.pct_change()
    vol=ret.rolling(48).std().shift()
    z=ret/vol
    busy=df.tick_volume>df.tick_volume.rolling(48).quantile(.75).shift()
    market=rr.drop(columns=s).mean(axis=1,skipna=False).reindex(t)
    beta=ret.rolling(168).cov(market).shift()/market.rolling(168).var().shift()
    residual=ret-beta*market
    rz=residual/residual.rolling(96).std().shift()
    marketz=market/market.rolling(96).std().shift()
    hi=df.high.rolling(24).max().shift()
    lo=df.low.rolling(24).min().shift()
    trend=np.sign(c.diff(96))
    narrow=vol<vol.rolling(168).median()
    breakout=(c>hi).astype(int)-(c<lo).astype(int)
    fail=((df.low<lo)&(c>lo)&(c>df.open)).astype(int)-((df.high>hi)&(c<hi)&(c<df.open)).astype(int)
    signals={}
    efficiency=c.diff(24).abs()/c.diff().abs().rolling(24).sum()
    directional=efficiency>efficiency.rolling(720).median().shift()
    for name,d in [('break',breakout),('reject',fail),('rotation',breakout.where(directional,fail))]:
        for label,gate in [('liquid',busy),('quiet',narrow),('confirm',d*marketz>0),
                           ('diverge',d*marketz<0),('independent',d*rz>1),
                           ('trend',d==trend),('active_trend',busy&(d==trend)),
                           ('compression',busy&narrow.shift(fill_value=False))]:
            signals[name+'_'+label]=d*gate
    clock=t.to_numpy().astype('datetime64[h]').astype(int)
    day=t.normalize().to_numpy()
    spread_est=df.cost.where(df.cost>0).rolling(168,min_periods=48).quantile(.9).shift().to_numpy()
    for (name,signal),hold,cap in product(signals.items(),[6,12],[.08,.15]):
        v=signal.fillna(0).to_numpy()
        free=0
        for k in np.flatnonzero(v):
            i=k+1
            j=i+hold
            if i<max(250,free) or j>=len(t) or day[i]!=day[j] or clock[j]-clock[k]!=hold+1:continue
            if not (0<sp[k]<=cap*risk[k] and spread_est[i]>0):continue
            d=int(v[k])
            spread=sp[i:j+1]
            spread=np.where(spread>0,spread,np.maximum(sp[k],spread_est[i]))
            net=outcome(i,j,d,spread)
            stress=outcome(i,j,d,spread*2)-.02
            rows.append((s,f'{name}_{hold}h_{cap}',t[i],d,net,stress))
            free=j
p=pd.DataFrame(prior,columns='symbol time side gross spread_effect net stress'.split())
p['win']=p.net>0
p['stop']=p.net<=-1
p['target']=p.net>=2
p['year']=p.time.dt.year
print(p.groupby(['symbol','year','side']).agg(n=('net','size'),wins=('win','sum'),stops=('stop','sum'),targets=('target','sum'),gross=('gross','sum'),cost=('spread_effect','sum'),net=('net','sum')).round(3))
p.to_csv(out/'attribution.csv',index=False)
print(p.groupby('symbol').agg(n=('net','size'),gross=('gross','sum'),spread=('spread_effect','sum'),net=('net','sum')).round(3))
print(p.groupby(['symbol','side']).net.sum().round(3))
x=pd.DataFrame(rows,columns='symbol rule time side net stress'.split())
x['period']=np.select([x.time.dt.year<=2024,x.time.dt.year==2025],['train','2025'],default='2026')
stats=[]
for key,g in x.groupby(['symbol','rule','period']):
    eq=np.r_[0,g.net.cumsum()]
    stats.append((*key,len(g),g.net.sum(),g.stress.sum(),(np.maximum.accumulate(eq)-eq).max(),
                  g.stress.sum()-g.stress.max(),g.stress.mean()-g.stress.std()/np.sqrt(len(g))))
z=pd.DataFrame(stats,columns='symbol rule period n net stressed dd ex_best score'.split())
z.to_csv(out/'grid.csv',index=False)
pick=z.query("period=='train' and n>=60").sort_values('score',ascending=False).drop_duplicates('symbol')[['symbol','rule']]
chosen=z.merge(pick)
chosen.to_csv(out/'selected.csv',index=False)
x.merge(pick).to_csv(out/'selected_trades.csv',index=False)
print(chosen.round(3).to_string(index=False))
print('rule counts',x.groupby('symbol').rule.nunique())
q=z.groupby(['symbol','rule']).filter(lambda g:len(g)==3 and min(g.n)>=20 and min(g.ex_best)>0 and min(g.net)>0)
print('stable',q.round(3).to_string(index=False)[:800])




x.to_csv(out/'all_trades.csv',index=False)
print(z[z.period=='2026'].groupby('symbol').net.agg(['median',lambda v:(v>0).sum()]))
