"""Experimental swing rules shared by daily review and chronological replay."""

from datetime import date, timedelta
import re
from statistics import mean, median

from decision import MARKET, peer_group
from engine import BAR, NY, dt, iso, session

POLICY = "swing-v1"
LOOKBACK = 21


def following_sessions(day, count):
    horizon = []
    while len(horizon) < count:
        day += timedelta(days=1)
        if day.year > 2027:
            break
        if session(day):
            horizon.append(day)
    return horizon


def latest_completed_session(now):
    today = now.astimezone(NY).date()
    for offset in range(10):
        day = today - timedelta(days=offset)
        bounds = session(day)
        if bounds and bounds[1] + BAR <= now:
            return day
    return None


def aligned_move(series, first, last):
    if first not in series or last not in series:
        return None
    return 100 * (series[last]["close"] / series[first]["close"] - 1)


def day_history(grouped):
    """Bootstrap daily OHLC from complete regular sessions only."""
    history = {}
    for (day, symbol), bars in grouped.items():
        bounds = session(day)
        if not bars or not bounds:
            continue
        previous = bounds[0]
        for bar in bars:
            if dt(bar["start"]) != previous or dt(bar["end"]) - previous != timedelta(minutes=5):
                break
            previous = dt(bar["end"])
        else:
            if previous == bounds[1]:
                volumes=[b.get("volume") for b in bars]
                history.setdefault(symbol, {})[day] = dict(
                    open=bars[0]["open"], close=bars[-1]["close"],
                    high=max(b["high"] for b in bars), low=min(b["low"] for b in bars),
                    end=iso(previous), source=bars[-1]["source"] + " · vollständige 5-Minuten-Sitzung",
                    volume=sum(volumes) if all(v is not None for v in volumes) else None)
    return history


def thesis(symbol, day, history):
    series = history.get(symbol, {})
    available_days = sorted(d for d in series if d <= day)
    days = available_days[-LOOKBACK:]
    if len(days) < LOOKBACK or days[-1] != day or following_sessions(days[0], LOOKBACK-1) != days[1:]:
        return None
    bars = [series[d] for d in days]
    close = bars[-1]["close"]
    average = mean(b["close"] for b in bars[-20:])
    change = aligned_move(series, days[0], day)
    sign = 1 if close > average and change >= 2 else -1 if close < average and change <= -2 else 0
    ranges = [max(b["high"]-b["low"], abs(b["high"]-a["close"]), abs(b["low"]-a["close"]))
              for a,b in zip(bars[-15:-1], bars[-14:])]
    atr = mean(ranges)
    volume_source=bars[-1].get("volume_source",bars[-1]["source"])
    prior_volumes=[b["volume"] for b in bars[:-1] if b.get("volume")
                   and b.get("volume_source",b["source"])==volume_source]
    volume=bars[-1].get("volume")
    volume_ratio=volume/median(prior_volumes) if volume is not None and len(prior_volumes)>=10 else None
    gaps=[abs(100*(b["open"]/a["close"]-1)) for a,b in zip(bars[:-1],bars[1:]) if b.get("open")]
    indicators=dict(momentum_5=aligned_move(series,days[-6],day), volume_ratio=volume_ratio,
                    volume_days=len(prior_volumes), atr_pct=100*atr/close, max_gap=max(gaps,default=None))
    qqq = aligned_move(history.get(MARKET, {}), days[0], day)
    closes = [series[d]["close"] for d in available_days[-250:]]
    changes = [b-a for a,b in zip(closes,closes[1:])]
    gain = mean(max(delta,0) for delta in changes[:14])
    loss = mean(max(-delta,0) for delta in changes[:14])
    for delta in changes[14:]:
        gain = (13*gain+max(delta,0))/14
        loss = (13*loss+max(-delta,0))/14
    indicators.update(rsi_14=100*gain/(gain+loss) if gain+loss else 50,
                      sma_50=mean(closes[-50:]) if len(closes)>=50 else None,
                      sma_200=mean(closes[-200:]) if len(closes)>=200 else None,
                      relative_qqq=change-qqq if qqq is not None else None)
    peers = {p: aligned_move(history.get(p, {}), days[0], day) for p in peer_group(symbol)}
    peers = {p: move for p, move in peers.items() if move is not None}
    sector = mean(peers.values()) if peers else None
    trigger = (max(b["high"] for b in bars[-3:]) if sign == 1
               else min(b["low"] for b in bars[-3:]))
    return dict(id=f"{POLICY}|{symbol}|{day}|{sign}", symbol=symbol,
                day=day.isoformat(), time=bars[-1]["end"], close=close, average=average,
                source=bars[-1]["source"], sign=sign, change=change, atr=atr,
                market=qqq, sector=sector, peers=peers,indicators=indicators,
                trigger=trigger if sign else None, late=trigger+sign*.4*atr if sign else None,
                stop=trigger-sign*atr if sign else None, target=trigger+sign*2.5*atr if sign else None)


def context_gate(plan, calendar, news, asof, horizon, calendar_covered=False, variant=2, reconstructed=False):
    """Point-in-time context. Source clocks are never inferred from event dates."""
    seen = lambda item: bool(item.get("first_seen") and dt(item["first_seen"]) <= asof
                            and (not item.get("published") or dt(item["published"]) <= asof))
    public = lambda item: bool(reconstructed and item.get("public_by") and dt(item["public_by"])<=asof)
    upcoming = [e for e in calendar if (seen(e) or public(e)) and e["day"] <= horizon.isoformat()
                and e["day"] >= asof.astimezone(NY).date().isoformat()]
    relevant = []
    fingerprints=set()
    recent=(e for e in news if (seen(e) or public(e)) and e.get("important")
            and (stamp:=e.get("published") or e.get("public_by"))
            and timedelta(0)<=asof-dt(stamp)<=timedelta(days=3))
    for e in sorted(recent,key=lambda item:item.get("first_seen") or item["public_by"]):
        normalized=" ".join(re.findall(r"\w+",e["title"].casefold()))
        key=(e.get("company"), normalized)
        if re.search(r"reports? (?:first|second|third|fourth|q[1-4]|quarterly)|announces? financial results|quartalszahlen",normalized):
            key=(e.get("company"),e.get("publication_date") or dt(e["published"]).astimezone(NY).date().isoformat(),
                 "Ergebnisveröffentlichung")
        if key not in fingerprints:
            relevant.append(e)
            fingerprints.add(key)
    if variant == 0:
        return None, upcoming, relevant
    for key, label in (("market","QQQ"), ("sector","Branchenvergleich")):
        if plan[key] is None:
            return f"{label} fehlt", upcoming, relevant
        if plan["sign"]*(plan["change"]-plan[key]) <= 0:
            return f"Keine relative Bestätigung gegenüber {label}", upcoming, relevant
    if upcoming:
        return "Terminrisiko · " + upcoming[0]["title"], upcoming, relevant
    if not calendar_covered:
        return "Earnings-Termin oder Kalenderabdeckung unbekannt", upcoming, relevant
    if variant == 2 and relevant:
        return "Neue wesentliche Unternehmensmeldung · erneute Prüfung", upcoming, relevant
    return None, upcoming, relevant


def live_context(plan, calendar, news, asof, horizon, calendar_covered):
    """Report point-in-time context separately from the price-based entry rule."""
    _, upcoming, relevant = context_gate(plan, calendar, news, asof, horizon, variant=0)
    warnings = []
    for key, label in (("market", "QQQ"), ("sector", "Branchenvergleich")):
        if plan[key] is None:
            warnings.append(f"{label} fehlt")
        elif plan["sign"] * (plan["change"] - plan[key]) <= 0:
            warnings.append(f"Keine relative Bestätigung gegenüber {label}")
    warnings.extend("Terminrisiko · " + event["title"] for event in upcoming)
    if not calendar_covered:
        warnings.append("Earnings-Termin oder Kalenderabdeckung unbekannt")
    if relevant:
        warnings.append("Neue wesentliche Unternehmensmeldung · erneute Prüfung")
    return dict(warnings=warnings, news=relevant)


def holding_plan(plan, sessions, events):
    """Set a maximum at entry from evidence available at that point."""
    momentum = plan["sign"] * plan["indicators"]["momentum_5"]
    duration = 5 if momentum > 0 else 3
    reason = ("Fünftagesmomentum stützt die Richtung" if momentum > 0 else
              "Fünftagesmomentum stützt die Richtung nicht")
    risk_day = min((date.fromisoformat(e["day"]) for e in events), default=None)
    if risk_day:
        ahead = sum(day < risk_day for day in sessions[:duration])
        if 3 <= ahead < duration:
            duration = ahead
            reason = "Vor dem nächsten bekannten Termin aussteigen"
    return dict(hold_days=duration, hold_reason=reason, end=sessions[duration-1].isoformat(),
                check_day=sessions[min(2,duration-1)].isoformat())


def rank_evidence(plan):
    indicators=plan.get("indicators",{})
    sign=plan.get("sign",0)
    checks=(("Fünftagesmomentum", indicators.get("momentum_5")),
            ("Relative Stärke gegenüber QQQ", indicators.get("relative_qqq")),
            ("SMA 50", plan["close"]-indicators["sma_50"] if indicators.get("sma_50") else None),
            ("SMA 200", plan["close"]-indicators["sma_200"] if indicators.get("sma_200") else None),
            ("RSI 14", indicators["rsi_14"]-50 if indicators.get("rsi_14") is not None else None))
    supports=[name for name,value in checks if value is not None and sign*value>0]
    risks=[name for name,value in checks if value is not None and sign*value<0]
    return dict(score=len(supports)-len(risks),supports=supports,risks=risks,
                missing=[name for name,value in checks if value is None])


def timing(plan, bars, now, bounds=None):
    """One breakout attempt in the next session. The first qualifying close fixes the signal."""
    if not plan["sign"] or plan["atr"] <= 0:
        return "Trade auslassen", "Keine klare Tagesrichtung", None
    days = following_sessions(date.fromisoformat(plan["day"]), 1)
    if not days:
        return "Trade auslassen", "Handelskalender fehlt", None
    start, end = bounds or session(days[0])
    sign = plan["sign"]
    signal = None
    expected = start
    for bar in bars:
        stamp = dt(bar["end"])
        if not start < stamp <= min(end, now):
            continue
        if dt(bar["start"])!=expected:
            return "Trade auslassen", "Kurslücke im Datenfeed vor dem Einstieg", signal
        expected=stamp
        price = bar["close"]
        if sign*(price-plan["stop"]) <= 0:
            return "Trade auslassen", "Tagesidee am Aktien-Stop widerlegt", signal
        if sign*(price-plan["late"]) > 0:
            return "Trade auslassen", "Einstieg zu spät · Kurs zu weit vom Trigger entfernt", signal
        if sign*(price-plan["trigger"]) >= 0 and signal is None:
            signal = dict(time=bar["end"], price=price)
    if now >= end:
        return "Trade auslassen", "Einstiegsfenster der Folgesitzung abgelaufen", signal
    if signal and now-dt(signal["time"]) > timedelta(minutes=15):
        return "Trade auslassen", "Erstes Einstiegsfenster abgelaufen", signal
    if bars and signal and now-dt(bars[-1]["end"]) <= timedelta(minutes=8):
        if sign*(bars[-1]["close"]-plan["trigger"]) >= 0:
            return "Einstiegsbedingung erfüllt", "Bestätigter 5-Minuten-Schluss am Tagestrigger", signal
    return "Beobachten", "Auf frischen 5-Minuten-Schluss am Tagestrigger warten", signal


def exit_event(plan, bars, deadline):
    """Stop/target gaps and touches, then fifth-session time exit."""
    sign = plan["sign"]
    for b in bars:
        favorable, adverse = (b["high"], b["low"]) if sign > 0 else (b["low"], b["high"])
        if sign*(b["open"]-plan["stop"]) <= 0:
            reason, price = "Stop nach Kurslücke", b["open"]
        elif sign*(b["open"]-plan["target"]) >= 0:
            reason, price = "Ziel nach Kurslücke", b["open"]
        elif sign*(adverse-plan["stop"]) <= 0 and sign*(favorable-plan["target"]) >= 0:
            reason, price = "Reihenfolge von Stop und Ziel unbekannt", None
        elif sign*(adverse-plan["stop"]) <= 0:
            reason, price = "Stop berührt", plan["stop"]
        elif sign*(favorable-plan["target"]) >= 0:
            reason, price = "Ziel berührt", plan["target"]
        elif dt(b["end"]) == deadline:
            reason, price = "Zeitausstieg", b["close"]
        else:
            continue
        return dict(time=b["end"], reason=reason, price=price, evidence=b)
    return None


def extended_exit_observations(plan,bars,knockouts):
    """Report observed thresholds without inferring order or derivative execution."""
    sign=plan["sign"]
    levels=[("Stop berührt",plan["stop"],-sign,None,None),
            ("Ziel berührt",plan["target"],sign,None,None)]
    levels.extend(("Knockout-Preis berührt",entry["barrier"],-sign,entry["isin"],entry["opened"])
                  for entry in knockouts)
    observations=[]
    for label,level,direction,isin,opened in levels:
        bar=next((b for b in bars if (not opened or dt(b["start"])>=opened) and
                  direction*(b["high" if direction>0 else "low"]-level)>=0),None)
        if bar:
            observations.append(dict(reason=label,level=level,isin=isin,time=bar["end"],
                                     session=bar["session"],source=bar["source"]))
    return sorted(observations,key=lambda item:item["time"])


def earnings_coverage(polls, at, horizon):
    stamp=max((stamp for stamp,through in polls if through>=horizon
               and timedelta(0)<=at-stamp<=timedelta(hours=24)),default=None)
    return stamp is not None, stamp


def replay(history, grouped, calendar, news, earnings_polls=None, news_polls=None):
    """A frozen later-period replay, with an explicit missing-context denominator."""
    from collections import defaultdict
    from decision import trade_stats

    dates = sorted({day for series in history.values() for day in series})
    earnings_polls=earnings_polls or {}
    news_polls=news_polls or {}
    if len(dates) < LOOKBACK+12:
        return dict(development=[], test=[], variants=[], examples=[], missing_intraday=0)
    timing_days={day for (day,symbol),bars in grouped.items() if bars and symbol!=MARKET}
    usable=[day for day in dates[LOOKBACK-1:-5] if set(following_sessions(day,1)) & timing_days]
    split=len(usable)//2
    development=usable[:max(0,split-5)]
    if not development or not usable[split:]:
        return dict(development=[],test=[],variants=[],examples=[],missing_intraday=0)
    trades = defaultdict(list)
    daily_candidates = defaultdict(list)
    missing_timing = set()
    missing_intraday = 0
    for day in usable[split:]:
        horizon = following_sessions(day,5)
        if len(horizon)!=5:
            continue
        for symbol in sorted(set(history)-{MARKET}):
            plan=thesis(symbol,day,history)
            if not plan or not plan["sign"]:
                continue
            daily_candidates[day].append(plan)
            timing_bars=grouped.get((horizon[0],symbol),[])
            if not timing_bars or dt(timing_bars[0]["start"])!=session(horizon[0])[0]:
                missing_intraday+=1
                missing_timing.add(plan["id"])
                continue
            entry=None
            terminal_without_fill=False
            for index,bar in enumerate(timing_bars[:-1]):
                state, reason, signal=timing(plan,timing_bars[:index+1],dt(bar["end"]))
                if state=="Trade auslassen":
                    terminal_without_fill=True
                    if reason=="Kurslücke im Datenfeed vor dem Einstieg":
                        missing_timing.add(plan["id"])
                    break
                if state!="Einstiegsbedingung erfüllt":
                    continue
                fill=timing_bars[index+1]
                sign=plan["sign"]
                if dt(fill["start"])!=dt(bar["end"]):
                    missing_timing.add(plan["id"])
                    break
                if sign*(fill["open"]-plan["trigger"])<0 or sign*(fill["open"]-plan["late"])>0:
                    terminal_without_fill=True
                    break
                entry=dict(time=fill["start"],price=fill["open"],signal=signal)
                break
            if entry is None:
                if not terminal_without_fill and dt(timing_bars[-1]["end"])<session(horizon[0])[1]:
                    missing_timing.add(plan["id"])
                continue
            asof=dt(entry["time"])
            events=[e for e in calendar if e["symbol"] in {symbol,"*",*peer_group(symbol)}]
            _, known_events, _=context_gate(plan,events,[],asof,horizon[-1],variant=0,reconstructed=True)
            holding=holding_plan(plan,horizon,known_events)
            hold_deadline=session(date.fromisoformat(holding["end"]))[1]
            exit=None
            adaptive_exit=None
            for held_day in horizon:
                if held_day==horizon[0]:
                    observed=[b for b in timing_bars if dt(b["start"])>=dt(entry["time"])]
                    if not observed or dt(observed[-1]["end"])!=session(held_day)[1]:
                        break
                else:
                    daily=history[symbol].get(held_day)
                    if not daily:
                        break
                    precise=grouped.get((held_day,symbol),[])
                    observed=precise if precise and dt(precise[0]["start"])==session(held_day)[0] and dt(precise[-1]["end"])==session(held_day)[1] else [daily]
                if not adaptive_exit and held_day<=date.fromisoformat(holding["end"]):
                    adaptive_exit=exit_event(plan,observed,hold_deadline)
                exit=exit_event(plan,observed,session(horizon[-1])[1])
                if exit:
                    break
            earnings=any(e["symbol"]==symbol and e["kind"]=="Earnings" and e["day"]>=horizon[0].isoformat()
                         and e.get("first_seen") and dt(e["first_seen"])<=asof and (not e.get("published") or dt(e["published"])<=asof) for e in events)
            earnings=earnings or earnings_coverage(earnings_polls.get(symbol,[]),asof,horizon[-1])[0]
            archived_earnings=any(e["symbol"]==symbol and e["kind"]=="Earnings"
                                  and e["day"]>=horizon[0].isoformat() and e.get("public_by")
                                  and dt(e["public_by"])<=asof for e in events)
            news_covered=any(timedelta(0)<=asof-stamp<=timedelta(minutes=15) for stamp in news_polls.get(symbol,[]))
            risk,upcoming,_=context_gate(plan,events,[],asof,horizon[-1],earnings or archived_earnings,1,reconstructed=True)
            news_risk,_,relevant=context_gate(plan,events,news.get(symbol,[]),asof,horizon[-1],
                                             earnings or archived_earnings,2,reconstructed=True)
            result=100*plan["sign"]*(exit["price"]/entry["price"]-1) if exit and exit["price"] is not None else None
            adaptive_result=(100*plan["sign"]*(adaptive_exit["price"]/entry["price"]-1)
                             if adaptive_exit and adaptive_exit["price"] is not None else None)
            trade=dict(plan=plan,entry=entry,exit=exit,return_pct=result,risk=risk,news_risk=news_risk,
                       adaptive_exit=adaptive_exit,adaptive_result=adaptive_result,holding=holding,
                       events=upcoming, news=relevant, earnings_known=earnings,news_covered=news_covered,
                       archived_earnings=archived_earnings)
            trades[plan["sign"]].append(trade)
    variants=[]
    for sign in (1,-1):
        rows=trades[sign]
        for name,field in (("Nur Kursdaten",None),("Markt, Branche und Termine","risk"),
                           ("Zusätzlich Nachrichten","news_risk")):
            taken=[r for r in rows if not field or not r[field]]
            omitted=[r for r in rows if field and r[field]]
            ordered=sorted((r for r in taken if r["return_pct"] is not None),key=lambda r:r["return_pct"])
            variants.append(dict(name=name,side="Call" if sign==1 else "Put",**trade_stats(taken),
                                 missing_calendar=sum(not r["earnings_known"] for r in rows),
                                 omitted=trade_stats(omitted),worst=ordered[:3]))
    all_rows=trades[1]+trades[-1]
    holding_rows=[r for r in all_rows if r["return_pct"] is not None and r["adaptive_result"] is not None]
    holding_comparison=dict(total=len(all_rows),baseline=trade_stats(holding_rows),
        adaptive=trade_stats([dict(r,return_pct=r["adaptive_result"],exit=r["adaptive_exit"]) for r in holding_rows]))
    trades_by_id={row["plan"]["id"]:row for row in all_rows}
    ranking_comparison={}
    for name,key in (
            ("baseline",lambda p:(-abs(p["change"]),p["symbol"])),
            ("ranked",lambda p:(-rank_evidence(p)["score"],-abs(p["change"]),p["symbol"]))):
        picks=[min(plans,key=key) for plans in daily_candidates.values()]
        executed=[trades_by_id[p["id"]] for p in picks if p["id"] in trades_by_id]
        missing=sum(p["id"] in missing_timing for p in picks)
        ranking_comparison[name]=dict(trade_stats(executed),picks=len(picks),missing_timing=missing,
                                      no_fill=len(picks)-len(executed)-missing)
    matched=[]
    for sign,side in ((1,"Call"),(-1,"Put")):
        comparable=[r for r in trades[sign] if r["earnings_known"] and r["news_covered"]
                    and r["plan"]["market"] is not None and r["plan"]["sector"] is not None]
        for name,field in (("Nur Kursdaten",None),("Markt, Branche und Termine","risk"),
                           ("Zusätzlich Nachrichten","news_risk")):
            kept=[r for r in comparable if not field or not r[field]]
            omitted=[r for r in comparable if field and r[field]]
            matched.append(dict(name=name,side=side,comparable=len(comparable),
                                omitted=trade_stats(omitted),**trade_stats(kept)))
    event_diagnostic=[]
    momentum_diagnostic=[]
    for sign,side in ((1,"Call"),(-1,"Put")):
        sample=trades[sign]
        kept=[r for r in sample if sign*r["plan"]["indicators"]["momentum_5"]>0]
        omitted=[r for r in sample if sign*r["plan"]["indicators"]["momentum_5"]<=0]
        momentum_diagnostic.append(dict(side=side,baseline=trade_stats(sample),
                                        kept=trade_stats(kept),omitted=trade_stats(omitted)))
        for name,field in (("Bekannter Termin im Haltefenster","events"),
                           ("Bekannte wesentliche Meldung","news")):
            selected=[r for r in trades[sign] if r[field]]
            event_diagnostic.append(dict(name=name,side=side,**trade_stats(selected)))
    path=next((r for r in all_rows if r["exit"] and not r["events"] and r["return_pct"] is not None),None)
    avoided=next((r for r in all_rows if r["events"] and (r["risk"] or "").startswith("Terminrisiko") and r["return_pct"] is not None),None)
    return dict(development=[d.isoformat() for d in development],test=[d.isoformat() for d in usable[split:]],
                missing_intraday=missing_intraday,variants=variants,examples=[r for r in (path,avoided) if r],
                calendar_covered=sum(r["earnings_known"] for r in all_rows),
                calendar_required=len(all_rows),
                calendar_reconstructed=sum(r["archived_earnings"] for r in all_rows),
                news_observed=sum(any(e.get("first_seen") and dt(e["first_seen"])<=dt(r["entry"]["time"])
                                      for e in r["news"]) for r in all_rows),
                news_reconstructed=sum(any(e.get("public_by") for e in r["news"]) for r in all_rows),
                event_diagnostic=event_diagnostic,momentum_diagnostic=momentum_diagnostic,matched=matched,
                holding_comparison=holding_comparison,
                ranking_comparison=ranking_comparison,
                news_coverage=sum(r["news_covered"] for r in all_rows))
