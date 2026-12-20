import time
import pytest
from jarvis.markets.data import feeds, nse, tradingview as tv
from jarvis.markets.equities import universe
from jarvis.markets import india_sources, india_lab
from tools.research.india_verify import compare, FIELDS


@pytest.mark.parametrize("symbol,expected",[
    ("BAJAJ-AUTO","NSE:BAJAJ_AUTO"),("NAM-INDIA","NSE:NAM_INDIA"),
    ("BAGMANE","NSE:BAGMANE.RR"),("BIRET","NSE:BIRET.RR"),("EMBASSY","NSE:EMBASSY.RR"),
    ("M&M","NSE:M&M"),("NIFTYNXT50","NSE:NIFTYJR"),("BANKEX","BSE:BANKEX")])
def test_provider_spelling(symbol,expected):
    assert tv.india_id(symbol)==feeds.tv_ticker(symbol,"IN")==universe.tv_id(symbol,"IN")==expected
    assert tv.india_id(expected)==expected


def test_fpi_is_index():
    assert "NIFTYFPI" in nse.INDEX_SYMBOLS and "NIFTYFPI" in india_lab.INDICES


def test_scanner_keeps_original_tickers(monkeypatch):
    def scan(ids,market):
        assert ids==["NSE:BAJAJ_AUTO","NSE:EMBASSY.RR"]
        return {k:{"Perf.W":1,"close":200,"average_volume_10d_calc":100000,
                   "prov":{"kind":"stale","as_of":123}} for k in ids}
    monkeypatch.setattr(tv,"scan",scan)
    rows,coverage=india_sources.screen(["BAJAJ-AUTO","EMBASSY"],[])
    assert {r["symbol"] for r in rows}=={"BAJAJ-AUTO","EMBASSY"}
    assert coverage["as_of"]==123 and coverage["missing"]==0 and coverage["stale"]==2


def test_never_substitute_download_time():
    now=time.time()
    row={"time":now-22000,"time|1":now-932,"update_mode":"delayed_streaming_900"}
    p=tv.provenance(row,"india",now)
    assert p["kind"]=="delayed" and p["as_of"]==now-932
    assert tv.provenance(row,"india",now+86400)["kind"]=="stale"
    assert tv.provenance({"update_mode":"streaming"},"india",now)["as_of"] is None
    assert tv.provenance({"time|1":now+4,"update_mode":"streaming"},"india",now)["kind"]=="unavailable"
    assert tv.provenance({"time":now-10,"update_mode":"streaming"},"india",now)["kind"]=="stale"
    assert nse.grade("index",now+300,True,60).kind=="unavailable"


def test_greeks_require_synchronized_quotes():
    now=time.time()
    side={k:1.0 for k in FIELDS}
    hm=dict(ts=now-2,kind="live",sides={"100/call":side})
    b=dict(side,symbol="contract",update_mode="delayed_streaming_900")
    check=lambda:compare(hm,{"100/call":b},now)[0]
    assert check()["status"]=="unaligned"
    b["last_update_time"]=now-3
    assert check()["status"]!="live aligned"
    b["update_mode"]="streaming"
    assert check()["status"]=="live aligned"
    b["last_update_time"]=now-30
    assert check()["status"]=="unaligned"
