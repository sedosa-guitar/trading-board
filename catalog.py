"""On-demand lookup through Société Générale's public German product finder."""

import json
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, timedelta
from decimal import Decimal
from functools import lru_cache
from urllib.parse import urlencode
from subprocess import CalledProcessError, TimeoutExpired, check_output

from board import number, validate_product
from engine import DE, UTC

SITE = "https://www.sg-zertifikate.de"
API = SITE + "/EmcWebApi/api/"
ISSUER = "Société Générale"
# Issuer asset IDs paired with the underlying ISIN returned by its product search.
ASSETS = {
    "AAPL": (405, "US0378331005"),
    "ADBE": (694, "US00724F1012"),
    "AMAT": (311, "US0382221051"),
    "AMD": (214, "US0079031078"),
    "AMZN": (498, "US0231351067"),
    "AVGO": (641, "US11135F1012"),
    "BAC": (473, "US0605051046"),
    "CAT": (483, "US1491231015"),
    "COP": (722, "US20825C1045"),
    "COST": (1604, "US22160K1051"),
    "CVX": (611, "US1667641005"),
    "DE": (699, "US2441991054"),
    "GE": (130, "US3696043013"),
    "GOOGL": (1505, "US02079K3059"),
    "GS": (600, "US38141G1040"),
    "HD": (701, "US4370761029"),
    "INTC": (49, "US4581401001"),
    "JNJ": (408, "US4781601046"),
    "JPM": (29, "US46625H1005"),
    "KO": (128, "US1912161007"),
    "LLY": (312, "US5324571083"),
    "LOW": (3905, "US5486611073"),
    "MCD": (691, "US5801351017"),
    "META": (446, "US30303M1027"),
    "MRK": (218, "US58933Y1055"),
    "MSFT": (331, "US5949181045"),
    "MU": (171, "US5951121038"),
    "NBIS": (646, "NL0009805522"),
    "NEE": (1603, "US65339F1012"),
    "NFLX": (516, "US64110L1061"),
    "NVDA": (320, "US67066G1040"),
    "PEP": (703, "US7134481081"),
    "PG": (30, "US7427181091"),
    "QCOM": (601, "US7475251036"),
    "SLB": (489, "AN8068571086"),
    "TSLA": (72, "US88160R1014"),
    "UNH": (596, "US91324P1021"),
    "WMT": (135, "US9311421039"),
    "XOM": (203, "US30233Q1085"),
}
CLASSIFICATIONS = {"Call": 3, "Put": 4}
BANK_HOLIDAYS = {
    2026: {"04-03", "04-06", "05-14", "05-25", "06-04"},
    2027: {"03-26", "03-29", "05-06", "05-17", "05-27"},
}
FIXED_HOLIDAYS = {"01-01", "05-01", "10-03", "12-24", "12-25", "12-26", "12-31"}
QUOTE_MAX_AGE = timedelta(minutes=5)


def last_trading_day(valuation):
    # SG: previous Frankfurt banking day for equity/index products.
    day = valuation - timedelta(days=1)
    while day.year in BANK_HOLIDAYS:
        if day.weekday() < 5 and day.isoformat()[5:] not in (FIXED_HOLIDAYS | BANK_HOLIDAYS[day.year]):
            return day
        day -= timedelta(days=1)
    return None


@lru_cache(maxsize=256)
def fetch(path, bucket):
    try:
        response = check_output(["curl", "--fail", "--silent", "--max-time", "7",
                                 "--max-filesize", "2000000", "--header", "Accept: application/json", API+path],
                                timeout=9)
    except (CalledProcessError, TimeoutExpired) as error:
        raise OSError("Optionsschein-Katalog nicht erreichbar.") from error
    return json.loads(response), datetime.now(UTC)


def quote_status(fields, now, source=ISSUER):
    try:
        stamp = datetime.fromisoformat(fields["TimeStamp"]["Value"])
        if stamp.tzinfo is None:
            stamp = stamp.replace(tzinfo=DE)
        stamp = stamp.astimezone(UTC)
        bid, ask = (Decimal(str(number(fields[k]["Value"], .00000001, 1000000))) for k in ("Bid", "Offer"))
        if ask < bid:
            return None, "Geld-Brief-Paar ungültig"
        if stamp > now:
            return None, "Quote-Zeit liegt in der Zukunft"
        if now-stamp > QUOTE_MAX_AGE:
            return None, "Letzter Emittentenquote älter als fünf Minuten"
        return dict(bid=float(bid), ask=float(ask), spread=float(ask-bid),
                    spread_pct=float(100*(ask-bid)/ask), observed=stamp.isoformat(), source=source), None
    except (KeyError, ValueError, TypeError):
        return None, "Preis oder Zeitstempel fehlt"


def indicator(fields, now):
    return quote_status(fields,now)[0]


def verified_product(row, attributes, symbol, side, today, now):
    fields = {item["Name"]: item for item in attributes}
    values = {key: item["Value"] for key, item in fields.items()}
    if (values["Isin"] != row["Isin"] or values["Code"] != row["Code"]
            or values["Type"] != side or values["ClassificationName"] != f"Standard-Optionsscheine ({side})"
            or values["AssetName"] != row["AssetName"] or values["Strike"] != row["Strike"]
            or fields["Strike"]["Suffix"].strip() != "USD" or fields["Ratio"]["Suffix"] != ":1"):
        return None
    valuation = date.fromisoformat(values["CalcDate"][:10])
    if valuation.isoformat() != row["CalcDate"][:10]:
        return None
    settlement = date.fromisoformat(values["SettlementDate"][:10])
    last = (date.fromisoformat(values["LastTradingDate"][:10]) if values.get("LastTradingDate")
            else last_trading_day(valuation))
    # The conservative cutoff excludes the last trading date itself, since the hour may vary.
    if not last or not today < last <= valuation <= settlement:
        return None
    product = validate_product(dict(isin=row["Isin"], wkn=row["Code"], issuer=ISSUER,
                        symbol=symbol, side=side, strike=values["Strike"], strike_currency="USD",
                        ratio=1/number(values["Ratio"], .00000001, 1000000), expiry=valuation.isoformat(),
                        currency=row["Currency"], last_trade=last.isoformat(), kind="classic",
                        url=SITE+"/product-details/"+row["Code"].lower()), today)
    quote, quote_issue=quote_status(fields,now)
    return dict(product, underlying=values["AssetName"], underlying_isin=row["AssetIsin"],
                exercise=valuation.isoformat(), payout_date=settlement.isoformat(),
                days=(valuation-today).days, last_trade_derived=not bool(values.get("LastTradingDate")),
                quote=quote, quote_issue=quote_issue)


def eligible_rows(raw, asset, side, low, high, earliest, latest, today):
    for row in raw["Products"]:
        if (row.get("AssetId") != asset[0] or row.get("AssetIsin") != asset[1]
                or row.get("ProductClassificationId") != CLASSIFICATIONS[side] or row.get("Type") != side
                or row.get("Status") != 1 or row.get("AssetCurrency") != "USD" or row.get("Currency") != "EUR"):
            continue
        strike = number(row["Strike"], .00000001, 1000000)
        valuation = date.fromisoformat(row["CalcDate"][:10])
        last = last_trading_day(valuation)
        if low <= strike <= high and earliest <= valuation <= latest and last and last > today:
            yield row


def search_catalog(data, clock=None, request=fetch):
    symbol, side = data.get("symbol"), data.get("side")
    if side not in CLASSIFICATIONS:
        raise ValueError("Richtung muss Call oder Put sein.")
    now = clock or datetime.now(UTC)
    today = now.astimezone(DE).date()
    result = dict(status="empty", issuer=ISSUER, results=[], retrieved_at=now.isoformat())
    if symbol not in ASSETS:
        return dict(result, status="unsupported")
    if data.get("currency") != "USD":
        return dict(result, status="currency")
    price = number(data["price"], .00000001, 1000000)
    minimum = int(number(data["min_days"], 1, 365))
    maximum = int(number(data["max_days"], minimum, 365))
    distance = number(data["distance"], 0, 100)
    band = price*distance/100
    low, high = price-band, price+band
    earliest, latest = today+timedelta(days=minimum), today+timedelta(days=maximum)
    result["filters"] = dict(price=price, currency="USD", min_days=minimum, max_days=maximum, distance=distance)
    asset = ASSETS[symbol]
    bucket = int(now.timestamp()) // 60
    params = dict(AssetId=asset[0], ProductClassificationId=CLASSIFICATIONS[side], PageSize=100,
                  StrikeFrom=round(low, 6), StrikeTo=round(high, 6),
                  CalcDateFrom=earliest.isoformat(), CalcDateTo=latest.isoformat())
    try:
        rows, seen, dates, found = [], set(), [], []
        for page in range(5):
            raw, stamp = request("ProductSearch/Search?"+urlencode(dict(params, PageNum=page)), bucket)
            if not isinstance(raw["Products"], list):
                raise ValueError("Ungültige Katalogantwort.")
            dates.append(stamp)
            for row in eligible_rows(raw, asset, side, low, high, earliest, latest, today):
                if row["Isin"] not in seen:
                    rows.append(row)
                    seen.add(row["Isin"])
            if 100*(page+1) >= int(raw["TotalCount"]):
                break
        rows.sort(key=lambda row: (abs(row["Strike"]-price), row["CalcDate"], row["Isin"]))
        with ThreadPoolExecutor(max_workers=5) as workers:
            def load(row):
                product_id = int(row["Id"])
                attrs, received = request(f"Products/AllProperties/{product_id}", bucket)
                if not isinstance(attrs, list):
                    raise ValueError("Ungültige Einzelproduktantwort.")
                try:
                    product = verified_product(row, attrs, symbol, side, today, clock or datetime.now(UTC))
                except (KeyError, ValueError, TypeError):
                    product = None
                return product, received

            # Check a bounded shortlist, with another batch if validation leaves fewer than three hits.
            for start in range(0, min(len(rows), 24), 8):
                for product, stamp in workers.map(load, rows[start:start+8]):
                    dates.append(stamp)
                    if product:
                        found.append(product)
                if len(found) >= 3:
                    break
    except (OSError, ValueError, TypeError, KeyError, OverflowError):
        return dict(result, status="unavailable")
    comparable = [p for p in found if p["quote"]]
    if comparable:
        latest_quote = max(p["quote"]["observed"] for p in comparable)
        anchor = datetime.fromisoformat(latest_quote)
        comparable = [p for p in comparable if anchor-datetime.fromisoformat(p["quote"]["observed"])
                      <= timedelta(minutes=2)]
    if len(comparable) >= 2:
        ranked_quotes = sorted(comparable, key=lambda p: (p["quote"]["spread_pct"], abs(p["strike"]-price), p["isin"]))
        found = ranked_quotes + [p for p in found if p not in comparable]
    for p in found[:3]:
        p["distance_pct"] = 100*abs(p["strike"]-price)/price
        p["ranked_by_spread"] = len(comparable) >= 2 and p in comparable
    return dict(result, status="ok" if found else "empty", results=found[:3],
                retrieved_at=max(dates).isoformat())
