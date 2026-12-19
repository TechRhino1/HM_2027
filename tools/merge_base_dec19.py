"""Assemble and verify the complete measured report before atomic publication."""
from pathlib import Path
import json,math,sys,csv,hashlib,os
import pandas as pd
from jarvis.intelligence.honest_base_rates import DEFAULT_REPORT_PATH,get_base_rate
from jarvis.intelligence.decision_engine import _BASE_RATE_WIDTHS
from tools.revalidate import SYMBOLS,STYLES
from tools.scan_signals import STYLE_OF_TF

base=Path(DEFAULT_REPORT_PATH)
root=Path('reports/staging/base_dec19')
old=base.read_bytes()
p=json.loads(old)
missing=[]
for sym in SYMBOLS.split(','):
    for tf,style in STYLE_OF_TF.items():
        if style not in STYLES.split(','): continue
        key=f'{style}({tf})'
        if sym in p['styles'][key]: continue
        src=root/f'{sym}.json'
        if not src.exists():
            missing.append(sym)
            continue
        obj=json.loads(src.read_text())
        cell=obj['styles'][key][sym]
        bars=pd.read_parquet(root/sym/f'{sym}_{tf}_365d.parquet',columns=['time'])
        assert len(bars)==cell['bars'] and bars.time.max()<pd.Timestamp('2026-06-15')
        cell.update(generated=obj['generated'],sampling='128 stratified decision bars, seed 20261219; fill indexed at following open',first=str(bars.time.min()),last=str(bars.time.max()),window_days=int((bars.time.max()-bars.time.min()).days+1))
        for w in _BASE_RATE_WIDTHS:
            m=cell[f'tp{w:.1f}_costs']
            assert m['n']>=40 and 0<=m['win_rate_equiv']<=1 and math.isfinite(m['expectancy_r'])
        p['styles'][key][sym]=cell
stage=root/'merged.json'
stage.write_text(json.dumps(p,indent=1,allow_nan=False))
rows=[]
for sym in SYMBOLS.split(','):
    for s in STYLES.split(','):
        for w in _BASE_RATE_WIDTHS:
            r=get_base_rate(sym,s,path=str(stage),tp=w)
            valid=bool(r and not r.proxy and r.binary_equivalent and r.n and 0<=r.win_rate<=1)
            rows.append((sym,s,w,valid,r.n if valid else 0,r.win_rate if valid else None))
with (root/'coverage.csv').open('w',newline='') as f:
    writer=csv.writer(f)
    writer.writerow(('symbol','style','target','measured','n','p'))
    writer.writerows(rows)
print('Measured',sum(x[3] for x in rows),'of',len(rows),'waiting',sorted(set(missing)))
if '--publish' in sys.argv:
    assert not missing and len(rows)==768 and all(x[3] for x in rows)
    assert not Path('reports/staging/revalidate.lock').exists()
    backup=root/('before_'+hashlib.sha256(old).hexdigest()[:12]+'.json')
    if not backup.exists(): backup.write_bytes(old)
    assert base.read_bytes()==backup.read_bytes()==old
    os.replace(stage,base)
    print('Published',hashlib.sha256(base.read_bytes()).hexdigest())

