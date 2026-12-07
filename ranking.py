"""Point-in-time ranking and paired replay evaluation for underlying signals."""

from collections import defaultdict
from statistics import mean

from engine import BAR, NY, date, dt, outcome, replay, rules

RANK_VERSION = "1.0"
DEMO_DAYS = tuple(date(2026, 11, day) for day in (10, 11, 12, 13, 16, 17, 18, 19))


def priority(signal, at):
    age = max(0., (at - dt(signal["time"])).total_seconds() / 60)
    price = signal["price"]
    sign = 1 if signal["side"] == "Call" else -1
    confirmation = max(0., 100 * sign * (price - signal["trigger"]) / price)
    risk = 100 * abs(price - signal["invalid"]) / price
    recency_points = 40 * max(0., 1 - age / 30)
    confirmation_points = 35 * min(1., confirmation / .5)
    risk_points = 25 * max(0., 1 - risk / 1.)
    return dict(version=RANK_VERSION, age=age, confirmation=confirmation, risk=risk,
                recency_points=recency_points, confirmation_points=confirmation_points,
                risk_points=risk_points, score=round(recency_points+confirmation_points+risk_points, 6))


def recency_key(signal):
    return signal["time"], signal["id"]


def priority_key(signal, at):
    return priority(signal, at)["score"], *recency_key(signal)


def demo_history(symbols):
    return [bar for variant, day in enumerate(DEMO_DAYS) for symbol in symbols
            for bar in replay(symbol, day, variant)]


def compare_rankings(bars, settings):
    # Split sessions before building any decisions. The fixed rules are identical in both windows.
    by_day = defaultdict(lambda: defaultdict(list))
    for bar in bars:
        by_day[dt(bar["end"]).astimezone(NY).date()][bar["symbol"]].append(bar)
    days = sorted(by_day)
    boundary = len(days) // 2
    groups = (days[:boundary], days[boundary:]) if boundary else ([], [])
    return dict(sessions=len(days), windows=[
        summarize_window(group, by_day, settings) for group in groups
    ])


def summarize_window(days, by_day, settings):
    rows = dict(recency=[], priority=[])
    decisions = different = unresolved = 0
    for day in days:
        series = {symbol: sorted(bars, key=lambda b: b["end"]) for symbol, bars in by_day[day].items()}
        signals = [signal for bars in series.values() for signal in rules(bars, settings)]
        by_symbol = {symbol: {dt(b["end"]): b for b in bars} for symbol, bars in series.items()}
        # At each new trigger, compare both rankings on exactly the same observable active pool.
        for at in sorted({dt(s["time"]) for s in signals}):
            eligible = [s for s in signals if dt(s["time"]) <= at < dt(s["horizon"])
                        and at in by_symbol[s["symbol"]]
                        and outcome(s, series[s["symbol"]], at) == "Ausgelöst"]
            if len(eligible) < 2:
                continue
            decisions += 1
            newest = max(eligible, key=recency_key)
            ranked = max(eligible, key=lambda s: priority_key(s, at))
            different += newest["id"] != ranked["id"]
            pair = [forward_return(s, by_symbol[s["symbol"]], at, settings) for s in (newest, ranked)]
            if any(value is None for value in pair):
                unresolved += 1
                continue
            rows["recency"].append(pair[0])
            rows["priority"].append(pair[1])
    return dict(start=days[0].isoformat() if days else None, end=days[-1].isoformat() if days else None,
                sessions=len(days), decisions=decisions, different=different, unresolved=unresolved,
                measured=len(rows["priority"]), methods={
                    name: dict(mean=mean(values) if values else None, positive=sum(v > 0 for v in values))
                    for name, values in rows.items()
                })


def forward_return(signal, bars, at, settings):
    divisions = settings["horizon"] // int(BAR.total_seconds()/60)
    forward = [bars.get(at+i*BAR) for i in range(divisions+1)]
    if not all(forward):
        return None
    sign = 1 if signal["side"] == "Call" else -1
    return 100 * sign * (forward[-1]["close"] / forward[0]["close"] - 1)
