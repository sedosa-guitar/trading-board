"""Public LN Markets data and BTC/USD inverse perpetual paper calculations."""

import json
from subprocess import CalledProcessError, TimeoutExpired, check_output
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from math import floor, isfinite
from statistics import mean
from threading import Lock
from urllib.parse import urlencode

from crypto_gap import FEE as FX_FEE, order_book
from crypto_paper import positive, public_json
from engine import dt, iso
from ln_context import market_context
from swing_local_ai import run_review

MARKET = {"instrument": "inverse_perp", "pair": "btc_usd"}
BASE = "https://api.lnmarkets.com/v3/"
HOUR = timedelta(hours=1)
QUOTE_TTL = timedelta(seconds=30)
FEE = .001
START_EUR = 100
HOLD_HOURS = 48
PAPER_LEVERAGE = 25


def public_market(path, **params):
    url = BASE + path + "?" + urlencode({**MARKET, **params})
    try:
        data = json.loads(check_output(["curl", "--fail", "--silent", "--max-time", "8",
                                       "--max-filesize", "2000000", url], timeout=10))
    except FileNotFoundError:
        data = public_json(url)
    except (CalledProcessError, TimeoutExpired) as error:
        raise OSError("Öffentliche LN-Markets-Daten konnten nicht abgerufen werden.") from error
    if any(data.get(key) != value for key, value in MARKET.items()):
        raise ValueError("LN Markets meldet einen anderen Kontrakt.")
    return data


def closed_candles(rows, now):
    bars = {}
    for row in rows:
        start = dt(row["time"])
        end = start + HOUR
        if start.minute or start.second or start.microsecond or end > now:
            continue
        prices = {field: positive(row[field]) for field in ("open", "high", "low", "close")}
        if not prices["low"] <= min(prices["open"], prices["close"]) <= max(
                prices["open"], prices["close"]) <= prices["high"]:
            raise ValueError("Unplausible LN-Markets-Kerze.")
        bar = dict(prices, start=iso(start), end=iso(end))
        if end in bars and bars[end] != bar:
            raise ValueError("Widersprüchliche LN-Markets-Kerzen.")
        bars[end] = bar
    return [bars[end] for end in sorted(bars)]


def execution_quote(ticker, quantity, now):
    stamp = dt(ticker["time"])
    if not -timedelta(seconds=2) <= now-stamp <= QUOTE_TTL:
        raise ValueError("LN-Markets-Quote ist veraltet.")
    if type(quantity) is not int or quantity < 1:
        raise ValueError("Kontraktgröße muss in ganzen USD vorliegen.")
    bucket = next((p for p in ticker["prices"] if p["minSize"] <= quantity < p["maxSize"]), None)
    if bucket is None:
        raise ValueError("Kein beobachteter Kauf- und Verkaufskurs für diese Größe.")
    bid, ask = positive(bucket["bidPrice"]), positive(bucket["askPrice"])
    funding = float(ticker["fundingRate"])
    funding_at = dt(ticker["fundingTime"])
    if ask < bid or not isfinite(funding) or not now < funding_at <= now+timedelta(hours=8, seconds=2):
        raise ValueError("Unplausible LN-Markets-Kurse oder Funding-Daten.")
    return dict(bid=bid, ask=ask, observed=iso(stamp), age_seconds=max(0,(now-stamp).total_seconds()),
                quantity=quantity, mark=positive(ticker["mark"]), funding_rate=funding,
                funding_at=iso(funding_at))


def inverse_pnl(quantity, sign, entry, exit_price):
    return sign*quantity*(1/entry-1/exit_price)


def funding_btc(quantity, sign, rate, fixing_price):
    return -sign*quantity*rate/fixing_price


def commission_btc(quantity, fill):
    return FEE*quantity/fill


def indicative_liquidation(entry, sign, leverage):
    denominator=1+sign/leverage
    return entry/denominator if denominator>0 else None


def entry_distance(signal, price):
    return signal["sign"]*(price-signal["trigger"])


def entry_slippage_limit(signal):
    return abs(signal["trigger"]-signal["stop"])/2


def swing_signal(bars, now):
    last_end = now.replace(minute=0, second=0, microsecond=0)
    if len(bars) < 49:
        return dict(action="Auslassen", reason="49 abgeschlossene Stundenkerzen erforderlich.")
    window = bars[-49:]
    if any(dt(bar["end"]) != last_end-(48-i)*HOUR for i,bar in enumerate(window)):
        return dict(action="Auslassen", reason="Lücke in den letzten 49 Stundenkerzen.")
    prior, last = window[:-1],window[-1]
    short_mean=mean(b["close"] for b in prior[-12:])
    long_mean=mean(b["close"] for b in prior)
    sign=(short_mean>long_mean)-(short_mean<long_mean)
    if not sign:
        return dict(action="Auslassen", reason="Kein eindeutiger Stundentrend.")
    trigger=(max(b["high"] for b in prior[-12:]) if sign>0 else min(b["low"] for b in prior[-12:]))
    atr=mean(max(bar["high"],prev["close"])-min(bar["low"],prev["close"])
             for prev,bar in zip(prior[-15:],prior[-14:]))
    if atr<=0 or trigger-sign*atr<=0 or trigger+sign*2*atr<=0:
        return dict(action="Auslassen", reason="Stundenspanne für Stop und Ziel unplausibel.")
    crossed=sign*(last["close"]-trigger)>=0
    late=sign*(last["close"]-trigger)>.5*atr
    direction="Long" if sign>0 else "Short"
    return dict(action="Auslassen" if late else "Einstieg prüfen" if crossed else direction+" beobachten",
                reason="Kerzenschluss zu weit vom Trigger" if late else
                       "Abgeschlossener Stundenkurs bestätigt den Ausbruch" if crossed else
                       "Auf einen Stunden-Kerzenschluss an oder jenseits der Marke warten",
                direction=direction, sign=sign, trigger=trigger, stop=trigger-sign*atr, target=trigger+sign*2*atr,
                short_mean=short_mean, long_mean=long_mean, close=last["close"], signal_at=last["end"],
                hold_hours=HOLD_HOURS, hold_reason="Maximal zwei 24-Stunden-Handelstage für den Stunden-Ausbruch.")


def market_snapshot(quantity=None, balance=None, include_candles=True):
    with ThreadPoolExecutor(max_workers=3) as pool:
        ticker=pool.submit(public_market,"perp/ticker")
        fx=pool.submit(order_book,"XBTEUR")
        candles=pool.submit(public_market,"perp/candles",range="1h",limit=50) if include_candles else None
        ticker,fx=ticker.result(),fx.result()
        rows=candles.result()["data"] if candles else []
    now=datetime.now(timezone.utc)
    btc_bid,btc_ask=(positive(fx[side][0][0]) for side in ("bids","asks"))
    if btc_ask<btc_bid:
        raise ValueError("BTC/EUR-Geld- und Briefkurs unplausibel.")
    reference=positive(ticker["mark"])
    # Allocate half the BTC collateral to isolated paper margin.
    if quantity is None:
        collateral=balance if balance is not None else START_EUR/(btc_ask*(1+FX_FEE))
        quantity=max(1,floor(collateral*reference*PAPER_LEVERAGE/2))
    bars=closed_candles(rows,now)
    quote=execution_quote(ticker,quantity,now)
    signal=swing_signal(bars,now)
    if signal["action"]=="Einstieg prüfen":
        price=quote["ask" if signal["sign"]>0 else "bid"]
        distance=entry_distance(signal,price)
        if distance<0:
            signal.update(action=signal["direction"]+" beobachten",
                          reason="Stundenschluss bestätigt, handelbarer Produktkurs wieder hinter der Einstiegsschwelle.")
        elif distance>entry_slippage_limit(signal):
            signal.update(action="Auslassen",reason="Handelbarer Produktkurs zu weit von der Einstiegsschwelle entfernt.")
    return dict(as_of=iso(now), market="LN Markets BTC/USD", quote=quote,
                bars=bars, signal=signal, fee_rate=FEE, fx_fee_rate=FX_FEE, leverage=PAPER_LEVERAGE,
                btc_eur=dict(bid=btc_bid,ask=btc_ask,source="Kraken"))


def settlement_rows(position, now):
    start=dt(position["quote"]["funding_at"])
    if start>now:
        return []
    try:
        received=public_market("perp/funding-settlements", **{"from":iso(start-timedelta(seconds=1)),
                                                             "to":iso(now), "limit":1000})
    except (OSError, KeyError, TypeError) as error:
        raise ValueError("Funding-Abrechnungen sind gerade nicht erreichbar. Die Paper-Position bleibt offen.") from error
    rows={dt(row["time"]):row for row in received["data"]}
    settlements=[]
    while start<=now:
        row=rows.get(start)
        if row is None or not isfinite(float(row["fundingRate"])):
            raise ValueError("Eine Funding-Abrechnung fehlt. Ausstieg bleibt offen.")
        price=positive(row["fixingPrice"])
        rate=float(row["fundingRate"])
        settlements.append(dict(time=iso(start),rate=rate,price=price,
                                btc=funding_btc(position["quantity"],position["sign"],rate,price)))
        start+=timedelta(hours=8)
    return settlements


class LnPaper:
    key = "lnmarkets-paper-v1"

    def __init__(self, board):
        self.board=board
        self.lock=Lock()

    def account(self, db):
        return self.board.get(db,self.key,dict(balance_btc=None, position=None, trades=[]))

    def view(self):
        with self.board.connect() as db:
            account=self.account(db)
            review=self.board.get(db,self.key+"-review",None)
        position=account["position"]
        snapshot=market_snapshot(quantity=position["quantity"] if position else None,
                                 balance=account["balance_btc"],include_candles=not position)
        snapshot.update(account=account, equity_eur=self.equity(account,snapshot))
        if position:
            price=snapshot["quote"]["bid" if position["sign"]>0 else "ask"]
            stop=position["signal"]["stop"]
            target=position["signal"]["target"]
            sign=position["sign"]
            liquidation=position.get("liquidation")
            reason=("Modell-Liquidationsmarke erreicht" if liquidation and sign*(price-liquidation)<=0
                    else "Stop erreicht" if sign*(price-stop)<=0 else "Ziel erreicht" if sign*(price-target)>=0
                    else "Zeitlimit erreicht" if dt(snapshot["as_of"])>=dt(position["deadline"]) else None)
            snapshot["signal"]=dict(position["signal"],action="Ausstieg prüfen" if reason else "Halten",
                                    reason=reason or "Stop, Ziel und Zeitlimit gelten weiter.")
        if review and review["setup"]==self.review_setup(snapshot):
            snapshot["review"]=review
        return snapshot

    @staticmethod
    def review_setup(snapshot):
        position=snapshot["account"]["position"]
        signal=snapshot["signal"]
        return [signal.get("signal_at"),signal["action"],position["opened"] if position else None]

    def review(self, request):
        snapshot=self.view()
        if not snapshot["signal"].get("sign") or request.get("setup")!=self.review_setup(snapshot):
            raise ValueError("Das LN-Markets-Setup hat sich geändert.")
        position=snapshot["account"]["position"]
        now=dt(snapshot["as_of"])
        deadline=dt(position["deadline"]) if position else now+timedelta(hours=HOLD_HOURS)
        context=market_context(now,max(now,deadline))
        assessment=run_review(dict(snapshot,frame="lnmarkets",context=context))
        if assessment.get("assessment")=="Eher dafür" and (
                not context["news"] or not all(context["sources"].values())):
            assessment["assessment"]="Gemischt"
        result=dict(assessment,setup=self.review_setup(snapshot),as_of=snapshot["as_of"],context=context)
        with self.board.connect() as db:
            self.board.put(db,self.key+"-review",result)
        return result

    @staticmethod
    def equity(account,snapshot):
        balance=account["balance_btc"]
        return START_EUR if balance is None else balance*snapshot["btc_eur"]["bid"]*(1-FX_FEE)

    def change(self, request):
        action=request.get("action")
        if action not in ("entry","exit","practice-long","practice-short"):
            raise ValueError("Paper-Einstieg oder -Ausstieg wählen.")
        with self.lock:
            snapshot=self.view()
            account=snapshot.pop("account")
            position=account["position"]
            if bool(position)!=(action=="exit"):
                raise ValueError("Paper-Position wurde bereits geändert.")
            if position and request.get("position_id")!=position["opened"]:
                raise ValueError("Die Paper-Position hat sich geändert.")
            now=dt(snapshot["as_of"])
            quote=snapshot["quote"]
            fx=snapshot["btc_eur"]
            balance=account["balance_btc"]
            signal=snapshot["signal"]
            if action!="exit":
                practice=action!="entry"
                if practice:
                    sign=1 if action=="practice-long" else -1
                else:
                    if signal["action"]!="Einstieg prüfen" or signal["signal_at"]!=request.get("signal_at"):
                        raise ValueError("Das Einstiegssignal ist inzwischen nicht mehr gültig.")
                    if any(t["signal"]["signal_at"]==signal["signal_at"] for t in account["trades"]):
                        raise ValueError("Dieses Signal wurde bereits für einen Paper-Trade verwendet.")
                    sign=signal["sign"]
                price=quote["ask" if sign>0 else "bid"]
                if practice:
                    signal=dict(action="Halten",reason="Manueller Übungstrade · ohne Scanner-Signal",
                                direction="Long" if sign>0 else "Short",sign=sign,signal_at=iso(now),
                                trigger=price,close=price,stop=price*(1-sign*.01),target=price*(1+sign*.02),
                                short_mean=None,long_mean=None,hold_hours=HOLD_HOURS,
                                hold_reason="Übungsvorgabe: Stop 1 %, Ziel 2 %, maximal 48 Stunden.")
                elif not 0<=entry_distance(signal,price)<=entry_slippage_limit(signal):
                    raise ValueError("Der beobachtete Produktkurs liegt außerhalb des Einstiegsbereichs.")
                if balance is None:
                    balance=START_EUR/(fx["ask"]*(1+FX_FEE))
                quantity=quote["quantity"]
                fee=commission_btc(quantity,price)
                margin=quantity/(price*PAPER_LEVERAGE)
                if balance<margin+fee:
                    raise ValueError("Virtuelles BTC-Guthaben reicht nicht für Margin und Gebühr.")
                account.update(balance_btc=balance-fee, position=dict(
                    opened=iso(now), deadline=iso(now+timedelta(hours=HOLD_HOURS)), quantity=quantity,sign=sign,
                    entry=price,entry_fee=fee,margin_btc=margin,leverage=PAPER_LEVERAGE,
                    liquidation=indicative_liquidation(price,sign,PAPER_LEVERAGE),
                    signal=signal,quote=quote,fx=fx,
                    review=None if practice else snapshot.get("review"),practice=practice,
                    before_eur=self.equity(account,snapshot), before_btc=balance))
            else:
                sign,quantity=position["sign"],position["quantity"]
                settlements=settlement_rows(position,now)
                price=quote["bid" if sign>0 else "ask"]
                gross=inverse_pnl(quantity,sign,position["entry"],price)
                exit_fee=commission_btc(quantity,price)
                funding=sum(s["btc"] for s in settlements)
                net=gross+funding-exit_fee-position["entry_fee"]
                isolated_floor=-position["margin_btc"]-position["entry_fee"]
                loss_adjustment=max(0.,isolated_floor-net)
                net+=loss_adjustment
                account["balance_btc"]=balance+gross+funding-exit_fee+loss_adjustment
                proceeds=account["balance_btc"]*fx["bid"]*(1-FX_FEE)
                trade=dict(position,closed=iso(now),exit=price,exit_fee=exit_fee,gross_btc=gross,
                           net_btc=net,net_eur=proceeds-position["before_eur"],funding=settlements,
                           isolated_loss_adjustment_btc=loss_adjustment,
                           exit_quote=quote,exit_fx=fx,reason=signal["reason"] if signal["action"]=="Ausstieg prüfen"
                           else "Manueller Paper-Ausstieg")
                account.update(position=None,trades=[trade,*account["trades"]][:100])
            with self.board.connect() as db:
                db.execute("BEGIN IMMEDIATE")
                self.board.put(db,self.key,account)
            snapshot.update(account=account,equity_eur=self.equity(account,snapshot))
            return snapshot
