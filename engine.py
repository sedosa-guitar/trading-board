from datetime import date, datetime, time, timedelta, timezone
from decimal import Decimal
from zoneinfo import ZoneInfo

UTC = timezone.utc
NY = ZoneInfo("America/New_York")
DE = ZoneInfo("Europe/Berlin")
BAR = timedelta(minutes=5)
SYMBOLS = {"AAPL": "Apple", "MSFT": "Microsoft", "NVDA": "NVIDIA"}
HOLIDAYS = {
    2026: set("01-01 01-19 02-16 04-03 05-25 06-19 07-03 09-07 11-26 12-25".split()),
    2027: set("01-01 01-18 02-15 03-26 05-31 06-18 07-05 09-06 11-25 12-24".split()),
}
EARLY = {2026: {"11-27", "12-24"}, 2027: {"11-26"}}
DEFAULTS = dict(opening=30, trend=6, pullback=.15, horizon=30, buffer=14,
                spread=10, quote_age=5, budget=500, buy_fee=0, sell_fee=0)
REPLAY_DAY = date(2026, 11, 23)
DELAY = None


def session(day):
    if day.year not in HOLIDAYS or day.weekday() >= 5 or day.isoformat()[5:] in HOLIDAYS[day.year]:
        return None
    close = 13 if day.isoformat()[5:] in EARLY[day.year] else 16
    return tuple(datetime.combine(day, t, NY).astimezone(UTC)
                 for t in (time(9, 30), time(close)))


def iso(stamp):
    return stamp.isoformat()


def dt(value):
    stamp = datetime.fromisoformat(value)
    if stamp.tzinfo is None:
        raise ValueError("Zeitstempel braucht eine Zeitzone.")
    return stamp.astimezone(UTC)


def candle(start, o, h, l, c, source, symbol, received):
    return dict(start=iso(start), end=iso(start + BAR), open=o, high=h, low=l,
                close=c, source=source, symbol=symbol, currency="USD",
                exchange_time=iso(start.astimezone(NY)), received=iso(received),
                interval_minutes=5, known_delay_minutes=DELAY)


def replay(symbol, day=REPLAY_DAY, variant=None):
    start, _ = session(day)
    offset = {"AAPL": 190, "MSFT": 420, "NVDA": 140}[symbol]
    direction = -1 if symbol == "NVDA" else 1
    moves = [0, .2, .1, .4, .3, .5, 1.1, 1.55, 1.9, 2.25, 2.55, 2.85,
             2.4, 2.95, 3.25, 3.1, 3.4, 3.6, 3.7, 3.85, 3.9, 4, 4.1, 4.2]
    if variant is not None:
        lag = (variant + list(SYMBOLS).index(symbol)) % 3
        moves = moves[:6] + [moves[5]] * lag + moves[6:24-lag]
        if (variant + list(SYMBOLS).index(symbol)) % 4 == 0:
            moves[8+lag:12+lag] = [.25, -.1, -.3, -.5]
    prices = [round(offset + direction * move, 2) for move in moves]
    for i, close in enumerate(prices):
        o = prices[max(0, i - 1)]
        t = start + i * BAR
        yield candle(t, o, round(max(o, close)+.08, 2), round(min(o, close)-.08, 2),
                     close, "Replay · synthetisch", symbol, t + BAR)


def rules(bars, settings):
    if not bars:
        return []
    first, last = session(dt(bars[0]["start"]).astimezone(NY).date())
    by_start = {dt(b["start"]): b for b in bars}
    count = int(settings["opening"]) // 5
    opening = [by_start.get(first + i * BAR) for i in range(count)]
    complete = all(opening)
    if complete:
        high = max(b["high"] for b in opening)
        low = min(b["low"] for b in opening)
    found = []
    seen = set()
    n = int(settings["trend"])
    for b in bars:
        t = dt(b["start"])
        p = by_start.get(t - BAR)
        if not p:
            continue
        earlier = [by_start.get(t - i * BAR) for i in range(n + 1, 1, -1)]
        for side, sign in (("Call", 1), ("Put", -1)):
            price = b["close"]
            if complete and t >= first + count * BAR:
                line = high if sign == 1 else low
                if sign * (p["close"] - line) <= 0 < sign * (price - line):
                    add_signal(found, seen, b, side, "Eröffnungsausbruch", line,
                               line, last, settings, f"5-Minuten-Schluss {price:.2f} USD {'über dem Hoch' if sign == 1 else 'unter dem Tief'} der ersten {settings['opening']:.0f} Minuten ({line:.2f} USD).")
            if not all(earlier):
                continue
            closes = [x["close"] for x in earlier]
            trend = all(sign * (y - x) > 0 for x, y in zip(closes, closes[1:]))
            pullback = sign * (closes[-1] - p["close"]) >= closes[-1] * settings["pullback"] / 100
            line = p["high"] if sign == 1 else p["low"]
            if trend and pullback and sign * (price - line) > 0:
                invalid = p["low"] if sign == 1 else p["high"]
                add_signal(found, seen, b, side, "Trendrücksetzer", line, invalid,
                           last, settings, f"{n} gerichtete Schlüsse von {closes[0]:.2f} auf {closes[-1]:.2f} USD. Rücksetzer auf {p['close']:.2f}, bestätigt durch Schluss {price:.2f} jenseits von {line:.2f} USD.")
    return found


def add_signal(found, seen, bar, side, rule, trigger, invalid, close, settings, reason):
    event = (side, rule)
    end = dt(bar["end"])
    horizon = end + timedelta(minutes=settings["horizon"])
    if event in seen or horizon > close:
        return
    seen.add(event)
    distance = max(abs(bar["close"] - invalid), bar["close"] * .005)
    target = round(bar["close"] + (distance if side == "Call" else -distance), 4)
    found.append(dict(id=f"{bar['symbol']}|{bar['end']}|{side}|{rule}|v1", symbol=bar["symbol"],
                      time=bar["end"], side=side, rule=rule, version="1", price=bar["close"],
                      trigger=trigger, invalid=invalid, target=target, horizon=iso(horizon),
                      reason=reason, source=bar["source"]))


def outcome(signal, bars, now):
    start, end = dt(signal["time"]), dt(signal["horizon"])
    later = {dt(b["end"]): b for b in bars if start < dt(b["end"]) <= end}
    t = start + BAR
    last = None
    while t <= min(now, end):
        b = later.get(t)
        if not b:
            return "Unbekannt · Datenlücke" if now >= end else "Ausgelöst · Datenlücke"
        if signal["side"] == "Call":
            hit, fail = b["high"] >= signal["target"], b["low"] <= signal["invalid"]
        else:
            hit, fail = b["low"] <= signal["target"], b["high"] >= signal["invalid"]
        if hit and fail:
            return "Uneindeutig"
        if fail:
            return "Invalidiert"
        if hit:
            return "Ziel erreicht"
        last = b
        t += BAR
    if now >= end and last:
        sign = 1 if signal["side"] == "Call" else -1
        move = 100 * sign * (last["close"] / signal["price"] - 1)
        return f"Abgelaufen · {move:+.2f} % in Signalrichtung"
    return "Ausgelöst"


def fresh(q, now, settings):
    return q and timedelta(0) <= now - dt(q["observed"]) <= timedelta(minutes=settings["quote_age"])


def costs(q, budget, buy_fee, sell_fee):
    bid, ask, budget, buy_fee, sell_fee = map(lambda v: Decimal(str(v)),
                                               (q["bid"], q["ask"], budget, buy_fee, sell_fee))
    units = max(0, int((budget - buy_fee) // ask))
    invested = units * ask + buy_fee if units else Decimal(0)
    proceeds = units * bid - sell_fee if units else Decimal(0)
    difference = proceeds - invested
    return dict(units=units, invested=float(invested), remainder=float(budget-invested),
                proceeds=float(proceeds), difference=float(difference),
                difference_percent=float(100*difference/invested) if invested else None,
                spread=float(100*(ask-bid)/ask))


def product_selection(signal, products, quotes, now, settings):
    today = now.astimezone(DE).date()
    end = dt(signal["horizon"]).astimezone(DE).date()
    matches, decisions = [], []
    for product in products:
        if product["symbol"] != signal["symbol"]:
            continue
        expiry = date.fromisoformat(product["expiry"])
        trade_until = date.fromisoformat(product["last_trade"] or product["expiry"])
        confirmation = product["confirmed"]
        q = quotes.get(product["isin"])
        age = (now - dt(q["observed"])).total_seconds() / 60 if q else None
        current = fresh(q, now, settings)
        spread = costs(q, 0, 0, 0)["spread"] if q else None
        reason = None
        if product["side"] != signal["side"]:
            reason = "Falsche Richtung"
        elif not confirmation or date.fromisoformat(confirmation) > today:
            reason = "TR-Bestätigung fehlt"
        elif trade_until <= max(today, end):
            reason = "Handelsende vor geplantem Ausstieg"
        elif expiry < end + timedelta(days=settings["buffer"]):
            reason = "Laufzeitpuffer unterschritten"
        elif current and spread > settings["spread"]:
            reason = "Frischer Spread über dem Limit"
        decisions.append(dict(isin=product["isin"], reason=reason, quote_age=age,
                              observed=q["observed"] if q else None, spread=spread,
                              confirmed=confirmation, expiry=product["expiry"], last_trade=product["last_trade"]))
        if reason is None:
            matches.append(dict(product, quote=q, fresh=bool(current), spread=spread,
                                quote_age=age, days=(expiry-today).days))
    comparable = len(matches) >= 2 and all(p["fresh"] for p in matches)
    if comparable:
        stamps = [dt(p["quote"]["observed"]) for p in matches]
        comparable = max(stamps) - min(stamps) <= timedelta(minutes=2)
    ordered = sorted(matches, key=lambda p: (p["spread"] if comparable else 0, -p["days"], p["isin"]))
    positions = {p["isin"]: i for i, p in enumerate(ordered, 1)}
    method = "Spread, dann Restlaufzeit" if comparable else "Restlaufzeit"
    for decision in decisions:
        position = positions.get(decision["isin"])
        decision["position"] = position
        if position:
            decision["reason"] = ("Ausgewählt" if position <= 3 else "Außerhalb der drei Plätze") + " · " + method
    for p in ordered[:3]:
        p["selection"] = (f"Platz {positions[p['isin']]} · Vergleichbarer beobachteter Spread, danach Restlaufzeit"
                          if comparable else f"Platz {positions[p['isin']]} · Sortierung nach Restlaufzeit")
    return ordered[:3], dict(method=method, decisions=decisions)


def candidates(signal, products, quotes, now, settings):
    return product_selection(signal, products, quotes, now, settings)[0]
