"""Read-only MT5 demo diagnostics and chronological research. No execution or configuration changes."""
from pathlib import Path
import datetime as dt
import numpy as np
import pandas as pd

from jarvis.data.symbol_registry import resolve

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "reports" / "symbol_review"
SPLIT = pd.Timestamp("2026-08-10")
COINS = ("BTCUSD", "ETHUSD", "SOLUSD", "ETHBTC")


def stats(x):
    x = np.asarray(x, dtype=float)
    if not len(x):
        return {"n": 0}
    up, down = x[x > 0].sum(), -x[x < 0].sum()
    return dict(n=len(x), mean=x.mean(), net=x.sum(), wins=(x>0).mean(),
                pf=up/down if down else np.nan)


def interval(d, field):
    # Cluster by calendar week to keep nearby outcomes together.
    weekly = d.groupby(d.time.dt.to_period("W"))[field].agg(["sum", "count"]).to_numpy()
    if len(weekly) < 6:
        return np.nan, np.nan
    rng = np.random.default_rng(20261218)
    b = weekly[rng.integers(len(weekly), size=(3000, len(weekly)))].sum(axis=1)
    return np.quantile(b[:, 0]/b[:, 1], [.025, .975])


def replay():
    cols = ["symbol", "style", "width", "time", "side", "cost_r", "swap_r", "pnl_r", "score"]
    d = pd.read_parquet(ROOT/"research_out/selection/trades_365d.parquet", columns=cols)
    d["time"] = pd.to_datetime(d.time, utc=True).dt.tz_localize(None)
    d["day"] = d.time.dt.floor("D")
    d["net_r"] = d.pnl_r + d.swap_r
    d["stress"] = d.net_r - .5*d.cost_r
    d = d.sort_values("time", kind="stable")
    rows = []
    for (sym, style, width), g in d.groupby(["symbol","style","width"]):
        train = g.time < SPLIT-pd.Timedelta(days=7)
        cost_limit = g.loc[train, "cost_r"].median()
        score_limit = g.loc[train, "score"].quantile(.75)
        filters = {"base":g.time.notna(), "low_cost":g.cost_r<=cost_limit,
                   "high_score":g.score>=score_limit, "buy":g.side=="BUY", "sell":g.side=="SELL"}
        if sym in COINS:
            filters.update(weekday=g.day.dt.day_of_week<5, weekend=g.day.dt.day_of_week>=5)
        for name, mask in filters.items():
            h = g.loc[mask].drop_duplicates("day")
            a, b = h[h.time<SPLIT-pd.Timedelta(days=7)], h[h.time>=SPLIT]
            lo, hi = interval(b, "stress")
            # Match the selected day and direction. This is a diagnostic
            # comparison to all same-side candidates, never an entry rule.
            control = g.loc[g.time>=SPLIT].groupby(["day","side"]).stress.mean()
            paired = b.copy()
            paired["delta"] = paired.stress - paired.set_index(["day","side"]).index.map(control).to_numpy()
            dl, dh = interval(paired, "delta")
            monthly = b.groupby(b.time.dt.to_period("M")).stress.agg(["sum","count"])
            rest = (b.stress.sum()-monthly["sum"])/(len(b)-monthly["count"]).replace(0,np.nan)
            rows.append(dict(symbol=sym, style=style, target=width, rule=name,
                cutoff={"low_cost":cost_limit,"high_score":score_limit}.get(name),
                train_n=len(a),train=a.net_r.mean(),train_stress=a.stress.mean(),
                test_n=len(b),test=b.net_r.mean(),test_stress=b.stress.mean(),low=lo,high=hi,
                cost=b.cost_r.mean(),swap=b.swap_r.mean(),win=(b.net_r>0).mean(),
                positive_months=int((monthly["sum"]>0).sum()),months=len(monthly),
                worst_without_month=rest.min(),same_side_delta=paired.delta.mean(),delta_lo=dl,delta_hi=dh,
                buy_n=int((b.side=="BUY").sum()),buy_stress=b[b.side=="BUY"].stress.mean(),
                sell_stress=b[b.side=="SELL"].stress.mean()))
    all_rows = pd.DataFrame(rows)
    all_rows.to_csv(OUT/"candidate_tests.csv",index=False,float_format="%.6f")
    # Lock selection on training performance only, including negative leaders.
    pick = all_rows[all_rows.train_n>=60].sort_values("train_stress",ascending=False).drop_duplicates("symbol")
    pick = pick.sort_values("symbol").copy()
    base = all_rows.query("rule=='base' and style=='SWING' and target==2").set_index("symbol")
    pick["baseline_test"] = pick.symbol.map(base.test)
    pick.to_csv(OUT/"per_symbol.csv",index=False,float_format="%.6f")
    print("Rows",len(d),"dates",d.time.min(),d.time.max(),"variants",len(rows))
    print(pick[["symbol","style","target","rule","train_stress","test_n","test","test_stress","low","high","baseline_test"]].round(3).to_string(index=False))


def crypto_bars(mt5):
    rows = []
    for symbol in COINS:
        name = symbol+"#"
        spec = mt5.symbol_info(name)
        data = mt5.copy_rates_from_pos(name, mt5.TIMEFRAME_H1, 1, 9000)
        if not spec or data is None or len(data)<500:
            raise RuntimeError("Missing H1 history for "+symbol)
        b = pd.DataFrame(data).sort_values("time")
        b["time"] = pd.to_datetime(b.time, unit="s")
        # Observe only completed bars. Enter on next open, exit six hours later.
        # Three non-overlapping sessions in server time, avoiding rollover.
        b["signal"] = np.sign(b.close.shift(1)-b.close.shift(25))
        b["end"] = b.open.shift(-6)
        b["ask_cost"] = b.spread*spec.point
        b["end_cost"] = b.ask_cost.shift(-6)
        keep = ((b.time.shift(-6)-b.time.shift(25)==pd.Timedelta(hours=31)) &
                b.time.dt.hour.isin([1,8,15]) & (b.signal!=0) & (b.ask_cost>0) & (b.end_cost>0))
        c = b.loc[keep].copy()
        for direction, rule in [(1,"momentum"),(-1,"reversal")]:
            side = c.signal*direction
            gross = 1e4*side*(c.end-c.open)/c.open
            spread = 1e4*np.where(side>0,c.ask_cost,c.end_cost)/c.open
            c["net"] = gross-spread
            c["stress"] = gross-1.5*spread
            for phase, mask in [("early",c.time<SPLIT-pd.Timedelta(days=7)),("later",c.time>=SPLIT)]:
                for session, subset in [("all",mask),("weekend",mask & (c.time.dt.day_of_week>=5)),
                                        ("weekday",mask & (c.time.dt.day_of_week<5))]:
                    sel = c[subset]
                    lo,hi = interval(sel,"stress")
                    rows.append(dict(symbol=symbol,rule=rule,phase=phase,session=session,
                        start=sel.time.min(),end=sel.time.max(),n=len(sel),gross_bp=gross[subset].mean(),
                        spread_bp=spread[subset].mean(),net_bp=sel.net.mean(),stress_bp=sel.stress.mean(),
                        low=lo,high=hi,min_lot=spec.volume_min,contract=spec.trade_contract_size))
    result = pd.DataFrame(rows)
    result.to_csv(OUT/"crypto_h1.csv",index=False,float_format="%.5f")
    print(result.query("session=='all'")[["symbol","rule","phase","n","gross_bp","spread_bp","net_bp","stress_bp","low","high"]].round(2).to_string(index=False))


def broker(mt5):
    now=dt.datetime.now(dt.timezone.utc)
    deals=mt5.history_deals_get(now-dt.timedelta(days=365),now+dt.timedelta(days=1))
    positions=mt5.positions_get()
    if positions is None or deals is None:
        raise RuntimeError("Incomplete snapshot")
    active={p.identifier for p in positions}
    groups={}
    for d in deals:
        if d.type in (0,1) and d.position_id and d.position_id not in active:
            groups.setdefault(d.position_id,[]).append(d)
    fills=[]
    for legs in groups.values():
        legs.sort(key=lambda x:x.time_msc)
        first=legs[0]
        if first.magic!=888999 or first.entry!=0 or any(x.entry==2 for x in legs):
            continue
        if abs(sum(x.volume*(1 if x.entry==0 else -1) for x in legs))>1e-7:
            raise RuntimeError("Unreconciled closed volume")
        fills.append(dict(symbol=resolve(first.symbol).canonical,side="BUY" if first.type==0 else "SELL",
            net=sum(x.profit+x.commission+x.fee+x.swap for x in legs),
            swap=sum(x.swap for x in legs),reason=legs[-1].reason,closed=legs[-1].time))
    d=pd.DataFrame(fills).sort_values("closed")
    rows=[]
    for symbol,g in d.groupby("symbol"):
        for side in ["ALL","BUY","SELL"]:
            h=g if side=="ALL" else g[g.side==side]
            if len(h):
                rows.append(dict(symbol=symbol,side=side,**stats(h.net),swap=h.swap.sum(),
                                 stop_net=h[h.reason==mt5.DEAL_REASON_SL].net.sum(),
                                 best_removed=h.net.sum()-h.net.max()))
    output=pd.DataFrame(rows)
    output.to_csv(OUT/"broker_closed.csv",index=False,float_format="%.5f")
    print(output[(output.side=="ALL")|output.symbol.isin(COINS)].round(2).to_string(index=False))


def main():
    import MetaTrader5 as mt5
    OUT.mkdir(exist_ok=True)
    if not mt5.initialize(timeout=10000):
        raise RuntimeError("Terminal unavailable")
    try:
        a=mt5.account_info()
        if not a or a.trade_mode!=mt5.ACCOUNT_TRADE_MODE_DEMO or a.currency!="USD":
            raise RuntimeError("Expected a USD demo")
        broker(mt5)
        crypto_bars(mt5)
    finally:
        mt5.shutdown()
    replay()


if __name__=="__main__":
    main()
