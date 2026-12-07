"""Calendar context for the US signal and the separate TR execution window."""

from datetime import datetime, time, timedelta

from engine import BAR, DE, HOLIDAYS, NY, iso, session

TR_HOURS_SOURCE = "https://support.traderepublic.com/de-de/756-Warum-aktualisieren-sich-meine-Kurse-nicht"
TR_CALENDAR_SOURCE = "https://support.traderepublic.com/de-de/576"
FRANKFURT_SOURCE = "https://www.cashmarket.deutsche-boerse.com/cash-de/Handelskalender-und-zeiten-4302078"
US_SOURCE = "https://www.nasdaq.com/market-activity/stock-market-holiday-schedule"

FRANKFURT_CLOSED = {
    2026: frozenset("01-01 04-03 04-06 05-01 12-24 12-25 12-31".split()),
    2027: frozenset("01-01 03-26 03-29 12-24 12-31".split()),
}

def extended_session(start):
    local=start.astimezone(NY)
    bounds=session(local.date())
    if not bounds or (start-bounds[0]) % BAR:
        return None
    if local.hour>=4 and start+BAR<=bounds[0]:
        return "premarket"
    if bounds[1]<=start and local.hour<20:
        return "postmarket"
    return None


def us_session_status(now):
    today = now.astimezone(NY).date()
    if today.year not in HOLIDAYS:
        return dict(status="unknown", source=US_SOURCE)
    regular = session(today)
    next_open = None
    for offset in range(8):
        candidate = session(today+timedelta(days=offset))
        if candidate and candidate[0]>now:
            next_open=iso(candidate[0])
            break
    if not regular:
        return dict(status="closed", next_open=next_open, source=US_SOURCE)
    start, end = regular
    premarket = datetime.combine(today,time(4),NY)
    status = ("regular" if start<=now<end else "premarket" if premarket<=now<start else
              "before" if now<start else "after")
    return dict(status=status, opens=iso(start), closes=iso(end), next_open=next_open,
                shortened=end.astimezone(NY).hour<16, source=US_SOURCE)


def tr_derivative_status(now):
    local = now.astimezone(DE)
    day = local.date()
    start = datetime.combine(day,time(8),DE)
    end = datetime.combine(day,time(22),DE)
    closed = FRANKFURT_CLOSED.get(day.year)
    weekend = day.weekday()>=5
    frankfurt_closed = closed is not None and day.isoformat()[5:] in closed
    special = day.month==12 and day.day==30
    status = ("closed" if weekend or not start<=now<end else
              "check_issuer" if closed is None or frankfurt_closed or special else "scheduled")
    hsbc = ("closed" if weekend or frankfurt_closed else "check_issuer" if special or closed is None else status)
    return dict(status=status, hsbc_status=hsbc, opens=iso(start), closes=iso(end),
                frankfurt_closed=frankfurt_closed, special_hours=special,
                source=TR_HOURS_SOURCE, hsbc_source=TR_CALENDAR_SOURCE, frankfurt_source=FRANKFURT_SOURCE)
