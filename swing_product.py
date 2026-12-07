"""EUR warrant scenario from an indicative midpoint and explicit USD/EUR assumption."""

from math import erf, exp, log, sqrt

from engine import NY, dt
from swing import following_sessions


def factor_holding_estimate(product, plan):
    """Illustrative equal daily moves, anchored to an observed bid."""
    days=plan.get("hold_days")
    factor=product.get("factor")
    current=(plan.get("current") or {}).get("price")
    target=plan.get("target")
    if not days or not factor or not current or not target or target<=0:
        return None
    sign=plan["sign"]
    bid=product["quote"]["bid"]
    break_even=product["break_even_bid"]
    required_daily=1+sign*((break_even/bid)**(1/days)-1)/factor
    target_daily=1+sign*factor*((target/current)**(1/days)-1)
    if required_daily<=0 or target_daily<=0:
        return None
    return dict(days=days,break_even_move_pct=100*(required_daily**days-1),
                target_pnl=(bid*target_daily**days-break_even)*product["units"])


def assess_leveraged(product, plan, closes, session_bars=()):
    kind=product["kind"]
    if kind=="knockout" and product.get("barrier") is not None and (closes or session_bars):
        sign=1 if product["side"]=="Call" else -1
        barrier=product["barrier"]
        price=session_bars[-1]["close"] if session_bars else closes[-1]
        touched=next((bar for bar in session_bars if sign*(bar["low" if sign>0 else "high"]-barrier)<=0),None)
        distance=100*sign*(price-barrier)/price
        stop=plan.get("stop") if plan else None
        status="Knock-out-Schwelle anhand der Produktbedingungen prüfen"
        if touched:
            status="Basiswert hat den eingetragenen Knockout-Preis im Tagesverlauf erreicht. Produktstatus in TR prüfen."
        elif distance<=0:
            status="Tageskurs hat die eingetragene Knock-out-Schwelle erreicht oder überschritten"
        elif stop is not None and sign*(stop-barrier)<=0:
            status="Knock-out-Schwelle liegt vor oder auf dem geplanten Aktien-Stop"
        return dict(status=status,distance=distance,close=price,
                    price_at=session_bars[-1]["end"] if session_bars else None,
                    touch_bar_end=touched["end"] if touched else None)
    if kind=="factor" and product.get("factor") is not None and len(closes)>=4:
        sign=1 if product["side"]=="Call" else -1
        value=1.
        for previous,current in zip(closes,closes[1:]):
            daily=1+sign*product["factor"]*(current/previous-1)
            if daily<=0:
                return dict(status="Vereinfachtes Faktormodell erreicht seine Gültigkeitsgrenze")
            value*=daily
        return dict(status="Historischer Tagespfad · Modell ohne Kosten und Anpassungsschwellen",
                    modeled_return=(value-1)*100,sessions=len(closes)-1)
    return dict(status="Knock-out-Schwelle oder Tageskurs fehlt" if kind=="knockout" else
                "Tagesfaktor oder ausreichender Tageskursverlauf fehlt")


def european(spot, strike, years, vol, call, rate):
    sign = 1 if call else -1
    if years <= 0 or vol <= 0:
        return max(0., sign*(spot-strike*exp(-rate*years)))
    deviation = vol*sqrt(years)
    d1 = (log(spot/strike)+(rate+vol*vol/2)*years)/deviation
    d2 = d1-deviation
    return sign*(spot*normal(sign*d1)-strike*exp(-rate*years)*normal(sign*d2))


def normal(z):
    return (1+erf(z/sqrt(2)))/2


def scenarios(plan, product, now, budget, buy_fee, sell_fee, fx=None):
    quote = product.get("quote")
    result = dict(status="Schein derzeit nicht ausreichend bewertbar", cases=[])
    if not quote or product.get("currency")!="EUR" or product.get("strike_currency")!="USD":
        return result
    from datetime import date, timedelta
    if not timedelta(0)<=now-dt(quote["observed"])<=timedelta(minutes=5):
        return result
    units = max(0,int((budget-buy_fee)/quote["ask"]))
    spread = quote["ask"]-quote["bid"]
    result.update(units=units, immediate_cost=round(units*spread+buy_fee+sell_fee,2) if units else None)
    if not units or not fx or not plan.get("price_at") or now-dt(plan["price_at"])>timedelta(minutes=8):
        return result
    today=now.astimezone(NY).date()
    duration=plan.get("hold_days",5)
    start=date.fromisoformat(plan["day"]) if plan.get("end") and plan.get("day") else today
    horizons=following_sessions(start,duration)
    expiry_day = date.fromisoformat(product["expiry"])
    if (len(horizons)!=duration or (plan.get("end") and plan["end"]!=horizons[-1].isoformat())
            or horizons[-1]<=today or expiry_day<=horizons[-1] or not product.get("last_trade")
            or date.fromisoformat(product["last_trade"])<=horizons[-1]):
        return result
    price = plan["current"]["price"]
    conversion = product["ratio"]/fx
    years = (expiry_day-now.astimezone(NY).date()).days/365
    strike, call = product["strike"],plan["sign"]>0
    rate = .03
    midpoint = (quote["bid"]+quote["ask"])/2
    low, high = .0001, 3.
    if not european(price,strike,years,low,call,rate)*conversion < midpoint < european(price,strike,years,high,call,rate)*conversion:
        return result
    for _ in range(45):
        guess = (low+high)/2
        if european(price,strike,years,guess,call,rate)*conversion < midpoint:
            low=guess
        else:
            high=guess
    vol=(low+high)/2
    for hold in sorted({min(3,duration),duration}):
        exit_day = horizons[hold-1]
        days = (expiry_day-exit_day).days/365
        for label,spot in (("Richtung wie erwartet",plan["target"]),("Seitwärts",price),
                           ("Kurslücke gegen die Position",max(.01,plan["stop"]-plan["sign"]*plan["atr"]))):
            for shock in (False, True):
                after=max(.01,vol-.10) if shock else vol
                estimated_bid=max(0.,european(spot,strike,days,after,call,rate)*conversion-spread/2)
                pnl=(estimated_bid-quote["ask"])*units-buy_fee-sell_fee
                result["cases"].append(dict(days=hold, exit_day=exit_day.isoformat(), scenario=label, spot=spot, down_vol=shock,
                                            bid=estimated_bid, pnl=pnl))
    return dict(result,status="Modellschätzung", implied_vol=vol, fx=fx,
                model="Europäische Black-Scholes-Schätzung, kein Dividendenabzug, 3 % USD-Zins, konstanter USD/EUR-Kurs und halber aktueller Spread am Ausstieg; IV-Schock minus 10 Prozentpunkte.",
                little_headroom=any(row["pnl"] <= result["immediate_cost"] for row in result["cases"]
                                    if row["scenario"]=="Richtung wie erwartet"))
