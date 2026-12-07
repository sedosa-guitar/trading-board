"""Automatic BTC/ETH paper simulator. Only public, read-only market requests."""

import json
import math
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from statistics import mean, pstdev
from threading import Lock
from urllib.request import Request, urlopen

HOUR = 3_600_000
COINS = ("BTC", "ETH")
FEE = .0006
KEY = "crypto-paper-v1"


def public_json(url, payload=None):
    request = Request(url, data=json.dumps(payload).encode() if payload is not None else None,
                      headers={"Content-Type": "application/json", "User-Agent": "TradingBoard/1.0"})
    with urlopen(request, timeout=7) as response:
        return json.load(response)


def info(kind, **fields):
    return public_json("https://api.hyperliquid.xyz/info", dict(type=kind, **fields))


def eur_quote():
    raw = public_json("https://api.kraken.com/0/public/Ticker?pair=USDCEUR")
    if raw["error"] or len(raw["result"]) != 1:
        raise ValueError("USDC/EUR unavailable")
    quote = next(iter(raw["result"].values()))
    return dict(bid=positive(quote["b"][0]), ask=positive(quote["a"][0]))


def positive(value):
    value = float(value)
    if not math.isfinite(value) or value <= 0:
        raise ValueError("Invalid market value")
    return value


def market_snapshot(now, position):
    last = now // HOUR * HOUR
    with ThreadPoolExecutor(max_workers=5) as pool:
        fx = pool.submit(eur_quote)
        books = {c: pool.submit(info, "l2Book", coin=c) for c in COINS}
        candles = {c: pool.submit(info, "candleSnapshot", req=dict(
            coin=c, interval="1h", startTime=last-50*HOUR, endTime=now)) for c in COINS}
        levels = {}
        for coin, pending in books.items():
            raw = pending.result()
            if raw["coin"] != coin or not -10_000 <= now-raw["time"] <= 30_000:
                raise ValueError("Stale order book")
            levels[coin] = dict(time=raw["time"], bid=raw["levels"][0], ask=raw["levels"][1])
        if abs(levels["BTC"]["time"]-levels["ETH"]["time"]) > 10_000:
            raise ValueError("Books not synchronized")
        closes = {c: {bar["t"]: positive(bar["c"]) for bar in pending.result() if bar["T"] < now}
                  for c, pending in candles.items()}
        rates = {}
        if position:
            futures = {c: pool.submit(info, "fundingHistory", coin=c, startTime=position["opened"], endTime=now)
                       for c in COINS}
            rates = {c: pending.result() for c, pending in futures.items()}
        return dict(books=levels, closes=closes, fx=fx.result(), funding=rates)


def fill(levels, *, amount=None, units=None):
    remaining = amount if units is None else units
    quantity = value = 0.
    for level in levels:
        price, size = positive(level["px"]), positive(level["sz"])
        traded = min(size, remaining/price if units is None else remaining)
        quantity += traded
        value += traded*price
        remaining -= traded*price if units is None else traded
        if remaining <= 1e-8:
            return dict(units=quantity, price=value/quantity, value=value, fee=value*FEE)
    raise ValueError("Insufficient order-book liquidity for both legs")


def apply_snapshot(state, snapshot, now):
    last = now // HOUR * HOUR
    closes = snapshot["closes"]
    ratios = [math.log(closes["BTC"][t]/closes["ETH"][t]) for t in range(last-49*HOUR, last, HOUR)]
    deviation = pstdev(ratios[:-1])
    score = (ratios[-1]-mean(ratios[:-1]))/deviation if deviation > 1e-10 else 0.
    state.update(as_of=now, score=score, error=None)
    position = state.get("position")
    if position:
        funding = 0.
        fills = {}
        pnl = -sum(leg["fee"] for leg in position["legs"].values())
        for coin, leg in position["legs"].items():
            fills[coin] = close = fill(snapshot["books"][coin]["bid" if leg["sign"]>0 else "ask"],
                                      units=leg["units"])
            pnl += leg["sign"]*(close["value"]-leg["value"])-close["fee"]
            rates = snapshot["funding"][coin]
            required = range((position["opened"]//HOUR+1)*HOUR, last+1, HOUR)
            by_time = {row["time"]: float(row["fundingRate"]) for row in rates if row["coin"]==coin}
            for hour in required:
                rate = by_time[hour]
                if not math.isfinite(rate):
                    raise ValueError("Invalid funding rate")
                funding -= leg["sign"]*leg["units"]*closes[coin][hour-HOUR]*rate
        state["equity_eur"] = (state["cash"]+pnl+funding)*snapshot["fx"]["bid"]
        direction = position["legs"]["BTC"]["sign"]
        loss_limit=state["equity_eur"]<=90
        reason = ("Paper-Verlustgrenze erreicht." if loss_limit else "Stop" if direction*score <= -3.5 else "Zeitlimit" if now-position["opened"] >= 24*HOUR
                  else "Abstand normalisiert" if direction*score >= -.25 else None)
        if reason:
            state["cash"] += pnl+funding
            trade = dict(position, closed=now, exit=fills, reason=reason, funding=funding,
                         pnl=pnl+funding, pnl_eur=(pnl+funding)*snapshot["fx"]["bid"], exit_fx=snapshot["fx"]["bid"])
            state["trades"] = [trade, *state["trades"]][:100]
            state.update(position=None,last_entry_bar=last)
            if loss_limit:
                state.update(enabled=False,error=reason)
        return
    state["equity_eur"] = state["cash"]*snapshot["fx"]["bid"]
    if not state["enabled"] or state.get("last_entry_bar")==last or not 2 <= abs(score) < 3.5:
        return
    if state["equity_eur"] <= 90:
        state.update(enabled=False, error="Paper-Verlustgrenze erreicht.")
        return
    direction = -1 if score > 0 else 1
    legs = {}
    for coin, sign in zip(COINS, (direction,-direction)):
        legs[coin] = dict(fill(snapshot["books"][coin]["ask" if sign>0 else "bid"],amount=state["cash"]*.4),
                          sign=sign, quote_time=snapshot["books"][coin]["time"])
    state.update(position=dict(opened=now, legs=legs, score=score, entry_fx=snapshot["fx"]["bid"]),last_entry_bar=last)


class CryptoPaper:
    def __init__(self, board):
        self.board = board
        self.lock = Lock()

    def state(self):
        with self.board.connect() as db:
            return self.board.get(db,KEY,dict(enabled=False,equity_eur=100,position=None,trades=[]))

    def control(self, data):
        enabled = data.get("enabled")
        if type(enabled) is not bool:
            raise ValueError("Start oder Pause wählen.")
        existing=self.state()
        fx=eur_quote() if enabled and "cash" not in existing else None
        with self.board.connect() as db:
            db.execute("BEGIN IMMEDIATE")
            state = self.board.get(db,KEY,None)
            if state is None:
                if not enabled:
                    return existing
                state = dict(enabled=False,cash=100/fx["ask"],equity_eur=100,position=None,trades=[],error=None)
            if enabled and state["equity_eur"]<=90:
                raise ValueError("Paper-Verlustgrenze erreicht.")
            state["enabled"] = enabled
            self.board.put(db,KEY,state)
        return state

    def tick(self):
        if not self.lock.acquire(blocking=False):
            return
        try:
            state = self.state()
            if not (state["enabled"] or state["position"]):
                return
            now = int(datetime.now(timezone.utc).timestamp()*1000)
            try:
                snapshot = market_snapshot(now,state["position"])
                with self.board.connect() as db:
                    db.execute("BEGIN IMMEDIATE")
                    state = self.board.get(db,KEY,state)
                    apply_snapshot(state,snapshot,now)
                    self.board.put(db,KEY,state)
            except (OSError,ValueError,TypeError,KeyError,IndexError):
                with self.board.connect() as db:
                    db.execute("BEGIN IMMEDIATE")
                    state = self.board.get(db,KEY,state)
                    state["error"] = "Marktdaten fehlen oder sind veraltet. Keine neue simulierte Ausführung."
                    self.board.put(db,KEY,state)
        finally:
            self.lock.release()
