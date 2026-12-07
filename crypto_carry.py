"""Indicative spot/perpetual carry, using public books and prior funding."""

from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from math import floor, isfinite
from statistics import mean

from crypto_gap import START, FEE as SPOT_FEE, KRAKEN_FX_FEE as FX_FEE, convert, order_book
from crypto_paper import HOUR, info, positive

BASIS_STRESS = .005
WEEK_HOURS = 168
HL_SPOT_FEE = .0007
PERP_FEE = .00045
SPOT_TOKENS = {"BTC":"UBTC", "ETH":"UETH", "SOL":"USOL", "HYPE":"HYPE", "PURR":"PURR"}


def carry_estimate(spot, perpetual, rates, oracle, eur_book, spot_fee=SPOT_FEE, size_decimals=None):
    cash = convert(START/(1+FX_FEE), eur_book["asks"], True)
    allocation = cash / 2
    # Reserve enough USDC for entry and a 1x perpetual hedge.
    entry_mark = positive(perpetual["bids"][0][0])
    units = min(convert(allocation / (1 + spot_fee), spot["asks"], True),
                allocation / (entry_mark * (1 + PERP_FEE)))
    if size_decimals is not None:
        scale=10**size_decimals
        units=floor(units*scale)/scale
    if units<=0:
        raise ValueError("Size rounds below the supported trading increment")
    spent = convert(units, spot["asks"], False)
    returned = convert(units, spot["bids"], False)
    short_in = convert(units, perpetual["bids"], False)
    short_out = convert(units, perpetual["asks"], False)
    fees = spot_fee * (spent + returned) + PERP_FEE * (short_in + short_out)
    costs = spent - returned + short_out - short_in + fees
    funding_usdc = units * oracle * sum(rates)
    no_trade_eur = convert(cash, eur_book["bids"], False)*(1-FX_FEE)
    without_funding = convert(cash-costs, eur_book["bids"], False)*(1-FX_FEE)
    with_funding = convert(cash-costs+funding_usdc, eur_book["bids"], False)*(1-FX_FEE)
    stressed = convert(cash-costs+funding_usdc-units*oracle*BASIS_STRESS,eur_book["bids"],False)*(1-FX_FEE)
    costs_eur = START-without_funding
    funding_eur = with_funding-without_funding
    conversion = no_trade_eur/cash
    return dict(units=units, cost_eur=costs_eur, funding_eur=funding_eur,
                net_eur=funding_eur-costs_eur,
                stressed_eur=stressed-START, hours=len(rates),
                prefunded_net_eur=(funding_usdc-costs)*positive(eur_book["bids"][0][0]),
                prefunded_stressed_eur=(funding_usdc-costs-units*oracle*BASIS_STRESS)*positive(eur_book["bids"][0][0]),
                avg_hourly_pct=100*mean(rates),
                break_even_hourly_pct=100*costs_eur/(len(rates)*units*oracle*conversion))


def wrapped_spot_markets(meta):
    tokens={t["index"]:t["name"] for t in meta["tokens"]}
    aliases={token:coin for coin,token in SPOT_TOKENS.items()}
    return {aliases[base]:"PURR/USDC" if base=="PURR" else f"@{pair['index']}" for pair in meta["universe"]
            if (base:=tokens.get(pair["tokens"][0])) in aliases and tokens.get(pair["tokens"][1])=="USDC"}


def hyperliquid_levels(raw, symbol, now):
    if raw["coin"]!=symbol or not -10_000<=now-raw["time"]<=30_000:
        raise ValueError("Stale or mismatched Hyperliquid book")
    return {side:[(row["px"],row["sz"]) for row in book]
            for side,book in zip(("bids","asks"),raw["levels"])}


def funding_weeks(by_time, last):
    weeks=[]
    for offset in range(4):
        end=last-offset*WEEK_HOURS*HOUR
        start=end-(WEEK_HOURS-1)*HOUR
        rates=[by_time.get(t) for t in range(start,end+1,HOUR)]
        weeks.append((start,end,rates if all(r is not None and isfinite(r) for r in rates) else None))
    return weeks


def scan_carry():
    now = int(datetime.now(timezone.utc).timestamp()*1000)
    end = now//HOUR*HOUR
    markets = {"BTC":"XBTUSDC","ETH":"ETHUSDC","SOL":"SOLUSDC"}
    coins=tuple(SPOT_TOKENS)
    with ThreadPoolExecutor(max_workers=15) as pool:
        fx = pool.submit(order_book, "USDCEUR")
        meta = pool.submit(info,"metaAndAssetCtxs")
        spot_meta=pool.submit(info,"spotMeta")
        spot = {coin:pool.submit(order_book,market) for coin,market in markets.items()}
        perp = {coin:pool.submit(info,"l2Book",coin=coin) for coin in coins}
        boundaries=[end-offset*WEEK_HOURS*HOUR for offset in (8,6,4,2)]
        funding={coin:[pool.submit(info,"fundingHistory",coin=coin,startTime=start,endTime=finish)
                       for start,finish in zip(boundaries,[t-1 for t in boundaries[1:]]+[now])] for coin in coins}
        try:
            spot_schema=spot_meta.result()
            wrapped=wrapped_spot_markets(spot_schema)
            spot_size={token["name"]:token["szDecimals"] for token in spot_schema["tokens"]}
        except (OSError,ValueError,TypeError,KeyError,IndexError):
            wrapped={}
            spot_size={}
        hl_spot={coin:pool.submit(info,"l2Book",coin=symbol) for coin,symbol in wrapped.items()}
        universe, contexts = meta.result()
        oracle={item["name"]: context["oraclePx"] for item,context in zip(universe["universe"],contexts)}
        perp_size={item["name"]:item["szDecimals"] for item in universe["universe"]}
        fx_book=fx.result()
        rows=[]
        for coin in coins:
            try:
                levels=hyperliquid_levels(perp[coin].result(),coin,now)
                histories=[]
                for request in funding[coin]:
                    try:
                        histories.extend(request.result())
                    except (OSError,ValueError,TypeError):
                        continue
                by_time={round(r["time"]/HOUR)*HOUR:float(r["fundingRate"]) for r in histories
                         if r["coin"]==coin and abs(r["time"]-round(r["time"]/HOUR)*HOUR)<10_000}
                # Allow the most recent hourly publication to arrive with a short delay.
                last = end if end in by_time else end-HOUR
                rates=[by_time[t] for t in range(last-23*HOUR,last+1,HOUR)]
                if not all(map(isfinite,rates)):
                    raise ValueError("Invalid funding history")
                reference=positive(oracle[coin])
                weeks=funding_weeks(by_time,last)
                week_rates=weeks[0][2]
            except (OSError,ValueError,TypeError,KeyError,IndexError):
                rows.append(dict(coin=coin,net_eur=None))
                continue
            weekly=week_rates is not None
            row=dict(coin=coin,net_eur=None,same_venue=None)
            try:
                spot_book=spot[coin].result()
                row.update(carry_estimate(spot_book,levels,rates,reference,fx_book),
                           week=carry_estimate(spot_book,levels,week_rates,reference,fx_book) if weekly else None)
            except (OSError,ValueError,TypeError,KeyError,IndexError):
                pass
            try:
                same_book=hyperliquid_levels(hl_spot[coin].result(),wrapped[coin],now)
                precision=min(spot_size[SPOT_TOKENS[coin]],perp_size[coin])
                row["same_venue"]=dict(carry_estimate(same_book,levels,rates,reference,fx_book,HL_SPOT_FEE,precision),
                    week=carry_estimate(same_book,levels,week_rates,reference,fx_book,HL_SPOT_FEE,precision) if weekly else None,
                    token=SPOT_TOKENS[coin])
                row["same_venue"]["weeks"]=[]
                prior_weeks = funding_weeks(by_time, last-4*WEEK_HOURS*HOUR)
                for key, period in (("month", weeks), ("prior_month", prior_weeks), ("eight_weeks", weeks+prior_weeks)):
                    if any(history is None for _, _, history in period):
                        row["same_venue"][key] = None
                        continue
                    month_rates = [rate for _, _, history in reversed(period) for rate in history]
                    row["same_venue"][key] = carry_estimate(
                        same_book, levels, month_rates, reference, fx_book, HL_SPOT_FEE, precision
                    )
                for start,stop,history in weeks:
                    result=carry_estimate(same_book,levels,history,reference,fx_book,HL_SPOT_FEE,precision) if history else None
                    row["same_venue"]["weeks"].append(dict(start=datetime.fromtimestamp(start/1000,timezone.utc).isoformat(),
                        end=datetime.fromtimestamp(stop/1000,timezone.utc).isoformat(),result=result))
            except (OSError,ValueError,TypeError,KeyError,IndexError):
                pass
            rows.append(row)
    rows.sort(key=lambda row:((row.get("same_venue") or {}).get("week") or {}).get("net_eur",float("-inf")),reverse=True)
    return dict(as_of=datetime.now(timezone.utc).isoformat(),rows=rows,fx_fee_pct=100*FX_FEE,
                stress_pct=100*BASIS_STRESS)
