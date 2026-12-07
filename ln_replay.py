"""Chronological LN Markets replay using observed candles and explicit fill assumptions."""

from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from math import floor, isfinite

from crypto_paper import positive, public_json
from engine import dt, iso
from lnmarkets import (FX_FEE, HOLD_HOURS, HOUR, PAPER_LEVERAGE, START_EUR, closed_candles, commission_btc,
                       entry_distance, entry_slippage_limit, funding_btc,
                       indicative_liquidation, inverse_pnl, public_market, swing_signal)

WINDOW = timedelta(days=10)
SPREAD_BPS = (2, 10)


def fx_candles():
    reply = public_json("https://api.kraken.com/0/public/OHLC?pair=XBTEUR&interval=60")
    rows = [value for key,value in reply["result"].items() if key!="last"]
    if reply["error"] or len(rows)!=1:
        raise ValueError("Historische BTC/EUR-Kurse fehlen.")
    return {datetime.fromtimestamp(row[0],timezone.utc):dict(open=positive(row[1]),close=positive(row[4]))
            for row in rows[0][:-1]}


def simulation(bars, fx, funding, start, end, spread_bps):
    if end<=start:
        raise ValueError("Leeres Replay-Fenster.")
    position=None
    balance=None
    benchmark=None
    first_fx=None
    trades=[]
    missed_entries=0
    open_issue=None
    starts={dt(bar["start"]):i for i,bar in enumerate(bars)}
    expected=[start+i*HOUR for i in range((end-start)//HOUR)]
    gaps=dict(candles=sum(t not in starts for t in expected), fx=sum(t not in fx for t in expected), funding=0)
    half=spread_bps/20000
    for t in expected:
        i=starts.get(t)
        if i is None:
            if position:
                open_issue="Stundenkerze fehlt bei offener Position."
                break
            continue
        bar=bars[i]
        end_at=t+HOUR
        if not position:
            signal=swing_signal(bars[max(0,i-49):i],t)
            if signal["action"]!="Einstieg prüfen":
                continue
            if t not in fx:
                missed_entries+=1
                continue
            sign=signal["sign"]
            price=bar["open"]*(1+sign*half)
            if not 0<=entry_distance(signal,price)<=entry_slippage_limit(signal):
                missed_entries+=1
                continue
            if balance is None:
                first_fx=fx[t]["open"]
                balance=START_EUR/(first_fx*(1+FX_FEE))
                benchmark=balance
            quantity=floor(balance*price*PAPER_LEVERAGE/2)
            if quantity<1:
                break
            position=dict(signal,entry=price,time=t,quantity=quantity,entry_fee=commission_btc(quantity,price),funding=0.,
                          liquidation=indicative_liquidation(price,sign,PAPER_LEVERAGE))
        if position:
            sign=position["sign"]
            quantity=position["quantity"]
            extreme=bar.get("low" if sign>0 else "high",bar["close"])*(1-sign*half)
            if sign*(extreme-position["liquidation"])<=0:
                open_issue="Modell-Liquidationsmarke berührt. Die historische Ausführung ist unbekannt."
                break
            if end_at.hour in (0,8,16):
                row=funding.get(end_at)
                if row is None:
                    gaps["funding"]+=1
                    open_issue="Funding-Abrechnung fehlt bei offener Position."
                    break
                rate=float(row["fundingRate"])
                if not isfinite(rate):
                    raise ValueError("Ungültiges historisches Funding.")
                position["funding"]+=funding_btc(quantity,sign,rate,positive(row["fixingPrice"]))
            price=bar["close"]*(1-sign*half)
            reason=("Stop" if sign*(price-position["stop"])<=0 else "Ziel" if sign*(price-position["target"])>=0
                    else "Zeitlimit" if end_at-position["time"]>=HOLD_HOURS*HOUR else None)
            if reason:
                if t not in fx:
                    open_issue="BTC/EUR-Kurs für den Ausstieg fehlt."
                    break
                net=(inverse_pnl(quantity,sign,position["entry"],price)+position["funding"]
                     -commission_btc(quantity,price)-position["entry_fee"])
                balance+=net
                end_eur=balance*fx[t]["close"]*(1-FX_FEE)
                trades.append(dict(opened=iso(position["time"]),closed=iso(end_at),direction=position["direction"],
                                   entry=position["entry"],exit=price,reason=reason,
                                   trade_btc=net,account_eur=end_eur,funding_btc=position["funding"]))
                position=None
    last=t if position else expected[-1]
    end_fx=fx.get(last)
    incomplete=bool(position) or (balance is not None and end_fx is None)
    if incomplete and not open_issue:
        open_issue="Position am Fensterende offen." if position else "BTC/EUR-Kurs am Fensterende fehlt."
    end_eur=(START_EUR if balance is None else balance*end_fx["close"]*(1-FX_FEE)) if not incomplete else None
    hold_eur=(benchmark*end_fx["close"]*(1-FX_FEE) if benchmark is not None and end_fx else None)
    return dict(start=iso(start),end=iso(end),spread_bps=spread_bps,gaps=gaps,missed_entries=missed_entries,
                open_issue=open_issue,trades=trades,net_eur=end_eur-START_EUR if end_eur is not None else None,
                btc_hold_net_eur=hold_eur-START_EUR if hold_eur is not None and not incomplete else None,
                first_fx=first_fx)


def replay():
    now=datetime.now(timezone.utc)
    end=now.replace(hour=0,minute=0,second=0,microsecond=0)
    start=end-2*WINDOW
    with ThreadPoolExecutor(max_workers=3) as pool:
        candles=pool.submit(public_market,"perp/candles",range="1h",limit=600,
                            **{"from":iso(start-49*HOUR),"to":iso(end)})
        settlements=pool.submit(public_market,"perp/funding-settlements",limit=1000,
                                **{"from":iso(start),"to":iso(end)})
        exchange=pool.submit(fx_candles)
        bars=closed_candles(candles.result()["data"],end)
        funding={dt(row["time"]):row for row in settlements.result()["data"]}
        fx=exchange.result()
    return dict(as_of=iso(now),windows=[simulation(bars,fx,funding,left,left+WINDOW,spread)
                for left in (start,start+WINDOW) for spread in SPREAD_BPS])
