"""Daily public contract directories. No broker credentials are used here."""

import csv
import gzip
import io
import json
from datetime import date
from email.utils import parsedate_to_datetime
from functools import lru_cache

import requests
from .option_lab import clock

URLS = {
    "Upstox": "https://assets.upstox.com/market-quote/instruments/exchange/complete.json.gz",
    "Groww": "https://growwapi-assets.groww.in/instruments/instrument.csv",
    "Dhan": "https://images.dhan.co/api-data/api-scrip-master-detailed.csv",
}


def parse(name, raw):
    rows = (
        json.loads(gzip.decompress(raw))
        if name == "Upstox"
        else csv.DictReader(io.StringIO(raw.decode("utf-8-sig", errors="replace")))
    )
    mapping = {}
    duplicates = set()
    for r in rows:
        side = r.get("instrument_type", r.get("OPTION_TYPE"))
        ex = r.get("exchange", r.get("EXCH_ID"))
        if side not in ("CE", "PE") or ex not in ("NSE", "BSE"):
            continue
        sym = r.get("underlying_symbol", r.get("UNDERLYING_SYMBOL"))
        if not sym:
            continue
        try:
            if name == "Upstox":
                if r["segment"] != ex + "_FO":
                    continue
                expiry = clock(r["expiry"] / 1000).date()
                option, spot = r["instrument_key"], r["underlying_key"]
            elif name == "Dhan":
                if r["SEGMENT"] != "D" or r["INSTRUMENT"] not in ("OPTIDX", "OPTSTK"):
                    continue
                expiry = date.fromisoformat(r["SM_EXPIRY_DATE"][:10])
                option = ex + "_FNO|" + r["SECURITY_ID"]
                spot = (
                    ("IDX_I" if r["INSTRUMENT"] == "OPTIDX" else ex + "_EQ")
                    + "|"
                    + r["UNDERLYING_SECURITY_ID"]
                )
            else:
                if r["segment"] != "FNO":
                    continue
                expiry = date.fromisoformat(r["expiry_date"][:10])
                option = ex + "|FNO|" + r["trading_symbol"]
                spot = ex + "|CASH|" + sym
            strike = float(r.get("strike_price", r.get("STRIKE_PRICE")))
            lot = int(float(r.get("lot_size", r.get("LOT_SIZE"))))
            tick = float(r.get("tick_size", r.get("TICK_SIZE"))) / (
                1 if name == "Groww" else 100
            )
            if tick <= 0 or lot <= 0 or not spot:
                continue
            k = f"{ex}:{sym}:{expiry:%d-%b-%Y}:{strike:g}:{side}"
            if k in mapping and mapping[k]["option"] != option:
                duplicates.add(k)
            mapping[k] = dict(option=option, spot=spot, lot=lot, tick=tick)
        except (KeyError, ValueError, TypeError):
            continue
    for k in duplicates:
        del mapping[k]
    return mapping


@lru_cache(maxsize=3)
def catalogue(name, day):
    resp = requests.get(URLS[name], timeout=25)
    resp.raise_for_status()
    modified = parsedate_to_datetime(resp.headers["Last-Modified"]).timestamp()
    if clock(modified).date().isoformat() != day:
        raise ValueError("Instrument directory not current")
    return parse(name, resp.content)
