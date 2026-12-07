"""Paper fills backed by observed bid/ask, never by movements in the underlying."""

from datetime import timedelta
from decimal import Decimal

from board import number
from engine import dt


def observation(data, now):
    observed=dt(data["observed"])
    if not timedelta(0)<=now-observed<=timedelta(minutes=5):
        raise ValueError("Quote muss innerhalb der letzten fünf Minuten beobachtet worden sein.")
    bid=number(data["bid"],.00000001,100000)
    ask=number(data["ask"],bid,100000)
    source=str(data["source"]).strip()
    if not 2<=len(source)<=100:
        raise ValueError("Quelle des tatsächlich gesehenen Quotes angeben.")
    return dict(observed=observed.isoformat(),received=now.isoformat(),bid=bid,ask=ask,source=source,currency="EUR")


def euro_pnl(entry, exit):
    count=Decimal(entry["units"])
    investment=count*Decimal(str(entry["ask"]))+Decimal(str(entry["fee"]))
    proceeds=count*Decimal(str(exit["bid"]))-Decimal(str(exit["fee"]))
    return float(proceeds-investment)
