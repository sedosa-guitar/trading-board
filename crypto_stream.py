"""Optional best-bid/offer observation for Kraken triangle routes."""

import json
from datetime import datetime, timezone
from time import monotonic

from crypto_gap import evaluate, kraken_market_rules, triangle_routes
from crypto_paper import positive

SYMBOLS = {"EUR/USD":"EURUSD", "USDC/USD":"USDCUSD", "USDC/EUR":"USDCEUR",
           "BTC/EUR":"XBTEUR", "ETH/EUR":"ETHEUR", "ETH/BTC":"ETHXBT",
           "BTC/USDC":"XBTUSDC", "ETH/USDC":"ETHUSDC"}


def update_quotes(quotes, event, now):
    if event.get("channel")!="ticker":
        return False
    changed=False
    for row in event.get("data",[]):
        pair=SYMBOLS.get(row.get("symbol"))
        if pair is None:
            continue
        try:
            stamp=datetime.fromisoformat(row["timestamp"].replace("Z","+00:00"))
            bid,ask=positive(row["bid"]),positive(row["ask"])
            if not -.5 <= (now-stamp).total_seconds() <= 2 or bid>ask:
                raise ValueError("Stale or crossed book")
            book=dict(asks=[(ask,positive(row["ask_qty"]))],bids=[(bid,positive(row["bid_qty"]))])
        except (KeyError,ValueError,TypeError):
            quotes.pop(pair,None)
            continue
        if pair in quotes and quotes[pair][0]>stamp:
            continue
        quotes[pair]=(stamp,book)
        changed=True
    return changed


def fresh_books(quotes, now, required):
    if not all(pair in quotes for pair in required):
        return None
    stamps=[quotes[pair][0] for pair in required]
    if (now-min(stamps)).total_seconds()>2 or (max(stamps)-min(stamps)).total_seconds()>1:
        return None
    return {pair:quotes[pair][1] for pair in required}


def scan_stream(seconds=15):
    try:
        from websockets.sync.client import connect
        from websockets.exceptions import WebSocketException
    except ImportError as exc:
        raise ValueError("Für den Schnellscan fehlt das optionale Python-Paket websockets.") from exc
    try:
        return observe_stream(connect,seconds)
    except (OSError,WebSocketException) as exc:
        raise ValueError("Der Kraken-Schnellscan wurde durch einen Verbindungsfehler unterbrochen.") from exc


def observe_stream(connect, seconds):
    now=datetime.now(timezone.utc)
    rules=kraken_market_rules(int(now.timestamp())//3600)
    quotes={}
    distinct={}
    route_stats={}
    needed={label:tuple(pair for pair,_ in legs) for label,legs in triangle_routes()}
    samples=positive_samples=updates=0
    best=None
    with connect("wss://ws.kraken.com/v2",open_timeout=5,close_timeout=1,max_size=200_000) as stream:
        request=dict(method="subscribe",params=dict(channel="ticker",symbol=list(SYMBOLS),event_trigger="bbo",snapshot=True))
        stream.send(json.dumps(request))
        end=monotonic()+seconds
        while (remaining:=end-monotonic())>0:
            try:
                payload=json.loads(stream.recv(timeout=remaining))
            except TimeoutError:
                break
            if payload.get("method")=="subscribe" and payload.get("success") is False:
                raise ValueError("Kraken hat das öffentliche Ticker-Abonnement abgelehnt.")
            now=datetime.now(timezone.utc)
            if not update_quotes(quotes,payload,now):
                continue
            updates+=1
            eligible={}
            eligible_labels=set()
            for label,pairs in needed.items():
                books=fresh_books(quotes,now,pairs)
                if not books:
                    continue
                fingerprint=tuple((quotes[pair][0],books[pair]) for pair in pairs)
                if distinct.get(label)==fingerprint:
                    continue
                distinct[label]=fingerprint
                eligible.update(books)
                eligible_labels.add(label)
                route_stats.setdefault(label,dict(samples=0,positive=0,best=None))
            if not eligible:
                continue
            rows=[row for row in evaluate(eligible,rules) if row["delta_eur"] is not None
                  and row["route"] in eligible_labels]
            if not rows:
                continue
            for candidate in rows:
                samples+=1
                stats=route_stats[candidate["route"]]
                stats["samples"]+=1
                profit=int(candidate["delta_eur"]>0)
                stats["positive"]+=profit
                positive_samples+=profit
                if stats["best"] is None or candidate["delta_eur"]>stats["best"]:
                    stats["best"]=candidate["delta_eur"]
                if best is None or candidate["delta_eur"]>best["delta_eur"]:
                    best=dict(candidate,observed=now.isoformat())
    return dict(seconds=seconds,updates=updates,samples=samples,positive=positive_samples,best=best,route_stats=route_stats)
