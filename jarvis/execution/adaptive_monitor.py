"""Passive matched-position observer. Failures must never interrupt existing exits."""
import json
import math
import threading
import time
from collections import Counter
from pathlib import Path

from jarvis.execution.adaptive import Frame, MODES, advance, released_stop

REPORT = Path(__file__).resolve().parents[2]/"reports"/"adaptive"
HORIZON = {"SCALP":3600, "DAY_TRADING":21600, "SWING":86400, "H4_SWING":172800}


def paper_status():
    try:
        obj = json.loads((REPORT/"forward.json").read_text())
        rows = []
        for sym,s in obj["symbols"].items():
            closes = s.get("closed",[])
            rows.append(dict(symbol=sym, feed=s["feed"], status=s.get("status","waiting"),
                             gaps=s.get("gaps",0), closed=len(closes),
                             results={m:round(sum(r["net"][m]-r["extra_cost"] for r in closes),3)
                                      for m in MODES}))
        return dict(updated=obj["updated"], stale=time.time()-obj["updated"]>45, rows=rows)
    except (OSError,KeyError,ValueError,TypeError):
        return dict(stale=True,rows=[])


def exposure(positions, risks, distances, equity, canon):
    groups = Counter()
    money, unknown, unprotected = 0., 0, 0
    for p in positions:
        if not p.sl:
            unprotected += 1
        r, d = risks.get(p.ticket), distances.get(p.ticket)
        if not r or not d or not p.sl or p.current_price<=0:
            unknown += 1
            continue
        side = 1 if p.type=="BUY" else -1
        delta = max(0., side*(p.current_price-p.sl)*r/d)
        money += delta
        symbol = canon(p.symbol)
        sector = ("crypto" if symbol in {"ETHBTC","SOLUSD","BTCUSD","ETHUSD"} else
                  "US indices" if symbol in {"US500","US30","NAS100"} else
                  "metals" if symbol in {"XAUUSD","XAGUSD"} else symbol)
        groups[sector] += delta
    return dict(risk=round(money,2), pct=round(100*money/equity,3) if equity>0 else None,
                unknown=unknown,unprotected=unprotected,
                clusters={k:round(v,2) for k,v in groups.items()})


class AdaptiveMonitor:
    def __init__(self):
        self.lock = threading.Lock()
        self.start = time.time()
        self.tracks = {}
        self.portfolio = {}
        try:
            self.models = json.loads((REPORT/"forecasts.json").read_text())
        except (OSError,ValueError):
            self.models = {}

    def update(self,pos,symbol,style,initial,price,atr,age,sl,split,demo):
        if not demo:
            return sl
        now = time.time()
        side = 1 if pos.type=="BUY" else -1
        risk = side*(pos.open_price-initial)
        if not (risk>0 and initial>0 and price>0 and atr>0 and age>=0):
            return sl
        r = side*(price-pos.open_price)/risk
        if not math.isfinite(r):
            return sl
        with self.lock:
            if len(self.tracks)>=500 and pos.ticket not in self.tracks:
                self.tracks.pop(next(iter(self.tracks)))
            s = self.tracks.setdefault(pos.ticket,dict(entry=pos.open_price,initial=initial,side=side,
                symbol=symbol,style=style,book={},prices=[],bucket=None,previous=now,
                peak=0.,worst=0.,complete=age<10 and now-age>self.start+1,volume=pos.volume))
            if (now-s["previous"]>10 or split or pos.volume!=s["volume"] or s["initial"]!=initial
                    or s["entry"]!=pos.open_price or s["side"]!=side):
                s["complete"]=False
            s["previous"]=now
            s["peak"]=max(s["peak"],r)
            s["worst"]=min(s["worst"],r)
            if s["bucket"]!=int(now//300):
                if "current" in s:
                    s["prices"]=(s["prices"]+[s["current"]])[-3:]
                s["bucket"]=int(now//300)
            s["current"]=r
            prev=s["prices"]
            horizon={"FT_GM12_XAUUSD":10800,"FT_BM48_BTCUSD":28800,"FT_GV5_GER40":1800,
                     "FT_GM6L_XAUUSD":10800,"FT_BMVL_BTCUSD":28800}.get(
                pos.comment,HORIZON.get(style,86400))
            frame=Frame(r,s["peak"],atr/risk,min(prev) if len(prev)==3 else -1.,
                        r-prev[0] if len(prev)==3 else 0.,age/horizon)
            target=side*(pos.tp-pos.open_price)/risk if pos.tp>0 else math.inf
            advance(s["book"],r,r,r,frame,target)
            zone="red" if r<0 else "green"
            trend="strong" if frame.strong else "failed" if frame.failed else "normal"
            key="|".join((symbol,style,pos.type,zone,trend))
            forecast=self.models.get(key) if (pos.comment.startswith("HMA2_") and s["complete"]
                                               and len(prev)==3) else None
            virtual=s["book"]["adaptive"]
            level=max(virtual["stop"],side*(sl-pos.open_price)/risk) if sl else virtual["stop"]
            action=("paper exit" if "exit" in virtual or virtual.get("pending") else
                    "protect" if level>=0 else "watch" if s["peak"]>=.25 else "hold")
            s["view"]=dict(ticket=pos.ticket,symbol=symbol,trend=trend,action=action,
                current=round(r,3),peak=round(s["peak"],3),worst=round(s["worst"],3),
                stop=None if action=="paper exit" else pos.open_price+side*level*risk,
                forecast=forecast,complete=s["complete"],updated=int(now))
            return released_stop(pos,symbol,style,frame,initial,sl,demo,s["complete"])

    def snapshot(self):
        with self.lock:
            return dict(portfolio=self.portfolio, positions=[s["view"] for s in self.tracks.values()
                        if "view" in s and time.time()-s["previous"]<15])

    def pop(self,ticket,actual):
        with self.lock:
            s=self.tracks.pop(ticket,None)
        if not s or not actual or actual<=0:
            return []
        risk=abs(s["entry"]-s["initial"])
        real=s["side"]*(actual-s["entry"])/risk
        return [dict(ticket=ticket,symbol=s["symbol"],trade_style=s["style"],mode="adaptive_v1_"+mode,
                entry=s["entry"],initial_sl=s["initial"],shadow_exit=s["entry"]+s["side"]*risk*v.get("exit",real),
                shadow_r=v.get("exit",real),actual_exit=actual,actual_r=real,shadow_hit="exit" in v,
                complete=s["complete"] and time.time()-s["previous"]<10)
                for mode,v in s["book"].items() if mode!="baseline"]
