"""Build missing audit cells offline, with reproducible stratified sampling before holdout."""
import sys, json, logging
from pathlib import Path
import numpy as np
import pandas as pd
from jarvis.config.runtime import set_offline
set_offline(True)
from jarvis.backtesting.signal_scan import SignalScanner
from tools import audit_trade_quality as audit
from tools.scan_signals import STYLE_OF_TF
logging.basicConfig(level=logging.ERROR)
root=Path("reports/staging/base_dec19")
root.mkdir(exist_ok=True,parents=True)
source=Path(audit.REAL_DIR)
audit.REAL_DIR=str(root)
audit.SIGNAL_DIR=str(root)
symbols='CA60 CHN50 ETHBTC EURJPY GBPJPY NETH25 US500 WTI'.split()
requested=sys.argv[1:] or symbols
assert set(requested)<=set(symbols)
for sym in requested:
    if (root/f'{sym}.json').exists(): continue
    (root/sym).mkdir(exist_ok=True)
    for tf in ('M5','M15','H1','H4'):
        out=root/f'{sym}_{tf}_365d_candidates.parquet'
        if out.exists(): continue
        path=source/sym/f'{sym}_{tf}_365d.parquet'
        meta=json.loads(path.with_suffix('.manifest.json').read_text())
        assert meta['quality']['ok'] and not meta['synthetic']
        df=pd.read_parquet(path)
        df.time=pd.to_datetime(df.time,utc=True).dt.tz_localize(None)
        assert df.time.is_monotonic_increasing and df.time.is_unique
        df=df[df.time<'2026-06-15'].reset_index(drop=True)
        assert len(df)>300
        df.to_parquet(root/sym/path.name,index=False)
        rng=np.random.default_rng(20261219)
        edges=np.linspace(100,len(df)-10,129,dtype=int)
        indices=set(rng.integers(edges[:-1],edges[1:]))
        x=SignalScanner(start_bar_idx=60,trade_style=STYLE_OF_TF[tf]).scan(df,sym,sample_indices=indices).candidates
        print(sym,tf,len(df),len(x),flush=True)
        assert len(x)>=40
        # The scanner records the decision bar. The simulator enters on the following open.
        x.bar_idx+=1
        x.time=df.time.iloc[x.bar_idx.to_numpy()].to_numpy()
        x.to_parquet(out,index=False)
    sys.argv=['audit','--broker-specs',str(root),'--window','365','--symbols',sym,'--out',str(root/f'{sym}.json')]
    audit.main()

