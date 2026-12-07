"""Public-data comparison of equal-sized, opposing perp positions."""

from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from decimal import Decimal
from math import isfinite, lcm
from urllib.parse import urlencode

from crypto_carry import FX_FEE, PERP_FEE, hyperliquid_levels
from crypto_gap import START, convert, order_book
from crypto_paper import HOUR, info, public_json

DYDX_FEE = .0005
COINS = ("BTC", "ETH", "SOL")
INDEXER = "https://indexer.dydx.trade/v4/"


def common_size(size, hl_step, dydx_step):
    # Both exchanges must accept the same number of underlying units.
    steps = [Decimal(str(hl_step)), Decimal(str(dydx_step))]
    scale = 10 ** max(0, *(-v.as_tuple().exponent for v in steps))
    increment = Decimal(lcm(*(int(v*scale) for v in steps))) / scale
    return float((Decimal(str(size))//increment)*increment)


def funding_pair(coin, hl, dydx, funding_spread, fx, hl_step, dydx_step):
    cash = convert(START/(1+FX_FEE), fx["asks"], True)
    allocation = cash/2
    rows=[]
    for short_hl in (True,False):
        long, short = (dydx,hl) if short_hl else (hl,dydx)
        long_fee,short_fee = (DYDX_FEE,PERP_FEE) if short_hl else (PERP_FEE,DYDX_FEE)
        units=common_size(min(convert(allocation/(1+long_fee),long["asks"],True),
                             convert(allocation/(1+short_fee),short["bids"],True)),hl_step,dydx_step)
        if units<=0:
            raise ValueError("Position size below supported increments")
        long_open=convert(units,long["asks"],False)
        long_close=convert(units,long["bids"],False)
        short_open=convert(units,short["bids"],False)
        short_close=convert(units,short["asks"],False)
        fees=long_fee*(long_open+long_close)+short_fee*(short_open+short_close)
        costs=long_open-long_close+short_close-short_open+fees
        funding=units*funding_spread*(1 if short_hl else -1)
        cash_after_funding=cash+funding-costs
        net_eur=convert(cash_after_funding,fx["bids"],False)*(1-FX_FEE)-START
        eur_rate=float(fx["bids"][0][0])
        # A positive basis means the short venue is more expensive at entry.
        basis=((short_open+short_close)-(long_open+long_close))/(2*units)
        improvement=basis*units*(1+short_fee)
        convergence_eur=convert(cash_after_funding+improvement,fx["bids"],False)*(1-FX_FEE)-START
        target_usdc=convert(START/(1-FX_FEE),fx["bids"],True)
        required_improvement=max(0.,(target_usdc-cash_after_funding)/(units*(1+short_fee)))
        rows.append(dict(coin=coin,short_at="Hyperliquid" if short_hl else "dYdX",
                         long_at="dYdX" if short_hl else "Hyperliquid", units=units,
                         funding_eur=funding*eur_rate,trade_cost_eur=costs*eur_rate,
                         prefunded_net_eur=(funding-costs)*eur_rate, net_eur=net_eur,
                         basis_usdc=basis, convergence_eur=convergence_eur,
                         required_improvement_usdc=required_improvement))
    return rows


def funding_difference(hl, dydx, end, hours=24):
    left={round(row["time"]/HOUR)*HOUR:float(row["fundingRate"]) for row in hl}
    right={}
    for row in dydx:
        stamp=int(datetime.fromisoformat(row["effectiveAt"].replace("Z","+00:00")).timestamp()*1000)
        right[round(stamp/HOUR)*HOUR]=(float(row["rate"]),float(row["price"]))
    last=end if end in left and end in right else end-HOUR
    stamps=range(last-(hours-1)*HOUR,last+1,HOUR)
    rates=[(left[t],*right[t]) for t in stamps]
    if not all(isfinite(x) for row in rates for x in row) or any(row[2]<=0 for row in rates):
        raise ValueError("Invalid funding rates")
    return sum((a-b)*price for a,b,price in rates)


def dydx_funding_history(ticker):
    url=INDEXER+f"historicalFunding/{ticker}?"
    latest=public_json(url+"limit=100")["historicalFunding"]
    if not latest:
        raise ValueError("Missing dYdX funding history")
    oldest=min(latest,key=lambda row:int(row["effectiveAtHeight"]))
    cursor=int(oldest["effectiveAtHeight"])-1
    earlier=public_json(url+urlencode(dict(limit=100,effectiveBeforeOrAtHeight=cursor)))["historicalFunding"]
    if any(int(row["effectiveAtHeight"])>cursor for row in earlier):
        raise ValueError("dYdX pagination did not advance")
    return latest+earlier


def scan_funding_gap():
    now=int(datetime.now(timezone.utc).timestamp()*1000)
    end=now//HOUR*HOUR
    with ThreadPoolExecutor(max_workers=15) as pool:
        fx=pool.submit(order_book,"USDCEUR")
        hl_meta=pool.submit(info,"meta")
        dydx_meta=pool.submit(public_json,INDEXER+"perpetualMarkets")
        requests={}
        for coin in COINS:
            ticker=coin+"-USD"
            requests[coin]=(pool.submit(info,"l2Book",coin=coin),
                pool.submit(public_json,INDEXER+f"orderbooks/perpetualMarket/{ticker}"),
                pool.submit(info,"fundingHistory",coin=coin,startTime=end-168*HOUR,endTime=now),
                pool.submit(dydx_funding_history,ticker))
        hl_steps={r["name"]:10**-r["szDecimals"] for r in hl_meta.result()["universe"]}
        markets=dydx_meta.result()["markets"]
        eur_book=fx.result()
        rows=[]
        for coin,(hl_book,dydx_book,hl_funding,dydx_funding) in requests.items():
            try:
                market=markets[coin+"-USD"]
                if market["status"]!="ACTIVE":
                    raise ValueError("Inactive market")
                raw=dydx_book.result()
                dydx={side:[(x["price"],x["size"]) for x in raw[side][:20]] for side in ("asks","bids")}
                hl=hyperliquid_levels(hl_book.result(),coin,now)
                observed_hl,observed_dydx=hl_funding.result(),dydx_funding.result()
                difference=funding_difference(observed_hl,observed_dydx,end)
                legs=funding_pair(coin,hl,dydx,difference,eur_book,hl_steps[coin],market["stepSize"])
                try:
                    week_difference=funding_difference(observed_hl,observed_dydx,end,168)
                    week=funding_pair(coin,hl,dydx,week_difference,eur_book,hl_steps[coin],market["stepSize"])
                except (KeyError,ValueError):
                    week=[None,None]
                rows.extend(dict(row,week=comparison) for row,comparison in zip(legs,week))
            except (OSError,ValueError,TypeError,KeyError,IndexError):
                rows.append(dict(coin=coin,net_eur=None))
    return dict(as_of=datetime.now(timezone.utc).isoformat(),rows=rows)
