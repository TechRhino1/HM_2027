"""Intraday candidates, option scenarios and executable books. No brokerage operations."""
from datetime import datetime
from math import sqrt
from statistics import mean
from .data.nse import IST
from .options import chain_analytics, strategies
from .options.pricing import black76
from .india_models import setups
from .india_validation import VERSION, charges


def cutoff(ts):
    # Intentionally exit ahead of regular closing auctions. Short sessions need explicit bounds.
    return datetime.fromtimestamp(ts,IST).replace(hour=15,minute=20,second=0,microsecond=0).timestamp()


def stocks(symbol, bars, now):
    candidates = list(setups(bars, now))
    if not candidates:
        return []
    s = candidates[-1]
    if not 0 <= now-s["time"] < 300 or now+1800 >= cutoff(now):
        return []
    risk = 1.5*s["atr"]
    qty = int(1000/risk)
    if not qty or s["entry"] <= risk:
        return []
    return [dict(**s,symbol=symbol,option=False,group=f"{VERSION}/stock/{s['rule']}/{horizon}",
                 horizon=horizon,stop=s["entry"]-risk,target=s["entry"]+2*risk,risk=qty*risk,
                 until=now+1800 if horizon=="30m" else cutoff(now),
                 legs=[dict(key="NSE:"+symbol,side="BUY",qty=qty)]) for horizon in ("30m","close")]


def options(chain, now, index, books):
    an = chain_analytics.analyse(chain, as_of=datetime.fromtimestamp(chain.prov.as_of or now,IST))
    lot, iv, t = chain.lot_size, an.get("atm_iv"), an.get("years_to_expiry")
    if not lot or not iv or not t or t*365*86400 <= 1800 or now+1800 >= cutoff(now):
        return []
    symbol = chain.symbol
    exchange = "BSE" if symbol in ("SENSEX","BANKEX") else "NSE"
    prefix = f"{exchange}:{symbol}:{chain.expiry}:"
    for row in chain.rows:
        for kind, side in (("CE",row.call),("PE",row.put)):
            if side:
                books.setdefault(prefix+f"{row.strike:g}:{kind}",dict(bid=side.bid,ask=side.ask,
                    ask_qty=side.ask_qty,bid_qty=side.bid_qty,ts=chain.prov.as_of,kind=chain.prov.kind,
                    delay_sec=chain.prov.delay_sec))
    results = []
    for candidate in strategies.candidates(an):
        legs = candidate["legs"]
        if any(not l["iv"] or not l["volume"] or not l["spread_pct"] or l["spread_pct"]>(2 if index else 5)
               for l in legs):
            continue
        stats = strategies.evaluate(legs,an["forward"],t,iv/100,iv/100,lot)
        if stats["unlimited_loss"] or not stats["max_loss_per_lot"] or stats["max_loss_per_lot"]>=0:
            continue
        fees = friction = 0
        for leg in legs:
            leg.update(qty=lot*leg["lots"],key=prefix+f"{leg['strike']:g}:{leg['type']}",
                       spread_limit=.02 if index else .05)
            amount = leg["price"]*leg["qty"]
            fees += sum(charges(amount,side,True,exchange=="BSE") for side in (True,False))
            friction += (abs(leg["mid"]-leg["price"])+leg["price"]*.001)*leg["qty"]
        # Extrema of a bounded piecewise linear payoff occur at strikes or zero.
        worst = min(strategies.payoff_at(legs,price) for price in [0]+[leg["strike"] for leg in legs])
        risk = abs(worst)*lot+fees+friction
        # Five normal quadrature nodes for 30-minute spot shocks, three IV regimes.
        dt = 1800/(365*86400)
        scenarios = []
        for shock in (-.05,0,.05):
            pnl = 0.
            for z,w in ((-2,.06),(-1,.24),(0,.4),(1,.24),(2,.06)):
                forward = an["forward"]*(1+z*(iv/100)*sqrt(dt))
                for leg in legs:
                    price = black76(forward,leg["strike"],t-dt,max(.01,leg["iv"]/100+shock),leg["type"]=="CE")
                    pnl += w*(price-leg["price"])*leg["qty"]*(1 if leg["side"]=="BUY" else -1)
            scenarios.append(round(pnl-fees-friction,2))
        name = candidate["name"]
        segment = "index" if index else "stock option"
        results.append(dict(symbol=symbol,rule=name,option=True,expiry=chain.expiry,legs=legs,
            group=f"{VERSION}/{segment}/{name}/30m",horizon="30m",time=chain.prov.as_of,
            until=now+1800,risk=risk,entry=stats["net_debit"],breakevens=stats["breakevens"],
            stop=-.4*risk,target=.6*risk,scenarios=scenarios,score=mean(scenarios)/risk,
            fees=fees,prov=chain.prov.to_dict()))
    return sorted(results,key=lambda r:-r["score"])
