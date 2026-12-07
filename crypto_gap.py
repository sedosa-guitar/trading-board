"""Read-only, depth-aware spot price-gap check on Kraken."""

from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from decimal import Decimal, ROUND_DOWN
from functools import lru_cache
from threading import Lock
from time import monotonic

from crypto_paper import positive, public_json

# Published Kraken Pro entry-level taker tariffs, checked 2026-12-01.
FEE = .008
KRAKEN_FX_FEE = .002
KRAKEN_FX_MARKETS = frozenset(("USDCEUR","USDCUSD","EURUSD"))
EURO_UNWIND = {"BTC":("XBTEUR",False),"ETH":("ETHEUR",False),"USDC":("USDCEUR",False),"USD":("EURUSD",True)}
COINBASE_FEE = .006
START = 100.
KEY = "crypto-gap-v1"
TRIANGLES = (
    ("BTC", "ETH", "XBTEUR", "ETHEUR", "ETHXBT", True),
    ("BTC", "USDC", "XBTEUR", "USDCEUR", "XBTUSDC", False),
    ("ETH", "USDC", "ETHEUR", "USDCEUR", "ETHUSDC", False),
)
MARKETS = tuple(dict.fromkeys(pair for triangle in TRIANGLES for pair in triangle[2:5]))
MARKETS += ("EURUSD","USDCUSD")


def order_book(pair):
    reply = public_json(f"https://api.kraken.com/0/public/Depth?pair={pair}&count=20")
    if reply["error"] or len(reply["result"]) != 1:
        raise ValueError("Kraken order book unavailable")
    return next(iter(reply["result"].values()))


def coinbase_book(coin):
    raw=public_json(f"https://api.exchange.coinbase.com/products/{coin}-EUR/book?level=2")
    return {side:raw[side][:20] for side in ("asks","bids")}


@lru_cache(maxsize=2)
def kraken_market_rules(hour_bucket):
    raw=public_json("https://api.kraken.com/0/public/AssetPairs?pair="+",".join(MARKETS))
    if raw["error"]:
        raise ValueError("Kraken market rules unavailable")
    return {entry["altname"]:dict(min_units=positive(entry["ordermin"]), min_cost=positive(entry["costmin"]),
                                  decimals=int(entry["lot_decimals"]), status=entry["status"])
            for entry in raw["result"].values()}


def convert(amount, levels, buy):
    received = 0.
    for price, size, *_ in levels:
        price, size = positive(price), positive(size)
        used = min(amount, price*size if buy else size)
        received += used/price if buy else used*price
        amount -= used
        if amount <= 1e-10:
            return received
    raise ValueError("Insufficient order-book depth")


def spot_conversion(amount, levels, buy, rules=None):
    if rules is None:
        return convert(amount,levels,buy),0.
    if rules["status"]!="online":
        raise ValueError("Kraken market does not allow immediate orders")
    raw_units=convert(amount,levels,True) if buy else amount
    increment=Decimal(1).scaleb(-rules["decimals"])
    units=float(Decimal(str(raw_units)).quantize(increment,rounding=ROUND_DOWN))
    if units<rules["min_units"]:
        raise ValueError("Below Kraken minimum size")
    quote=convert(units,levels,False)
    if quote<rules["min_cost"]:
        raise ValueError("Below Kraken minimum order value")
    return (units,max(0.,amount-quote)) if buy else (quote,max(0.,amount-units))


def triangle_conversion(amount, pair, levels, buy, rules):
    rate=KRAKEN_FX_FEE if pair in KRAKEN_FX_MARKETS else FEE
    output,dust=spot_conversion(amount/(1+rate) if buy else amount,levels,buy,rules)
    return (output,dust*(1+rate)) if buy else (output*(1-rate),dust)


def triangle_routes():
    for first, second, entry, exit_, cross, buy_cross in TRIANGLES:
        yield f"EUR → {first} → {second} → EUR", ((entry,True),(cross,buy_cross),(exit_,False))
        yield f"EUR → {second} → {first} → EUR", ((exit_,True),(cross,not buy_cross),(entry,False))
    yield "EUR → USD → USDC → EUR", (("EURUSD",False),("USDCUSD",True),("USDCEUR",False))
    yield "EUR → USDC → USD → EUR", (("USDCEUR",True),("USDCUSD",False),("EURUSD",True))


def evaluate(books, market_rules=None):
    rows = []
    for label, route in triangle_routes():
        gross = net = START
        try:
            for pair, buy in route:
                levels = books[pair]["asks" if buy else "bids"]
                rules=market_rules[pair] if market_rules is not None else None
                gross,_=spot_conversion(gross,levels,buy,rules)
                net,_=triangle_conversion(net,pair,levels,buy,rules)
        except (ValueError, KeyError):
            rows.append(dict(route=label, gross_eur=None, net_eur=None, delta_eur=None))
        else:
            break_even=100*(1-(START/gross)**(1/3)) if gross>START else 0.
            rows.append(dict(route=label,gross_eur=gross,net_eur=net,delta_eur=net-START,
                             estimated_uniform_fee_pct=break_even))
    return rows


def unwind_triangle(pending, books, stamp, reason, market_rules):
    if pending["currency"]=="EUR":
        return dict(pending,status=reason,delta_eur=None)
    pair,buy=EURO_UNWIND[pending["currency"]]
    try:
        rules=market_rules[pair] if market_rules is not None else None
        amount,dust=triangle_conversion(pending["amount"],pair,books[pair]["asks" if buy else "bids"],buy,rules)
    except (ValueError,TypeError,KeyError):
        return dict(pending,status="Rücktausch wartet auf ein handelbares Orderbuch",abort_reason=reason,delta_eur=None)
    step=dict(pair=pair,from_currency=pending["currency"],input=pending["amount"],currency="EUR",output=amount,
              time=stamp,unspent=dust)
    return dict(pending,status="Abbruch mit Rücktausch",abort_reason=reason,amount=amount,currency="EUR",as_of=stamp,
                steps=[*pending["steps"],step],delta_eur=amount-START)


def triangle_step(pending, rows, books, observed, market_rules=None):
    stamp=observed.isoformat()
    if pending is None:
        alternatives=[row for row in rows if row["delta_eur"] is not None and row["delta_eur"]>0]
        if not alternatives:
            return None
        best=max(alternatives,key=lambda row:row["delta_eur"])
        pending=dict(route=best["route"],estimate_eur=best["delta_eur"],amount=START,
                     currency="EUR",steps=[],as_of=stamp)
    elapsed=(observed-datetime.fromisoformat(pending["as_of"])).total_seconds()
    if pending.get("abort_reason"):
        return unwind_triangle(pending,books,stamp,pending["abort_reason"],market_rules)
    if elapsed<0 or elapsed>30:
        return unwind_triangle(pending,books,stamp,"Zeitfenster für den nächsten Tausch abgelaufen",market_rules)
    index=len(pending["steps"])
    pair,buy=dict(triangle_routes())[pending["route"]][index]
    try:
        rules=market_rules[pair] if market_rules is not None else None
        amount,dust=triangle_conversion(pending["amount"],pair,books[pair]["asks" if buy else "bids"],buy,rules)
    except (ValueError,TypeError,KeyError):
        return unwind_triangle(pending,books,stamp,"Orderbuch für den nächsten Tausch reicht nicht aus",market_rules)
    currency=pending["route"].split(" → ")[index+1]
    step=dict(pair=pair,from_currency=pending["currency"],input=pending["amount"],currency=currency,output=amount,time=stamp,
              unspent=dust)
    return dict(pending,amount=amount,currency=currency,steps=[*pending["steps"],step],as_of=stamp,
                status="Runde abgeschlossen" if index==2 else "Zwischenbestand",
                delta_eur=amount-START if index==2 else None)


def compare_venues(kraken, coinbase):
    budget=START/2
    rows=[]
    for coin,pair in (("BTC","XBTEUR"),("ETH","ETHEUR")):
        for buyer,seller,buy,sell,buy_fee,sell_fee in (
                ("Kraken","Coinbase",kraken.get(pair),coinbase.get(coin),FEE,COINBASE_FEE),
                ("Coinbase","Kraken",coinbase.get(coin),kraken.get(pair),COINBASE_FEE,FEE)):
            row=dict(coin=coin,buy_at=buyer,sell_at=seller,budget_eur=budget,delta_eur=None)
            try:
                if buy and sell:
                    # Size both legs within their respective half of the paper allocation.
                    quantity=min(convert(budget/(1+buy_fee),buy["asks"],True),
                                 convert(budget,sell["bids"],True))
                    spent=convert(quantity,buy["asks"],False)
                    all_in=spent*(1+buy_fee)
                    gross=convert(quantity,sell["bids"],False)
                    proceeds=gross*(1-sell_fee)
                    row.update(units=quantity,budget_eur=all_in,inventory_eur=gross,proceeds_eur=proceeds,
                               delta_eur=proceeds-all_in,gross_gap_eur=gross-spent,
                               fees_eur=all_in-spent+gross-proceeds)
            except (KeyError,ValueError,TypeError):
                pass
            rows.append(row)
    return rows


def follow_up(candidate, books, cross, observed):
    delay=(observed-datetime.fromisoformat(candidate["as_of"])).total_seconds()
    result=dict(candidate, checked_at=observed.isoformat(), delay_s=delay, follow_up_eur=None)
    if not 0 < delay <= 30:
        return result
    coin=candidate["coin"]
    coinbase=candidate["sell_at"]=="Coinbase"
    book=cross.get(coin) if coinbase else books.get({"BTC":"XBTEUR","ETH":"ETHEUR"}[coin])
    if book:
        try:
            proceeds=convert(candidate["units"],book["bids"],False)*(1-(COINBASE_FEE if coinbase else FEE))
            result["follow_up_eur"]=proceeds-candidate["budget_eur"]
        except (KeyError,ValueError,TypeError):
            pass
    return result


def scan_gap(pending=None, triangle=None):
    try:
        rules=kraken_market_rules(int(datetime.now(timezone.utc).timestamp())//3600)
    except (OSError,ValueError,TypeError,KeyError):
        rules={}
    start = monotonic()
    def sampled(client,key):
        try:
            book=client(key)
            return book if monotonic()-start<=2 else None
        except (OSError,ValueError,TypeError,KeyError,IndexError):
            return None
    with ThreadPoolExecutor(max_workers=len(MARKETS)+2) as pool:
        tasks={p:pool.submit(sampled,order_book,p) for p in MARKETS}
        cross_tasks={c:pool.submit(sampled,coinbase_book,c) for c in ("BTC","ETH")}
        books={p:book for p,task in tasks.items() if (book:=task.result()) is not None}
        cross={p:book for p,task in cross_tasks.items() if (book:=task.result()) is not None}
    routes=evaluate(books,rules)
    cross_routes=compare_venues(books,cross)
    if not any(row["delta_eur"] is not None for row in [*routes,*cross_routes]) and not (triangle and books):
        raise ValueError("Kraken order books were not sampled within two seconds")
    observed=datetime.now(timezone.utc)
    return dict(as_of=observed.isoformat(),sample_ms=round((monotonic()-start)*1000),
                fee_pct=100*FEE,stable_fee_pct=100*KRAKEN_FX_FEE,coinbase_fee_pct=100*COINBASE_FEE,
                start_eur=START,routes=routes,cross_routes=cross_routes,
                follow_up=follow_up(pending,books,cross,observed) if pending else None,
                triangle_step=triangle_step(triangle,routes,books,observed,rules))


class GapMonitor:
    def __init__(self, board):
        self.board=board
        self.lock=Lock()

    def state(self):
        with self.board.connect() as db:
            return self.board.get(db,KEY,self.initial())

    @staticmethod
    def initial():
        return dict(enabled=False, sample=None, error=None, scans=0, positive=0, best=None)

    def control(self, data):
        if type(data.get("enabled")) is not bool:
            raise ValueError("Start oder Pause wählen.")
        with self.board.connect() as db:
            db.execute("BEGIN IMMEDIATE")
            state=self.board.get(db,KEY,self.initial())
            state["enabled"]=data["enabled"]
            if not state["enabled"]:
                state.pop("pending_cross",None)
            self.board.put(db,KEY,state)
        return state

    def tick(self):
        if not self.lock.acquire(blocking=False):
            return
        try:
            previous_state=self.state()
            if not previous_state["enabled"]:
                return
            sample=None
            try:
                sample=scan_gap(previous_state.get("pending_cross"),previous_state.get("triangle_pending"))
            except (OSError,ValueError,TypeError,KeyError,IndexError):
                pass
            with self.board.connect() as db:
                db.execute("BEGIN IMMEDIATE")
                state=self.board.get(db,KEY,self.initial())
                if not state["enabled"]:
                    return
                if sample is None:
                    state["error"]="Kraken-Orderbücher fehlen oder konnten nicht zeitnah abgefragt werden."
                else:
                    state.update(sample=sample,error=None,scans=state["scans"]+1)
                    state.setdefault("first_sample_at",sample["as_of"])
                    state["last_sample_at"]=sample["as_of"]
                    trial=sample.get("triangle_step")
                    if trial:
                        if trial["status"] in ("Zwischenbestand","Rücktausch wartet auf ein handelbares Orderbuch"):
                            state["triangle_pending"]=trial
                        else:
                            state.pop("triangle_pending",None)
                            state["triangle_checks"]=[trial,*state.get("triangle_checks",[])][:20]
                            outcome=trial["delta_eur"]
                            if outcome is None:
                                state["triangle_incomplete"]=state.get("triangle_incomplete",0)+1
                            elif trial.get("abort_reason"):
                                state["triangle_unwinds"]=state.get("triangle_unwinds",0)+1
                                state["triangle_unwind_eur"]=state.get("triangle_unwind_eur",0)+outcome
                            else:
                                state["triangle_completed"]=state.get("triangle_completed",0)+1
                                state["triangle_profitable"]=state.get("triangle_profitable",0)+int(outcome>0)
                                state["triangle_net_eur"]=state.get("triangle_net_eur",0)+outcome
                    result=sample.get("follow_up")
                    if result and state.get("pending_cross")==previous_state.get("pending_cross"):
                        state["cross_checks"]=[result,*state.get("cross_checks",[])][:20]
                        outcome=result["follow_up_eur"]
                        if outcome is not None:
                            state["cross_rechecked"]=state.get("cross_rechecked",0)+1
                            state["cross_still_positive"]=state.get("cross_still_positive",0)+int(outcome>0)
                    state.pop("pending_cross",None)
                    for field,prefix in (("routes",""),("cross_routes","cross_")):
                        values=[r for r in sample[field] if r["delta_eur"] is not None]
                        if not values:
                            continue
                        best=max(values,key=lambda r:r["delta_eur"])
                        state[prefix+"measured"]=state.get(prefix+"measured",0)+1
                        state[prefix+"positive"]=state.get(prefix+"positive",0)+int(best["delta_eur"]>0)
                        previous=state.get(prefix+"best")
                        if previous is None or best["delta_eur"]>previous["delta_eur"]:
                            state[prefix+"best"]=dict(best,as_of=sample["as_of"])
                        if prefix=="cross_" and best["delta_eur"]>0:
                            state["pending_cross"]=dict(best,as_of=sample["as_of"])
                        totals=state.setdefault(prefix+"route_stats",{})
                        for row in values:
                            key=row["route"] if field=="routes" else " · ".join((row["coin"],row["buy_at"],row["sell_at"]))
                            delta=row["delta_eur"]
                            stats=totals.setdefault(key,dict(samples=0,positive=0,best=delta))
                            stats.update(samples=stats["samples"]+1,positive=stats["positive"]+int(delta>0),
                                         best=max(stats["best"],delta))
                self.board.put(db,KEY,state)
        finally:
            self.lock.release()
