"""Read-only adapter for Vontobel's German public warrants finder."""

import json
import re
import subprocess
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, timedelta
from functools import lru_cache
from math import ceil, floor
from urllib.parse import urlencode

from board import number, validate_product
from catalog import quote_status
from engine import DE, UTC

ISSUER = "Vontobel"
FINDER = "https://markets.vontobel.com/de-de/produkte/hebel/optionsscheine"
ASSETS = {"AAPL": (100, "US0378331005")}
DIRECTIONS = {"Call":1,"Put":2}


@lru_cache(maxsize=128)
def fetch(path, bucket):
    # The public pages serve SSR instrument data. Curl negotiates the public HTTPS connection.
    completed = subprocess.run(["curl","-fsS","--max-time","7","--proto","=https",FINDER+path],
                               capture_output=True, check=True, timeout=9)
    match = re.search(rb'<script id="__NEXT_DATA__"[^>]*>(.*?)</script>',completed.stdout,re.DOTALL)
    if not match:
        raise ValueError("Produktdaten im öffentlichen Vontobel-Finder fehlen.")
    return json.loads(match.group(1))["props"]["pageProps"]["additionalData"]


def adapt(raw, isin, symbol, side, now, low, high, minimum, maximum):
    data, assets = raw["data"], raw["underlyings"]
    if (len(assets)!=1 or assets[0]["isin"]!=ASSETS[symbol][1] or data["isin"]!=isin
            or data["productType"]!=3 or data["direction"]!=DIRECTIONS[side]
            or not data["isActive"] or not data["isAfterFirstTrade"] or data["isEndOfLifeComplete"]
            or data["underlyingCurrency"]!="USD" or data["currency"]!="EUR"):
        return None
    terms = {event["type"]:date.fromisoformat(event["occurrence"][:10]) for event in raw["lifeCycle"]}
    today = now.astimezone(DE).date()
    strike = data["strikePrice"]
    days = (terms[7]-today).days
    if not today<terms[6]<=terms[7]<=terms[8] or not minimum<=days<=maximum or not low<=strike<=high:
        return None
    q=raw.get("price") or {}
    quote, issue=quote_status({"TimeStamp":{"Value":q.get("latestTimestamp")},
                               "Bid":{"Value":q.get("bid")},"Offer":{"Value":q.get("ask")}},
                              now,source=data["issuer"])
    return dict(validate_product(dict(isin=isin,wkn=data["wkn"],issuer=data["issuer"],symbol=symbol,
                side=side,strike=strike,strike_currency="USD",ratio=data["ratio"],expiry=terms[7].isoformat(),
                last_trade=terms[6].isoformat(),currency="EUR",kind="classic",url=FINDER+"/"+isin),today),
                underlying=assets[0]["name"],underlying_isin=assets[0]["isin"],exercise=terms[7].isoformat(),
                payout_date=terms[8].isoformat(),days=days,last_trade_derived=False,
                quote=quote, quote_issue=issue,
                issuer_tr_flag=data.get("isTradeRepublic"))


def search_vontobel(data, now=None, request=fetch):
    now = now or datetime.now(UTC)
    symbol, side = data["symbol"], data["side"]
    result=dict(issuer=ISSUER,results=[],retrieved_at=now.isoformat())
    if symbol not in ASSETS:
        return dict(result,status="unsupported")
    if data.get("currency")!="USD":
        return dict(result,status="currency")
    price=number(data["price"],.00000001,1000000)
    minimum=int(number(data["min_days"],1,365))
    maximum=int(number(data["max_days"],minimum,365))
    distance=number(data["distance"],0,100)
    band=price*distance/100
    low, high=price-band,price+band
    result["filters"]=dict(price=price,min_days=minimum,max_days=maximum,distance=distance,currency="USD")
    # The finder accepts integer endpoints. Retain the exact user band in local validation.
    query=urlencode(dict(u=ASSETS[symbol][0],direction=DIRECTIONS[side],
                         strike=f"min-{floor(low)}_max-{ceil(high)}"))
    bucket=int(now.timestamp())//60
    try:
        raw=request("?"+query,bucket)["productSearchData"]
        rows=[]
        for row in raw["items"]:
            if (row.get("direction")==DIRECTIONS[side] and row.get("productType")==3
                    and re.fullmatch(r"[A-Z]{2}[A-Z0-9]{10}",row["isin"]) and low<=row["strike"]<=high):
                days=(date.fromisoformat(row["maturity"][:10])-now.astimezone(DE).date()).days
                if minimum<=days<=maximum:
                    rows.append(row)
        rows.sort(key=lambda row:(abs(row["strike"]-price),row["maturity"],row["isin"]))
        def verify(row):
            try:
                product=adapt(request("/"+row["isin"],bucket),row["isin"],symbol,side,now,low,high,minimum,maximum)
            except (subprocess.SubprocessError, OSError, KeyError, ValueError, TypeError):
                return None
            if product:
                product.update(distance_pct=100*abs(product["strike"]-price)/price,ranked_by_spread=False)
            return product
        with ThreadPoolExecutor(max_workers=4) as pool:
            verified=[p for p in pool.map(verify,rows[:8]) if p]
        for p in verified:
            if p["quote"]:
                p["quote"]["source"]=ISSUER
        state="ok" if verified else "unavailable" if rows else "empty"
        return dict(result,status=state,results=verified[:3])
    except (subprocess.SubprocessError,OSError,ValueError,KeyError,TypeError):
        return dict(result,status="unavailable")
