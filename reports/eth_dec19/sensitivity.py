"""Weekly resampling sensitivity, conditional on historical selections. Not a fresh test."""
from pathlib import Path
import pandas as pd
import numpy as np
from tools.research.hourly_selection import periods
out=Path('reports/eth_dec19/adaptive')
a=pd.read_csv(out/'trades.csv',parse_dates=['entry','end'])
first=periods[1]
weeks=int(np.ceil((periods[-1]-first).days/7))
idx=np.random.default_rng(791).integers(0,weeks,size=(20000,weeks))
rows=[]
def test(label,u):
    samples=u[idx].sum(axis=1)
    low,high=np.quantile(samples,[.025,.975])
    rows.append(dict(method=label,net=u.sum(),active_weeks=(u!=0).sum(),best_week=u.max(),without_best_week=u.sum()-u.max(),
                     low=low,high=high))
d={}
for m in ('fixed','original','expd_14d_top1_rank','expd_28d_top1_rank'):
    x=a[a.method==m].copy()
    x['week']=(x.entry-first).dt.days//7
    for col in ('net','stress'):
        v=x.groupby('week')[col].sum().reindex(range(weeks),fill_value=0.).values
        test(m+'_'+col,v)
        d[m,col]=v
    if m=='expd_14d_top1_rank':
        print(x.groupby(['fold','rule']).agg(n=('net','size'),net=('net','sum'),stress=('stress','sum')).round(3))
        y=a[a.method=='expd_28d_top1_rank']
        assert x[['entry','rule','net']].reset_index(drop=True).equals(y[['entry','rule','net']].reset_index(drop=True))
for col in ('net','stress'):
    test('14d_minus_original_'+col,d['expd_14d_top1_rank',col]-d['original',col])
r=pd.DataFrame(rows)
r.to_csv(out/'weekly_sensitivity.csv',index=False)
print(r.round(3).to_string(index=False))
