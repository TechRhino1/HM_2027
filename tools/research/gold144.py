"""Gold H1 demo research only. Run with Python 3.12 from project root."""
import itertools
import MetaTrader5 as mt
import pandas as pd
import numpy as np

assert mt.initialize() and mt.account_info().trade_mode == mt.ACCOUNT_TRADE_MODE_DEMO
raw = mt.copy_rates_from_pos("GOLD.i#", mt.TIMEFRAME_M5, 1, 99000)
mt.shutdown()
f = pd.DataFrame(raw)
# Broker runs Eastern +7 hours, 17:00 NY rollover.
f.index = pd.to_datetime(f.time,unit="s") - pd.Timedelta(hours=7)
f = f.sort_index()
assert f.index.is_unique
h = f.resample("1h").agg(dict(open="first",high="max",low="min",close="last",time="count")).dropna()
c = h.close
r = 1.5*(np.maximum(h.high,c.shift())-np.minimum(h.low,c.shift())).rolling(20).mean()
v = r/c
med = v.rolling(120).median()
rows=[]
print(f.index[[0,-1]])
for side in [1,-1]:
    fast = c.ewm(span=8).mean()
    slow = c.ewm(span=24).mean()
    edge = h.high if side==1 else h.low
    tests = dict(momentum=c>0, breakout=side*(c-edge.shift())>0,
                 reclaim=(side*(c-fast)>0)&(side*((h.low if side==1 else h.high)-fast)<=0),
                 impulse=side*c.diff()>.15*r)
    trends = dict(base=c>0,ema=side*(fast-slow)>0,four=side*c.diff(4)>0)
    regimes = dict(allvol=v>0,normal=v.between(.7*med,1.3*med),expanding=v>med)
    valid = (side*c.diff(12)>r)&med.notna()&(h.time==12)
    paths={}
    for i in np.flatnonzero(valid):
        t=h.index[i]+pd.Timedelta(hours=1)
        if t.weekday()==5 or (t.weekday()==6 and t.hour<18) or (t.weekday()==4 and t.hour>=14) or (t.hour-17)%24+3>=24:continue
        j=f.index.searchsorted(t)
        if j+36>=len(f) or f.index[j]!=t or f.index[j+36]!=t+pd.Timedelta(hours=3):continue
        risk=r.iloc[i]
        a=f.iloc[j:j+37]
        if a.spread.iloc[0]*.01>.2*risk:continue
        for stress in [1,2]:
            s=a.spread.to_numpy()*.01*stress
            entry=a.open.iloc[0]+(s[0] if side==1 else 0)
            def move(x):return side*(x.to_numpy()+(s if side==-1 else 0)-entry)/risk
            good=move(a.high if side==1 else a.low)
            bad=move(a.low if side==1 else a.high)
            op=move(a.open)
            for mode in ["current","steps","tight","wide"]:
                stop=-1.
                result=op[36]
                end=t+pd.Timedelta(hours=3)
                peak=0
                for k in range(36):
                    if bad[k]<=stop or good[k]>=2:
                        result=min(stop,op[k]) if bad[k]<=stop else 2
                        end=a.index[k]+pd.Timedelta(minutes=5)
                        break
                    peak=max(peak,good[k])
                    if mode=="current":
                        if peak>=(.5 if side==1 else 1):stop=max(stop,.05 if side==1 else .3,peak-.7)
                    elif peak>=.5:
                        floor=0 if peak<.75 else .25 if peak<1 else .5 if peak<1.25 else .8 if peak<1.5 else 1
                        stop=max(stop,floor,peak-{"steps":1,"tight":.45,"wide":.8}[mode])
                paths[i,mode,stress]=(t,end,result-.10*stress/risk)
    ids=sorted(set(i for i,_,_ in paths))
    for e,tr,reg,mode in itertools.product(tests,trends,regimes,["current","steps","tight","wide"]):
        mask=(tests[e]&trends[tr]&regimes[reg]).to_numpy()
        row=dict(side=side,entry=e,trend=tr,vol=reg,exit=mode)
        for stress in [1,2]:
            free=pd.Timestamp.min
            trades=[]
            for i in ids:
                t,end,x=paths[i,mode,stress]
                if mask[i] and t>=free:
                    free=end
                    trades.append((t,x))
            for name,start,finish in [('train',0,.6),('check',.6,.8),('test',.8,1)]:
                lo,hi=[f.index[int(q*(len(f)-1))] for q in (start,finish)]
                xs=np.array([x for t,x in trades if lo<=t and t+pd.Timedelta(hours=3)<hi])
                curve=np.r_[0,xs.cumsum()]
                row.update({name+str(stress)+key:val for key,val in dict(n=len(xs),net=xs.sum(),dd=max(np.maximum.accumulate(curve)-curve),wins=sum(xs>0)).items()})
        rows.append(row)
df=pd.DataFrame(rows)
assert len(df)==288
df.to_csv("reports/gold144.csv",index=False)
for side,g in df.groupby("side"):
    eligible=g[(g.train1n>=50)&(g.check1n>=20)&(g.train2net>0)&(g.check2net>0)&(g.entry!="momentum")&(g.exit!="current")]
    print(side,len(eligible))
    print(pd.concat([g.head(1),eligible.nlargest(1,"check2net"),g.nlargest(1,"check2net")]).round(2).to_string(index=False))
