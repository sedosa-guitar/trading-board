"""Public Yahoo Finance charts as alternative evidence for extended US sessions."""

from http.client import IncompleteRead
import json
import re
from urllib.parse import quote, urlencode
from urllib.request import Request, urlopen

from board import number
from engine import BAR, NY, UTC, candle, datetime, iso, session
from trading_hours import extended_session


def yahoo_sessions(symbol, now, days="5d"):
    if not re.fullmatch(r"[A-Z][A-Z0-9]{0,9}",symbol):
        raise ValueError("Unbekanntes US-Kürzel.")
    raw = yahoo_chart(symbol, interval="5m", range=days, includePrePost="true")
    return parse_yahoo_sessions(symbol,raw,now)


def yahoo_chart(symbol, **params):
    query=urlencode(params)
    url="https://query1.finance.yahoo.com/v8/finance/chart/"+quote(symbol)+"?"+query
    request=Request(url,headers={"User-Agent":"TradingBoard/1.0"})
    try:
        with urlopen(request,timeout=8) as response:
            return json.load(response)
    except IncompleteRead as error:
        raise OSError("Unvollständige Kursantwort von Yahoo Finance") from error


def yahoo_daily(symbol, now):
    raw = yahoo_chart(symbol, interval="1d", range="1y")
    result, = raw["chart"].get("result") or []
    meta = result["meta"]
    if (meta["symbol"] != symbol or meta["currency"] != "USD" or meta["dataGranularity"] != "1d"
            or meta["exchangeTimezoneName"] != "America/New_York"
            or meta["exchangeName"] not in {"NYQ","NMS","NGM","NCM"}):
        raise ValueError("Yahoo Finance lieferte abweichende Instrumentdaten.")
    quotes = result["indicators"]["quote"][0]
    values = (quotes[field] for field in ("open","high","low","close","volume"))
    bars = []
    for stamp,o,h,l,c,v in zip(result["timestamp"],*values,strict=True):
        day = datetime.fromtimestamp(stamp,NY).date()
        bounds = session(day)
        if not bounds or bounds[1]+BAR>now or any(price is None for price in (o,h,l,c)):
            continue
        o,h,l,c = (number(price,.00000001,10000000) for price in (o,h,l,c))
        if l <= min(o,c) <= max(o,c) <= h:
            bars.append(dict(day=day.isoformat(),start=iso(bounds[0]),end=iso(bounds[1]),received=iso(now),
                             open=o,high=h,low=l,close=c,symbol=symbol,currency="USD",
                             source="Yahoo Finance · Tageskerze",volume=number(v,0,1e12) if v is not None else None))
    return bars


def parse_yahoo_sessions(symbol,raw,now):
    results=raw["chart"].get("result") or []
    if len(results)!=1:
        raise ValueError("Yahoo Finance lieferte keinen eindeutigen Basiswert.")
    result=results[0]
    meta=result["meta"]
    if (meta["symbol"]!=symbol or meta["currency"]!="USD" or meta["dataGranularity"]!="5m"
            or meta["exchangeTimezoneName"]!="America/New_York" or meta["exchangeName"] not in {"NYQ","NMS","NGM","NCM"}):
        raise ValueError("Yahoo Finance lieferte abweichende Instrumentdaten.")
    quotes=result["indicators"]["quote"][0]
    bars={}
    values=(quotes[field] for field in ("open","high","low","close"))
    for stamp,o,h,l,c in zip(result["timestamp"],*values,strict=True):
        start=datetime.fromtimestamp(stamp,UTC)
        phase=extended_session(start)
        if not phase:
            bounds=session(start.astimezone(NY).date())
            if bounds and bounds[0]<=start and start+BAR<=bounds[1] and not (start-bounds[0])%BAR:
                phase="regular"
        if not phase or start+BAR>now or any(p is None for p in (o,h,l,c)):
            continue
        o,h,l,c=(number(p,.00000001,10000000) for p in (o,h,l,c))
        if not l<=min(o,c)<=max(o,c)<=h:
            continue
        bars[start]=dict(candle(start,o,h,l,c,"Yahoo Finance · US-Chart",symbol,now),
                         session=phase,venue=meta["exchangeName"])
    return [bars[start] for start in sorted(bars)]
