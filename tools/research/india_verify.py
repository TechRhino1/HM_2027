"""Read-only cross-check of the HM price feed and matched TradingView options.

Capture first, then run again after the indicated delay. Never infer an option
quote timestamp from the time the HTTP request completed.
"""
import argparse
import math
import statistics
import json
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from pathlib import Path

import requests

from jarvis.markets.data import feeds,nse,tradingview
from jarvis.markets.india_lab import directory, dashboard
from jarvis.markets.options import chain_analytics
from jarvis.markets.options.pricing import black76,greeks

COLUMNS = ["name","strike","expiration","option-type","bid","ask","delta","gamma",
           "theta","vega","iv","time","last_update_time","update_mode"]
FIELDS = ("bid","ask","mid","delta","gamma","theta","vega","iv")
IST=nse.IST


def tv_options(symbol, expiry, strikes):
    underlying=tradingview.india_id(symbol)
    payload=dict(index_filters=[dict(name="underlying_symbol",values=[underlying])],
                 columns=COLUMNS,filter=[
                     dict(left="expiration",operation="equal",right=expiry),
                     dict(left="strike",operation="in_range",right=[min(strikes),max(strikes)])],
                 range=[0,200])
    res=requests.post("https://scanner.tradingview.com/options/scan",json=payload,
                      headers={"User-Agent":"Mozilla/5.0"},timeout=20)
    res.raise_for_status()
    out={}
    for raw in res.json()["data"]:
        v=dict(zip(COLUMNS,raw["d"]))
        if v["expiration"]!=expiry or v["strike"] not in strikes or v["option-type"] not in ("call","put"):
            continue
        v["symbol"]=raw["s"]
        if v["iv"] is not None:
            v["iv"]*=100
        if v["bid"] and v["ask"] and 0<v["bid"]<=v["ask"]:
            v["mid"]=(v["bid"]+v["ask"])/2
        out[f"{v['strike']:g}/{v['option-type']}"]=v
    return out


def capture(symbol):
    chain=feeds.chain(symbol)
    stamp=chain.prov.as_of
    analysis=chain_analytics.analyse(chain,as_of=datetime.fromtimestamp(stamp,IST) if stamp else None)
    expiry=int(datetime.strptime(chain.expiry,"%d-%b-%Y").strftime("%Y%m%d"))
    strikes=sorted(analysis["strikes"],key=lambda r:abs(r["strike"]-chain.spot))[:3]
    sides=[q for row in chain.rows for q in (row.call,row.put) if q]
    return dict(symbol=symbol,expiry=expiry,ts=stamp,source=chain.prov.source,kind=chain.prov.kind,
                forward=analysis["forward"] if stamp else None,years=analysis["years_to_expiry"] if stamp else None,
                published_at=chain.published_at,
                book=dict(strikes=len(chain.rows),last_trades=sum(q.ltp>0 for q in sides),
                          two_sided=sum(chain_analytics.mid(q) is not None for q in sides),
                          depth_pairs=sum(q.bid_qty>0 and q.ask_qty>0 for q in sides)),
                note=chain.prov.note,received=time.time(),
                spot=chain.spot,strikes=[r["strike"] for r in strikes],
                sides={f"{r['strike']:g}/{k}":r[k] for r in strikes for k in ("call","put") if r.get(k)})


def attribution(hm,quotes,key,now):
    """Diagnostic only. Fit a discount on OTHER strikes, never adjust HM recommendations."""
    strike,side=key.split("/")
    vol=quotes[key].get("iv")
    if not vol or vol<=0 or not hm.get("spot") or not hm.get("expiry"):
        return None
    pairs=[]
    for other,call in quotes.items():
        k,typ=other.split("/")
        if k==strike or typ!="call":
            continue
        put=quotes.get(k+"/put",{})
        if call.get("delta") is not None and put.get("delta") is not None:
            pairs.append(call["delta"]-put["delta"])
    if not pairs or not all(.9<d<=1.01 for d in pairs):
        return None
    discount=statistics.median(pairs)
    expiry=datetime.strptime(str(hm["expiry"]),"%Y%m%d").replace(tzinfo=IST)
    anchor=hm.get("ts") or hm.get("published_at")
    if not anchor:
        return None
    observed=datetime.fromtimestamp(anchor,IST)
    clocks={"exchange_time":hm.get("years"),"calendar_days":(expiry.date()-observed.date()).days/365}
    results={}
    for clock,t in clocks.items():
        if not t or t<=0 or (clock=="exchange_time" and not hm.get("ts")):
            continue
        args=(hm["spot"],float(strike),t,vol/100,side=="call")
        model={k:v*discount for k,v in greeks(*args).items()}
        model["theta"]-=math.log(discount)*discount*black76(*args)/(365*t)
        results[clock]=dict(days=t*365,model=model,
            residual={k:v-quotes[key][k] for k,v in model.items() if quotes[key].get(k) is not None})
    return dict(spot=hm["spot"],tv_iv_pct=vol,inferred_discount=discount,scenarios=results,
                date_basis="chain" if hm.get("ts") else "publication date only")


def compare(hm, quotes, now):
    compared=[]
    for key,a in hm["sides"].items():
        b=quotes.get(key)
        if not b:
            compared.append(dict(key=key,status="missing contract"))
            continue
        ts=b.get("last_update_time")
        if isinstance(ts,(int,float)) and ts>1e12:
            ts/=1000
        valid=bool(isinstance(ts,(int,float)) and 0<ts<=now and hm["ts"] and 0<hm["ts"]<=now)
        skew=abs(ts-hm["ts"]) if valid else None
        live=(valid and skew<=10 and now-ts<=10 and now-hm["ts"]<=10 and
              hm["kind"]=="live" and b["update_mode"]=="streaming")
        status="live aligned" if live else "delayed or stale" if valid and skew<=10 else "unaligned"
        values={}
        for f in FIELDS:
            left,right=a.get(f),b.get(f)
            if f in ("bid","ask","mid") and (not a.get("bid") or not a.get("ask") or a["bid"]>a["ask"]):
                left=None
            delta=None if None in (left,right) else round(left-right,8)
            values[f]={"hm":left,"tv":right,"difference":delta}
        if any(x["difference"] is None for x in values.values()):
            status="incomplete fields"
        compared.append(dict(key=key,tv_symbol=b["symbol"],status=status,skew=skew,tv_time=ts,
                             last_trade=a.get("ltp") or None,price_source=a.get("premium_source"),
                             iv_source=a.get("iv_source"),exchange_iv=a.get("exchange_iv"),
                             diagnostic=attribution(hm,quotes,key,now),
                             tv_mode=b["update_mode"],values=values))
    return compared


def verify(symbol,root,recheck):
    day=datetime.now(IST).strftime("%Y%m%d")
    path=root/f"{symbol}-{day}-capture.json"
    if recheck:
        hm=json.loads(path.read_text(encoding="utf8"))
    else:
        hm=capture(symbol)
        if path.exists():
            previous=json.loads(path.read_text(encoding="utf8"))
            if previous.get("received"):
                path.rename(root/f"{symbol}-{day}-{time.time_ns()}.json")
        path.write_text(json.dumps(hm,allow_nan=False),encoding="utf8")
    quotes=tv_options(symbol,hm["expiry"],hm["strikes"])
    return dict(symbol=symbol,expiry=hm["expiry"],source=hm["source"],hm_time=hm["ts"],
                forward=hm.get("forward"),years=hm.get("years"),book=hm.get("book"),published_at=hm.get("published_at"),
                hm_kind=hm["kind"],hm_received=hm.get("received"),hm_note=hm.get("note"),
                tv_received=time.time(),spot=hm["spot"],contracts=compare(hm,quotes,time.time()))


def run(symbols,recheck=False):
    root=directory()/"verification"
    root.mkdir(parents=True,exist_ok=True)
    report=dict(start=time.time(),session=feeds.session("IN"),recheck=recheck,options=[],stocks=[],
                diagnostic_note="Input sensitivity only. Uses TradingView IV, HM spot and discount inferred from other TradingView call/put deltas. Never treated as independent validation.",
                units="Premium in INR per unit, IV in percent, vega per volatility point, theta per calendar day.",
                instruction="Compare only like timestamps. During an open session run --recheck after the reported delay to reuse the original HM capture. Missing update times cannot establish live parity.")
    def safe(symbol):
        try:
            return verify(symbol,root,recheck)
        except Exception as exc:
            return dict(symbol=symbol,error=type(exc).__name__)
    with ThreadPoolExecutor(3) as pool:
        report["options"]=list(pool.map(safe,symbols))
    local=dashboard()
    report["coverage"]=local.get("coverage")
    report["recorder_updated"]=local.get("updated")
    picks=local.get("picks",[])
    if picks:
        ids=[tradingview.india_id(r["symbol"]) for r in picks]
        try:
            fresh=tradingview.scan(ids,"IN")
            for row,ticker in zip(picks,ids):
                remote=fresh.get(ticker,{})
                a,b=row["prov"].get("as_of"),remote.get("prov",{}).get("as_of")
                report["stocks"].append(dict(symbol=row["symbol"],tv_symbol=ticker,hm=row["entry"],
                    tv=remote.get("close"),hm_time=a,tv_time=b,same_bar=bool(a and a==b),
                    tv_kind=remote.get("prov",{}).get("kind")))
        except Exception as exc:
            report["stocks_error"]=type(exc).__name__
    report["finished"]=time.time()
    dest=root/datetime.now(IST).strftime("comparison-%Y%m%d-%H%M%S.json")
    dest.write_text(json.dumps(report,indent=2,allow_nan=False),encoding="utf8")
    summary=dict(finished=report["finished"],options=[])
    for row in report["options"]:
        sample=dict(symbol=row["symbol"],expiry=row.get("expiry"),book=row.get("book"),
                    error=row.get("error"),note=row.get("hm_note"),contracts=[])
        for c in row["contracts"]:
            sample["contracts"].append({k:c.get(k) for k in
                ("key","status","last_trade","values","tv_mode","price_source")})
        summary["options"].append(sample)
    tmp=dest.with_suffix(".tmp")
    tmp.write_text(json.dumps(summary,allow_nan=False),encoding="utf8")
    tmp.replace(root/"summary.json")
    print(dest,report["session"].get("status"))
    for row in report["options"]:
        pairs=row.get("contracts",[])
        print(row["symbol"],row.get("error") or row.get("expiry"),len(pairs),
              sum("values" in p for p in pairs),"matched",sum(p["status"]=="live aligned" for p in pairs),"aligned live")
    return report


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("symbols",nargs="*",default=["NIFTY","BANKNIFTY","FINNIFTY","MIDCPNIFTY","SENSEX","RELIANCE"])
    parser.add_argument("--recheck",action="store_true",help="Compare saved HM snapshot with later TradingView data")
    args=parser.parse_args()
    if not all(s and all(c.isalnum() or c in "-&_" for c in s) for s in args.symbols):
        parser.error("Use NSE or BSE symbols")
    run(args.symbols,args.recheck)
