"""Paired, chronological experimental replay of two US entry windows."""

from datetime import datetime, time
from statistics import mean

from engine import BAR, NY, dt, session
from swing import (LOOKBACK, MARKET, context_gate, earnings_coverage, exit_event, following_sessions, holding_plan,
                   peer_group, thesis, timing)

PAPER_PREFIX="swing-v1|premarket|"


def entry_window(day):
    return datetime.combine(day,time(4),NY),session(day)[0]


def paper_signal(card,bars,now,day,risk,tr_status):
    start,end=entry_window(day)
    if not start<=now<end or not card["sign"]:
        return None
    if not bars:
        status,reason,signal="Beobachten","Keine belegte Vorbörsenkerze verfügbar.",None
    else:
        status,reason,signal=timing(card,bars,now,(start,end))
    if risk or tr_status!="scheduled":
        status,reason="Trade auslassen",risk or "Geplantes TR-Handelsfenster nicht offen."
    until=min(end,dt(signal["time"])+3*BAR) if status=="Einstiegsbedingung erfüllt" and signal else None
    return dict(status=status,reason=reason,signal=signal,entry_until=until)


def complete_bars(bars,bounds):
    start,end=bounds
    return (len(bars)==(end-start)//BAR
            and all(dt(bar["start"])==start+i*BAR and dt(bar["end"])==start+(i+1)*BAR
                    for i,bar in enumerate(bars)))


def candidate_entry(plan,bars,bounds):
    for i,bar in enumerate(bars[:-1]):
        state,_,_=timing(plan,bars[:i+1],dt(bar["end"]),bounds)
        if state=="Trade auslassen":
            break
        if state=="Einstiegsbedingung erfüllt":
            fill=bars[i+1]
            price=fill["open"]
            sign=plan["sign"]
            if sign*(price-plan["trigger"])>=0 and sign*(price-plan["late"])<=0:
                return dict(time=dt(fill["start"]),price=price)
            break
    return None


def measure(plan,entry,first_day_bars,horizon,history,grouped,deadline):
    for index,day in enumerate(horizon):
        if index==0:
            bars=[b for b in first_day_bars if dt(b["start"])>=entry["time"]]
        else:
            regular=grouped.get((day,plan["symbol"]),[])
            daily=history[plan["symbol"]].get(day)
            bars=regular if complete_bars(regular,session(day)) else [daily] if daily else []
        if not bars:
            return None
        outcome=exit_event(plan,bars,deadline)
        if outcome:
            return 100*plan["sign"]*(outcome["price"]/entry["price"]-1) if outcome["price"] is not None else None
    return None


def evaluate_window(dates,history,grouped,premarket,calendar,news,polls):
    data=dict(candidates=0,paired=0,missing_premarket=0,missing_regular=0)
    regular_sources={}
    results={"premarket":dict(signals=0,filtered=0,unmeasured=0,returns=[]),
             "regular":dict(signals=0,filtered=0,unmeasured=0,returns=[])}
    for day in dates:
        horizon=following_sessions(day,5)
        if len(horizon)!=5:
            continue
        first=horizon[0]
        regular_bounds=session(first)
        early_bounds=entry_window(first)
        for symbol in sorted(set(history)-{MARKET}):
            plan=thesis(symbol,day,history)
            if not plan or not plan["sign"]:
                continue
            data["candidates"]+=1
            early=[b for b in premarket.get((first,symbol),[]) if dt(b["start"])>=early_bounds[0]]
            regular=grouped.get((first,symbol),[])
            early_ok=complete_bars(early,early_bounds)
            regular_ok=complete_bars(regular,regular_bounds)
            data["missing_premarket"]+=int(not early_ok)
            data["missing_regular"]+=int(not regular_ok)
            if not early_ok or not regular_ok:
                continue
            data["paired"]+=1
            source=regular[0]["source"]
            regular_sources[source]=regular_sources.get(source,0)+1
            events=[e for e in calendar if e["symbol"] in {symbol,"*",*peer_group(symbol)}]
            for key,bars,bounds in (("premarket",early,early_bounds),("regular",regular,regular_bounds)):
                stats=results[key]
                entry=candidate_entry(plan,bars,bounds)
                if not entry:
                    continue
                stats["signals"]+=1
                asof=entry["time"]
                _,upcoming,_=context_gate(plan,events,[],asof,horizon[-1],variant=0,reconstructed=True)
                holding=holding_plan(plan,horizon,upcoming)
                days=horizon[:holding["hold_days"]]
                covered=earnings_coverage(polls.get(symbol,[]),asof,days[-1])[0] or any(
                    e["symbol"]==symbol and e["kind"]=="Earnings" and e["day"]>=first.isoformat() and
                    (stamp:=e.get("public_by") or e.get("first_seen")) and dt(stamp)<=asof and
                    (not e.get("published") or dt(e["published"])<=asof) for e in events)
                risk,_,_=context_gate(plan,events,news.get(symbol,[]),asof,days[-1],covered,reconstructed=True)
                if risk:
                    stats["filtered"]+=1
                    continue
                result=measure(plan,entry,early+regular if key=="premarket" else regular,days,history,grouped,session(days[-1])[1])
                if result is None:
                    stats["unmeasured"]+=1
                else:
                    stats["returns"].append(result)
    for stats in results.values():
        values=stats.pop("returns")
        stats.update(measured=len(values),mean_pct=mean(values) if values else None)
    return dict(data,start=dates[0].isoformat() if dates else None,end=dates[-1].isoformat() if dates else None,
                strategies=results,derivatives_measured=0,regular_sources=regular_sources)


def compare(history,grouped,premarket,calendar,news,polls):
    dates=sorted({day for series in history.values() for day in series})
    latest_regular=max((day for (day,_),bars in grouped.items() if session(day) and
                        complete_bars(bars,session(day))),default=None)
    usable=[day for day in dates[LOOKBACK-1:] if latest_regular and
            len(upcoming:=following_sessions(day,5))==5 and upcoming[-1]<=latest_regular][-40:]
    split=len(usable)//2
    periods=(("development",usable[:max(0,split-5)]),("holdout",usable[split:]))
    return [dict(evaluate_window(days,history,grouped,premarket,calendar,news,polls),period=label) for label,days in periods]
