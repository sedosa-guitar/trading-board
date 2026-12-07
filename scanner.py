"""Deterministic, closed-candle intraday breakout scanner."""

from datetime import timedelta
from statistics import mean

from engine import BAR, NY, dt, iso, session
from decision import ENTRY_LIFETIME, POLICY_VERSION, describe, distance, entry_gate

UNIVERSE = {
    "AAPL": "Apple", "MSFT": "Microsoft", "NVDA": "Nvidia", "AMZN": "Amazon",
    "GOOGL": "Alphabet A", "META": "Meta", "AVGO": "Broadcom", "AMD": "AMD",
    "TSLA": "Tesla", "NFLX": "Netflix", "COST": "Costco", "QCOM": "Qualcomm",
    "ADBE": "Adobe", "INTC": "Intel", "MU": "Micron", "AMAT": "Applied Materials",
    "NBIS": "Nebius Group",
}
SWING_ADDITIONS = {
    "JPM": "JPMorgan Chase", "BAC": "Bank of America", "GS": "Goldman Sachs",
    "V": "Visa", "MA": "Mastercard", "XOM": "Exxon Mobil", "CVX": "Chevron",
    "COP": "ConocoPhillips", "SLB": "SLB", "UNH": "UnitedHealth",
    "JNJ": "Johnson & Johnson", "LLY": "Eli Lilly", "MRK": "Merck",
    "CAT": "Caterpillar", "DE": "Deere", "GE": "GE Aerospace", "HON": "Honeywell",
    "WMT": "Walmart", "PG": "Procter & Gamble", "KO": "Coca-Cola",
    "PEP": "PepsiCo", "MCD": "McDonald's", "HD": "Home Depot", "LOW": "Lowe's",
    "NEE": "NextEra Energy", "DUK": "Duke Energy", "SO": "Southern Company",
}
SWING_SECTORS = {
    symbol: sector for sector, symbols in {
        "Technologie": "AAPL MSFT NVDA AVGO AMD QCOM ADBE INTC MU AMAT NBIS",
        "Kommunikation": "GOOGL META NFLX",
        "Konsum": "AMZN TSLA COST WMT PG KO PEP MCD HD LOW",
        "Finanzen": "JPM BAC GS V MA",
        "Energie": "XOM CVX COP SLB",
        "Gesundheit": "UNH JNJ LLY MRK",
        "Industrie": "CAT DE GE HON",
        "Versorger": "NEE DUK SO",
    }.items() for symbol in symbols.split()
}
DEFAULT_SWING_UNIVERSE = [*UNIVERSE, *SWING_ADDITIONS]
UNIVERSE.update(SWING_ADDITIONS)
DEFAULT_UNIVERSE = list(UNIVERSE)[:12]
DEFAULTS = dict(opening=30, atr=5, trend=6, volume=1.2, require_volume=False,
                trigger_atr=.15, proximity_atr=1.5, stop_atr=.8,
                reward_r=1.5, entry_minutes=60, exit_minutes=45)
VERSION = "breakout-1"
OBSERVE, ENTRY, EXIT, EXPIRED = "Beobachten", "Einstieg bestätigt", "Ausstieg ausgelöst", "Verfallen"


def contiguous(bars):
    return all(dt(b["end"])-dt(a["end"]) == BAR for a,b in zip(bars,bars[1:]))


def indicators(history, cfg):
    sample = history[-cfg["atr"]-1:]
    trend = history[-cfg["trend"]-1:-1]
    if len(sample) != cfg["atr"]+1 or len(trend) != cfg["trend"]:
        return None
    atr = mean(max(b["high"]-b["low"], abs(b["high"]-a["close"]), abs(b["low"]-a["close"]))
               for a,b in zip(sample,sample[1:]))
    if atr <= 0:
        return None
    prior = history[-cfg["trend"]-1:-1]
    volumes = [bar.get("volume") for bar in prior]
    current = history[-1].get("volume")
    # Evaluation input consists of one feed and venue for this instrument.
    relative = current/mean(volumes) if current is not None and all(v is not None and v > 0 for v in volumes) else None
    return atr, mean(b["close"] for b in trend), relative


def scan_session(symbol, candles, asof, cfg=None, context=None):
    context = context or {}
    cfg = cfg or DEFAULTS
    bars = sorted((bar for bar in candles if dt(bar["end"]) <= asof), key=lambda b: b["end"])
    if not bars:
        return []
    bounds = session(dt(bars[0]["end"]).astimezone(NY).date())
    if not bounds:
        return []
    opening, close = bounds
    range_count = cfg["opening"] // 5
    window = bars[:range_count]
    if len(window) != range_count or dt(window[0]["start"]) != opening or not contiguous(window):
        return []
    start = opening + range_count*BAR
    expires = min(start+timedelta(minutes=cfg["entry_minutes"]), close)
    high, low = max(b["high"] for b in window), min(b["low"] for b in window)
    setups = {}
    for i, bar in enumerate(bars[range_count-1:], range_count-1):
        t, price = dt(bar["end"]), bar["close"]
        if i and t-dt(bars[i-1]["end"]) != BAR:
            for plan in setups.values():
                if plan["status"] == OBSERVE:
                    finish(plan, EXPIRED, t, None, "Datenlücke vor Einstieg")
                elif plan["status"] == ENTRY:
                    finish(plan, EXIT, t, None, "Mehrdeutig: Datenlücke nach Einstieg")
            break
        metrics = indicators(bars[:i+1], cfg)
        for side, sign, boundary in (("Call",1,high), ("Put",-1,low)):
            plan = setups.get(side)
            if plan and plan["status"] == ENTRY:
                update_exit(plan, bar, t, sign)
                review(plan,bar,context)
                continue
            if not metrics or (plan and plan["status"] != OBSERVE):
                continue
            atr, average, relative = metrics
            if plan is None:
                if t >= expires or abs(price-boundary) > cfg["proximity_atr"]*atr:
                    continue
                trigger = boundary + sign*cfg["trigger_atr"]*atr
                stop = boundary - sign*cfg["stop_atr"]*atr
                plan = dict(id=f"{VERSION}|{symbol}|{opening.date()}|{side}", symbol=symbol, side=side,
                            expectation="steigend" if sign==1 else "fallend", status=OBSERVE,
                            observed=iso(t), expires=iso(expires), trigger=trigger, line=boundary,
                            stop=stop, target=trigger+cfg["reward_r"]*(trigger-stop),
                            opening_high=high, opening_low=low, frame=5, currency=bar["currency"],
                            version=VERSION, entry=None, exit=None, parameters=cfg.copy(),
                            source=bar["source"], venue=bar.get("venue"), atr=atr,
                            policy=POLICY_VERSION, reviews=[], events=[dict(state=OBSERVE,time=iso(t),
                            reason="Aktienkurs in der Nähe der Eröffnungsspanne",price=price)])
                # Signed stop distance already orients the objective for puts.
                setups[side] = plan
            plan["checks"] = dict(price=price, trend=average, relative_volume=relative,
                                  trigger=sign*(price-plan["trigger"]) >= 0,
                                  trend_ok=sign*(price-average)>0,
                                  volume_ok=not cfg["require_volume"] or
                                  (relative is not None and relative >= cfg["volume"]))
            if t >= expires:
                finish(plan, EXPIRED, t, None, "Einstiegsfenster abgelaufen")
            elif sign*(price-plan["stop"]) <= 0:
                finish(plan, EXPIRED, t, price, "Invalidierung vor Einstieg")
            elif t > dt(plan["observed"]) and all(plan["checks"][k] for k in ("trigger","trend_ok","volume_ok")):
                plan["status"] = ENTRY
                plan["entry"] = dict(time=iso(t), price=price)
                plan["target"] = price+cfg["reward_r"]*(price-plan["stop"])
                plan["exit_deadline"] = iso(min(t+timedelta(minutes=cfg["exit_minutes"]),close))
                plan["at_boundary"] = distance(plan,plan["line"])
                plan["at_trigger"] = distance(plan,plan["trigger"])
                plan["at_signal"] = distance(plan,price)
                plan["events"].append(dict(state=ENTRY,time=iso(t),price=price,
                                            reason="5-Minuten-Schluss, Trend und konfigurierte Filter bestätigt"))
            review(plan,bar,context)
    for plan in setups.values():
        if plan["status"] == OBSERVE and asof >= expires:
            finish(plan, EXPIRED, expires, None, "Einstiegsfenster abgelaufen")
        if plan["status"] == ENTRY and asof >= dt(plan["exit_deadline"]) and dt(bars[-1]["end"]) < dt(plan["exit_deadline"]):
            # At a historical deadline a missing candle prevents a supportable exit price.
            if asof > dt(plan["exit_deadline"])+BAR:
                finish(plan, EXIT, dt(plan["exit_deadline"]), None, "Mehrdeutig: Kerze zum Zeitlimit fehlt")
        if plan["entry"] and not plan.get("closed_entry"):
            reason,permanent = entry_gate(plan,plan["reviews"][-1],asof)
            if permanent:
                close_entry(plan,min(dt(plan["expires"]),dt(plan["entry"]["time"])+ENTRY_LIFETIME),reason)
        plan["current"] = plan["reviews"][-1] if plan["reviews"] else None
        plan["events"].sort(key=lambda e:e["time"])
    return list(setups.values())


def close_entry(plan, stamp, reason):
    plan["closed_entry"] = dict(time=iso(stamp),reason=reason)
    plan["events"].append(dict(state="Einstiegsfenster geschlossen",**plan["closed_entry"]))


def review(plan,bar,context):
    previous = plan["reviews"][-1] if plan["reviews"] else None
    record = describe(plan,bar,context.get(bar["end"],{}),previous)
    if plan["entry"]:
        stamp=dt(bar["end"])
        reason,permanent=entry_gate(plan,record,stamp)
        if plan["status"]==EXIT and not plan.get("closed_entry"):
            reason,permanent="Position beendet: "+plan["exit"]["reason"],True
        if permanent and not plan.get("closed_entry"):
            close_entry(plan,stamp,reason)
        if not permanent and not plan.get("closed_entry") and reason!=(previous or {}).get("temporary_block"):
            if reason or (previous or {}).get("temporary_block"):
                plan["events"].append(dict(state="Einstieg vorübergehend gesperrt" if reason else "Einstiegsfilter wieder frei",
                                            time=bar["end"],reason=reason or "Markt und Branche zeigen keinen gemessenen Gegenwind"))
        record.update(temporary_block=reason if not permanent else None,
                      permanent_close=bool(plan.get("closed_entry")))
    plan["reviews"].append(record)


def finish(plan, state, stamp, price, reason, bar=None):
    plan["status"] = state
    plan["exit"] = dict(time=iso(stamp), price=price, reason=reason)
    if bar:
        plan["exit"]["evidence"]={k:bar[k] for k in ("start","end","open","high","low","close")}
    plan["events"].append(dict(state=state,**plan["exit"]))


def update_exit(plan, bar, stamp, sign):
    favorable, adverse = (bar["high"],bar["low"]) if sign==1 else (bar["low"],bar["high"])
    target = sign*(favorable-plan["target"]) >= 0
    stop = sign*(adverse-plan["stop"]) <= 0
    if sign*(bar["open"]-plan["stop"])<=0:
        finish(plan, EXIT, stamp, bar["open"], "Stop im Basiswert",bar)
    elif sign*(bar["open"]-plan["target"])>=0:
        finish(plan, EXIT, stamp, plan["target"], "Ziel im Basiswert",bar)
    elif target and stop:
        finish(plan, EXIT, stamp, None, "Mehrdeutig: Ziel und Stop in derselben Kerze",bar)
    elif stop:
        finish(plan, EXIT, stamp, plan["stop"], "Stop im Basiswert",bar)
    elif target:
        finish(plan, EXIT, stamp, plan["target"], "Ziel im Basiswert",bar)
    elif stamp >= dt(plan["exit_deadline"]):
        finish(plan, EXIT, stamp, bar["close"], "Zeitlimit",bar)


def score(plan, now):
    entry = plan["entry"]
    age = (now-dt(entry["time"] if entry else plan["observed"])).total_seconds()/60
    checks = plan["checks"]
    return (int(bool(plan.get("fresh_entry"))), plan["status"]==OBSERVE,
            sum(checks[key] for key in ("trend_ok","volume_ok","trigger")), -age)
