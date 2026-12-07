"""Daily US stock and ETF history from Nasdaq's public market activity pages."""

import json
from datetime import datetime, timedelta
from subprocess import CalledProcessError, TimeoutExpired, check_output
from urllib.parse import quote, urlencode

from board import number
from engine import BAR, NY, iso, session


def fetch_history(url):
    try:
        response = check_output(["curl", "--fail", "--silent", "--max-time", "8",
                                 "--max-filesize", "2000000", "--user-agent", "Mozilla/5.0", "--header", "Accept: application/json", url],
                                timeout=10)
        return json.loads(response)
    except (CalledProcessError, TimeoutExpired) as error:
        raise OSError("Nasdaq-Tagesdaten nicht erreichbar.") from error


def nasdaq_daily(symbol, now, request=fetch_history):
    today = now.astimezone(NY).date()
    parameters = urlencode({
        "assetclass": "etf" if symbol == "QQQ" else "stocks",
        "fromdate": (today-timedelta(days=380)).isoformat(),
        "todate": today.isoformat(),
        "limit": 300,
    })
    url = f"https://api.nasdaq.com/api/quote/{quote(symbol, safe='')}/historical?{parameters}"
    payload = request(url)
    data = payload.get("data") or {}
    if payload.get("status", {}).get("rCode") != 200 or data.get("symbol") != symbol:
        raise ValueError("Nasdaq lieferte keinen eindeutig passenden Basiswert.")
    rows = (data.get("tradesTable") or {}).get("rows") or []
    bars = {}
    for row in rows:
        day = datetime.strptime(row["date"], "%m/%d/%Y").date()
        bounds = session(day)
        if not bounds or bounds[1]+BAR > now:
            continue
        prices = (row[key].strip() for key in ("open", "high", "low", "close"))
        o,h,l,c = (number(price.removeprefix("$").replace(",", ""), .00000001, 10000000)
                   for price in prices)
        if not l <= min(o,c) <= max(o,c) <= h:
            continue
        volume = row.get("volume", "").replace(",", "")
        bars[day] = dict(day=day.isoformat(), start=iso(bounds[0]), end=iso(bounds[1]), received=iso(now),
                         open=o, high=h, low=l, close=c, volume=int(volume) if volume.isdecimal() else None,
                         symbol=symbol, currency="USD", source="Nasdaq · Tageskerze")
    return [bars[day] for day in sorted(bars)]
