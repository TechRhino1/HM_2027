from datetime import datetime
import pytest
from jarvis.markets.data.models import OptionChain,ChainRow,Provenance
from jarvis.markets.data import bse,nse
from jarvis.markets.options import pricing,chain_analytics as ca
from jarvis.markets.options.premium_forecast import forecast
from tools.research.india_verify import attribution


def test_bse_last_trade_is_not_an_offer_or_mid():
    def side(p):
        return bse._side({p+"Series_Code":"contract","p_Series_Code":"put",p+"Last_Trd_Price":"703.60",
                          p+"BidPrice":"",p+"OfferPrice":"",p+"IV":"14.10"},p)
    c=OptionChain("SENSEX","24-Dec-2026",[],83654.4,[ChainRow(83600,side("C_"),side(""))],
                  20,Provenance("BSE","unavailable",None))
    a=ca.analyse(c)
    assert a["atm_straddle"] is None
    for key in ("call","put"):
        r=a["strikes"][0][key]
        assert r["ltp"]==703.6 and r["mid"] is None
        assert r["premium_source"]=="last_trade_only" and r["iv_source"]=="exchange"
        assert r.get("delta") is None


def test_stock_index_clocks_and_expired_payoff():
    t=datetime(2026,12,29,15,30,tzinfo=nse.IST)
    assert pricing.years_to_expiry("29-Dec-2026",t,symbol="NIFTY")==0
    assert pricing.years_to_expiry("29-Dec-2026",t,symbol="RELIANCE")*365*86400==pytest.approx(900)
    assert pricing.implied_vol(1,100,100,0,True) is None
    assert pricing.implied_vol(99,100,100,1/365,True) is None
    assert forecast(100,100,True,20,1/365,1,1)["unchanged_spot_and_iv"]==0


def test_held_out_diagnostic_does_not_use_own_delta():
    q={"100/call":{"delta":.5,"iv":20},"105/call":{"delta":.15},"105/put":{"delta":-.84}}
    hm={"spot":100,"expiry":20261224,"ts":1797588900,"years":6/365}
    a=attribution(hm,q,"100/call",1797588900)
    assert a["inferred_discount"]==pytest.approx(.99)
    q["100/call"]["delta"]=.7
    assert attribution(hm,q,"100/call",1797588900)["scenarios"]["exchange_time"]["model"]==a["scenarios"]["exchange_time"]["model"]


@pytest.mark.parametrize("call",[True,False])
def test_numerical_greeks(call):
    s,k,t,v=25772.,25700.,4/365,.1
    def price(x=s,h=t,sigma=v):
        return pricing.black76(x,k,h,sigma,call)
    g=pricing.greeks(s,k,t,v,call)
    assert g["delta"]==pytest.approx((price(s+.1)-price(s-.1))/.2,abs=1e-6)
    assert g["gamma"]==pytest.approx((price(s+.1)-2*price()+price(s-.1))/.01,abs=1e-7)
    assert g["vega"]==pytest.approx((price(sigma=v+.00001)-price(sigma=v-.00001))/.002,abs=1e-5)
    assert g["theta"]==pytest.approx((price(h=t-.000001)-price(h=t+.000001))/.00073,abs=1e-5)
