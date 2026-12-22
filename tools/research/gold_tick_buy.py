"""Read-only BUY replay. Broker clock = New York + seven hours."""
import itertools
import numpy as np
import pandas as pd
import MetaTrader5 as mt

if not mt.initialize() or mt.account_info().trade_mode != mt.ACCOUNT_TRADE_MODE_DEMO:
    raise RuntimeError("Demo required")
symbol = "GOLD.i#"
h = pd.DataFrame(mt.copy_rates_from_pos(symbol, mt.TIMEFRAME_H1, 1, 9000))
h.index = pd.to_datetime(h.time, unit="s", utc=True)
c = h.close
risk = 1.5*(np.maximum(h.high,c.shift())-np.minimum(h.low,c.shift())).rolling(20).mean()
fast = c.ewm(span=12,adjust=False).mean()
slow = c.ewm(span=48,adjust=False).mean()
eff = c.diff(12)/c.diff().abs().rolling(12).sum()
vol = risk/c
signals = pd.DataFrame(dict(base=c>0, trend=(fast>slow)&(slow.diff(4)>0),
    efficient=eff>.35, moderate=vol<vol.rolling(100).median()*1.2,
    breakout=c>h.high.shift(), reclaim=(h.low<=fast)&(c>fast), impulse=c.diff()>.15*risk))
paths=[]
end=h.index[-1].floor("D")
for day in pd.date_range(end-pd.Timedelta(days=90),end,inclusive="left")[::-1]:
    candidates=[]
    for t in pd.date_range(day,periods=24,freq="h"):
        ny=t-pd.Timedelta(hours=7)
        i=t-pd.Timedelta(hours=1)
        if i not in h.index or ny.weekday()>=5 or (ny.hour-17)%24+3>=24 or (ny.weekday()==4 and ny.hour>=14):continue
        r=risk[i]
        if c.diff(12)[i]>r and 0<h.spread[i]*.01<=.05*r:candidates.append((t,i,r))
    if not candidates:continue
    a=mt.copy_ticks_range(symbol,day.to_pydatetime(),(day+pd.Timedelta(hours=27)).to_pydatetime(),mt.COPY_TICKS_ALL)
    if a is None or not len(a):
        print("missing",day,mt.last_error(),flush=True)
        continue
    a=a[(a["bid"]>0)&(a["ask"]>a["bid"])]
    ms=a["time_msc"]
    for t,i,r in candidates:
        start=int(t.timestamp()*1000)
        l,u=ms.searchsorted([start,start+10800000])
        if u>=len(ms) or u<=l or ms[l]-start>10000 or ms[u]-start-10800000>10000 or np.diff(ms[l:u+1]).max()>120000:continue
        if a["ask"][l]-a["bid"][l]>.05*r:continue
        # Model BUY 0.5R activation, 0.05R floor and 0.7R trail.
        x=(a["bid"][l:u+1]-a["ask"][l])/r
        peak=np.maximum.accumulate(x)
        stop=np.where(peak>=.5,np.maximum(.05,peak-.7),-1.)
        hit=np.flatnonzero((x<=stop)|(x>=2))
        j=hit[0] if len(hit) else len(x)-1
        paths.append(dict(time=t,finish=ms[l+j],net=min(x[j],2)-.1/r,stress=min(x[j],2)-.4/r,**signals.loc[i].to_dict()))
    print(day.date(),len(candidates),len(paths),flush=True)
mt.shutdown()
df=pd.DataFrame(paths).sort_values("time")
df.to_csv("reports/gold_tick_paths.csv",index=False)
out=[]
for regime,rule in itertools.product(["base","trend","efficient","moderate"],["base","breakout","reclaim","impulse"]):
    free=0
    winner=False
    trades=[]
    for p in df.to_dict("records"):
        now=int(p["time"].timestamp()*1000)
        if now<free or not p[regime]:continue
        repeat=winner and now-free<=10800000
        if repeat and not p[rule]:continue
        free=p["finish"]
        winner=p["net"]>0
        trades.append((p["time"],p["net"],p["stress"],repeat))
    row=dict(regime=regime,rule=rule)
    for label,lo,hi in [("early",90,30),("late",30,0)]:
        part=[x for x in trades if hi<(end-x[0]).total_seconds()/86400<=lo]
        row.update({label+"_n":len(part),label+"_net":sum(x[1] for x in part),label+"_stress":sum(x[2] for x in part),label+"_repeat":sum(x[3] for x in part)})
    out.append(row)
result=pd.DataFrame(out)
result.to_csv("reports/gold_tick_buy.csv",index=False)
print(result.round(2).to_string(index=False))
