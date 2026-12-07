"""Fixed, point-in-time comparison policy for breakout-1 signals."""

from collections import defaultdict
from datetime import timedelta
from statistics import mean, median

from engine import BAR, NY, dt, iso, session

POLICY_VERSION = "chart-v1"
MIN_RR = 1.5
ENTRY_LIFETIME = timedelta(minutes=8)
MARKET = "QQQ"
SECTORS = (
    ("AAPL","MSFT","ADBE"),
    ("NVDA","AVGO","AMD","INTC","MU","AMAT","QCOM"),
    ("GOOGL","META","NFLX"),
    ("AMZN","TSLA"),
    ("JPM","BAC","GS"), ("V","MA"), ("XOM","CVX","COP","SLB"),
    ("JNJ","LLY","MRK"), ("CAT","DE","GE","HON"), ("COST","WMT"),
    ("PG","KO","PEP"), ("HD","LOW"), ("NEE","DUK","SO"),
)


def distance(plan, price):
    sign = 1 if plan["side"] == "Call" else -1
    reward = sign*(plan["target"]-price)
    risk = sign*(price-plan["stop"])
    return dict(chance=max(0.,reward), risk=max(0.,risk),
                ratio=max(0.,reward)/risk if risk>0 else None)


def peer_group(symbol):
    return next((tuple(peer for peer in group if peer!=symbol) for group in SECTORS if symbol in group),())


def comparisons(grouped, day, symbol, bars):
    """Index by close, using only matched bar ends and the past five prior sessions."""
    def index(items):
        bounds = session(day)
        start = items[0]["open"] if items and bounds and dt(items[0]["start"])==bounds[0] else None
        return {bar["end"]:100*(bar["close"]/start-1) for bar in items} if start else {}

    market = index(grouped.get((day,MARKET),[]))
    peers={name:index(grouped.get((day,name),[])) for name in peer_group(symbol)}
    prior=sorted(d for d,s in grouped if s==symbol and d<day)[-5:]
    by_time=defaultdict(list)
    if bars:
        signature=lambda bar:(bar.get("source"),bar.get("venue"))
        for past in prior:
            for bar in grouped[past,symbol]:
                if signature(bar)==signature(bars[0]) and bar.get("volume",0):
                    by_time[dt(bar["end"]).astimezone(NY).time()].append(bar["volume"])
    results={}
    for bar in bars:
        end=bar["end"]
        movements=[values[end] for values in peers.values() if end in values]
        vols=by_time[dt(end).astimezone(NY).time()]
        benchmark=median(vols) if len(vols)>=3 else None
        results[end]=dict(market=market.get(end), sector=mean(movements) if movements else None,
                          sector_count=len(movements),
                          sector_members=[name for name,values in peers.items() if end in values],
                          volume=bar.get("volume"), volume_ref=benchmark, volume_n=len(vols),
                          volume_ratio=bar["volume"]/benchmark if benchmark and bar.get("volume") is not None else None)
    return results


def describe(plan, bar, context, previous=None):
    price=bar["close"]
    sign=1 if plan["side"]=="Call" else -1
    record=dict(context, time=bar["end"], price=price, high=bar["high"],low=bar["low"],
                boundary_distance=sign*(price-plan["line"]), **distance(plan,price))
    record["change"]={key:record[key]-previous[key] if previous and previous.get(key) is not None
                      and record.get(key) is not None else None
                      for key in ("price","chance","risk","ratio","boundary_distance","market","sector","volume_ratio")}
    return record


def entry_gate(plan, record, at):
    if at>=min(dt(plan["expires"]),dt(plan["entry"]["time"])+ENTRY_LIFETIME):
        return "Zeitfenster für einen neuen Einstieg abgelaufen", True
    if record["boundary_distance"]<0:
        return "Aktienkurs hat die Ausbruchsmarke am Kerzenschluss wieder unterschritten" if plan["side"]=="Call" else "Aktienkurs hat die Ausbruchsmarke am Kerzenschluss wieder überschritten", True
    if record["ratio"] is None:
        return "Aktienkurs hat den Stop erreicht", True
    if record["ratio"]+1e-9<MIN_RR:
        threshold=f"{MIN_RR:.2f}".replace(".",",")
        return f"Verbleibende Chance/Risiko unter {threshold} zu 1", True
    sign=1 if plan["side"]=="Call" else -1
    opposing=[label for key,label in (("market","QQQ"),("sector","Branchenvergleich"))
              if record.get(key) is not None and sign*record[key]<0]
    if opposing:
        return "Gegenwind: "+", ".join(opposing), False
    return None,False


def trade_stats(rows):
    valued=[r for r in rows if r["return_pct"] is not None]
    changes=[r["return_pct"] for r in sorted(valued,key=lambda x:x["exit"]["time"])]
    wins=[x for x in changes if x>0]
    losses=[x for x in changes if x<0]
    total=peak=drawdown=0.
    for change in changes:
        total+=change
        peak=max(peak,total)
        drawdown=max(drawdown,peak-total)
    return dict(entries=len(rows), measured=len(changes), wins=len(wins), losses=len(losses),
                avg_win=mean(wins) if wins else None, avg_loss=mean(losses) if losses else None,
                expectancy=mean(changes) if changes else None, drawdown=drawdown)


def compare_variants(grouped, days, settings, scan, exit_for, news_archive=None):
    baseline=[]
    for (day,symbol),bars in sorted(grouped.items()):
        if day not in days or not bars or symbol==MARKET:
            continue
        context=comparisons(grouped,day,symbol,bars)
        baseline.extend((p,bars,context) for p in scan(symbol,bars,dt(bars[-1]["end"]),settings,context) if p["entry"])
    runs=[]
    for delay in (0,5):
        def simulate(plan,bars,context,chart,news=False):
            after=dt(plan["entry"]["time"])+timedelta(minutes=delay)
            sign=1 if plan["side"]=="Call" else -1
            history=plan["reviews"]
            skip_reason="Kein beobachtbarer Kurs im Zeitfenster"
            # Fill is the first bar opening at or after the decision boundary.
            for bar in bars:
                opened=dt(bar["start"])
                if opened<after or opened>=dt(plan["exit_deadline"]):
                    continue
                known=[r for r in history if dt(r["time"])<=opened]
                if not known or opened-dt(known[-1]["time"])>BAR:
                    break
                if plan["exit"] and dt(plan["exit"]["time"])<=opened:
                    skip_reason="Position wäre bereits beendet gewesen"
                    break
                if chart:
                    if any(r.get("permanent_close") for r in known):
                        skip_reason=(plan.get("closed_entry") or {}).get("reason") or "Einstiegsfenster geschlossen"
                        break
                    check=describe(plan,dict(bar,close=bar["open"],end=bar["start"]),
                                   context.get(known[-1]["time"],{}))
                    reason,permanent=entry_gate(plan,check,opened)
                    if permanent:
                        skip_reason=reason
                        break
                    if reason:
                        skip_reason=reason
                        continue
                if news:
                    relevant=[item for item in news_archive.get(plan["symbol"],[])
                              if item.get("first_seen") and item.get("published")
                              and max(dt(item["first_seen"]),dt(item["published"]))<=opened
                              and dt(item["published"])>=opened-timedelta(hours=4)
                              and dt(item["first_seen"])>=opened-timedelta(hours=4)]
                    if relevant:
                        skip_reason="Nachrichtenpause"
                        continue
                execution=bar["open"]
                if sign*(execution-plan["stop"])<=0 or sign*(plan["target"]-execution)<=0:
                    skip_reason="Eröffnung bereits außerhalb von Ziel und Stop"
                    break
                test=dict(plan,exit=None,events=[])
                expected=opened+BAR
                for following in (b for b in bars if dt(b["start"])>=opened):
                    end=dt(following["end"])
                    if end!=expected:
                        break
                    exit_for(test,following,end,sign)
                    if test["exit"]:
                        price=test["exit"]["price"]
                        return dict(id=plan["id"],fill=iso(opened),price=execution,exit=test["exit"],
                                    return_pct=100*sign*(price/execution-1) if price is not None else None)
                    expected+=BAR
                return dict(id=plan["id"],fill=iso(opened),price=execution,
                            exit=dict(time=iso(expected),price=None,reason="Ausstieg wegen Datenlücke unbekannt"),return_pct=None)
            return dict(id=plan["id"],skip_reason=skip_reason)

        anchor=[]
        policies=[("Ausbruch",False,False),("Fortlaufender Chart",True,False)]
        if news_archive is not None:
            policies.append(("Chart + Nachrichtenpause",True,True))
        for title,chart,news in policies:
            decisions=[simulate(plan,bars,context,chart,news) for plan,bars,context in baseline]
            skips=defaultdict(int)
            for record in decisions:
                if record.get("skip_reason"):
                    skips[record["skip_reason"]]+=1
            trades=[r for r in decisions if "fill" in r]
            reference=anchor if chart else []
            if not chart:
                anchor=trades
            used={r["id"] for r in trades}
            omitted=[r for r in reference if r["id"] not in used]
            runs.append(dict(variant=title,delay=delay,**trade_stats(trades),
                             omitted=len(omitted),omitted_stats=trade_stats(omitted),
                             missing_fills=len(baseline)-len(trades),skip_reasons=dict(skips)))
    return runs
