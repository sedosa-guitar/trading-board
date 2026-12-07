"""Coordinates independent price, event and product data sources."""

import json
from hashlib import sha256
from decimal import Decimal
import os
import re
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, timedelta
from email.utils import parsedate_to_datetime
from html import unescape
from pathlib import Path
from threading import Lock
from urllib.error import HTTPError
from urllib.request import Request, urlopen
from xml.etree import ElementTree

from board import number, provider
from catalog import search_catalog
from engine import BAR, NY, UTC, dt, iso, session
from nasdaq_quotes import nasdaq_daily
from extended_quotes import yahoo_daily, yahoo_sessions
from scanner import (DEFAULTS, DEFAULT_SWING_UNIVERSE, DEFAULT_UNIVERSE, ENTRY, EXIT, EXPIRED, OBSERVE, SWING_SECTORS, UNIVERSE,
                     contiguous, scan_session, score, update_exit)
from decision import MARKET, POLICY_VERSION, comparisons, compare_variants
from news_context import annotate_news, swing_impact
from paper_quotes import observation, euro_pnl
from ranking import demo_history
import swing
from swing_local_ai import run_review
from swing_calendar import bls_calendar, fed_calendar, manual_event, twelve_earnings
from swing_product import assess_leveraged, factor_holding_estimate, scenarios
from swing_premarket import (PAPER_PREFIX, compare as compare_premarket, complete_bars as complete_replay_bars,
                             entry_window as premarket_window, paper_signal as premarket_signal)
from trading_hours import tr_derivative_status, us_session_status
from vontobel import search_vontobel


CIKS = dict(zip(UNIVERSE, (320193,789019,1045810,1018724,1652044,1326801,1730168,2488,
                           1318605,1065280,909832,804328,796343,50863,723125,6951)))
CIKS["NBIS"] = 1513845
# Onvista product pages 332216529 and 332216439, HSBC warrants on Nebius.
KNOWN_WKN = {"HM6Z8V": "DE000HM6Z8V8", "HM6Z99": "DE000HM6Z994"}
EVENTS = {"8-K":"Unternehmensmeldung", "10-Q":"Quartalsbericht", "10-K":"Jahresbericht"}
EVENTS.update({"6-K":"Unternehmensmeldung", "20-F":"Jahresbericht"})
ATOM = "{http://www.w3.org/2005/Atom}"
LIMITS = dict(opening=(15,60,5),atr=(2,20,1),trend=(3,20,1),volume=(.1,10,0),
              trigger_atr=(.01,2,0),proximity_atr=(.1,5,0),stop_atr=(.1,5,0),
              reward_r=(.5,5,0),entry_minutes=(10,120,5),exit_minutes=(5,120,5))
SWING_ARCHIVE = Path(__file__).parent/"data"/"swing_public_calendar_2026-11.json"


def market_day(bar):
    return dt(bar["end"]).astimezone(NY).date()


class TwelveData:
    name = "Twelve Data"
    benchmarks = (MARKET,)
    description = "5 Minuten · USD · US-Teilfeed"
    def __init__(self):
        self.key = os.environ.get("TWELVE_DATA_API_KEY")
        self.per_minute = max(1, min(50, int(os.environ.get("SCANNER_REQUESTS_PER_MINUTE", 8))))
        self.per_day = max(1, int(os.environ.get("SCANNER_DAILY_CREDITS", 800)))

    def acquire(self, symbol):
        return provider(symbol, self.key)

    def acquire_daily(self, symbol):
        return provider(symbol, self.key, outputsize=250, interval="1day")

    def acquire_extended(self, symbol):
        return provider(symbol, self.key, outputsize=400, extended=True)


class Edgar:
    name = "SEC EDGAR"
    def __init__(self):
        self.contact = os.environ.get("SCANNER_SEC_CONTACT")

    def acquire(self, symbol, now):
        cik = CIKS.get(symbol)
        if not self.contact or not cik:
            return dict(status="Kontaktadresse für SEC EDGAR fehlt oder Basiswert nicht abgedeckt", items=[])
        request = Request(f"https://data.sec.gov/submissions/CIK{cik:010}.json",
                          headers={"User-Agent":f"TradingBoard/1.0 {self.contact}", "Accept":"application/json"})
        try:
            with urlopen(request,timeout=6) as response:
                recent = json.load(response)["filings"]["recent"]
        except (OSError, KeyError, ValueError):
            return dict(status="SEC EDGAR nicht erreichbar", items=[])
        items, seen = [], set()
        for i, form in enumerate(recent["form"][:100]):
            if form not in EVENTS:
                continue
            stamp = datetime.fromisoformat(recent["acceptanceDateTime"][i].replace("Z","+00:00"))
            if not now-timedelta(days=7) <= stamp <= now:
                continue
            accession = recent["accessionNumber"][i]
            if not re.fullmatch(r"\d{10}-\d{2}-\d{6}",accession) or accession in seen:
                continue
            seen.add(accession)
            parts = recent.get("items", [])
            headline = f"{symbol} · {EVENTS[form]} ({form})"
            if i < len(parts) and parts[i]:
                headline += f" · Items {parts[i]}"
            items.append(dict(title=headline, time=iso(stamp), source=self.name,
                              url=f"https://www.sec.gov/Archives/edgar/data/{cik}/{accession.replace('-','')}/{accession}-index.htm"))
        return dict(status="Kontext · kein Regelfilter", items=items[:5])


class CompanyNews:
    feeds={"AAPL":("Apple Newsroom","https://www.apple.com/newsroom/rss-feed.rss","https://www.apple.com/newsroom/"),
           "NVDA":("NVIDIA Newsroom","https://nvidianews.nvidia.com/cats/press_release.xml","https://nvidianews.nvidia.com/news/"),
           "NBIS":("Nebius Newsroom","https://nebius.com/newsroom","https://nebius.com/newsroom/")}

    def __init__(self):
        self.edgar = Edgar()

    def acquire(self, symbol, now):
        result = self.edgar.acquire(symbol, now)
        if symbol not in self.feeds:
            return result
        source,feed,link_prefix=self.feeds[symbol]
        try:
            with urlopen(feed, timeout=6) as response:
                body=response.read(2_000_000)
            if symbol=="NBIS":
                rows=[]
                for match in re.finditer(r'<a\b[^>]*href="(/newsroom/[a-z0-9-]+)"[^>]*>(.*?)</a>',
                                         body.decode(),re.S):
                    path, card=match.groups()
                    title=re.search(r'<h2\b[^>]*>(.*?)</h2>',card,re.S)
                    shown=re.search(r'>([A-Z][a-z]+ \d{1,2}, \d{4})<',card)
                    if title and shown and re.search(r'>Press release<',card):
                        stamp=datetime.strptime(shown[1],"%B %d, %Y").replace(tzinfo=UTC)
                        rows.append((unescape(re.sub(r"<[^>]+>","",title[1])),"https://nebius.com"+path,stamp,False))
                if not rows:
                    raise ValueError("Keine lesbaren Pressemitteilungen im Newsroom")
            else:
                root=ElementTree.fromstring(body)
                if root.tag==ATOM+"feed":
                    rows=[(item.findtext(ATOM+"title"),item.find(ATOM+"link").get("href"),
                           dt(item.findtext(ATOM+"published") or item.findtext(ATOM+"updated")),
                           bool(item.findtext(ATOM+"published"))) for item in root.findall(ATOM+"entry")]
                elif root.tag=="rss" and root.find("channel") is not None:
                    rows=[(item.findtext("title"),item.findtext("link"),parsedate_to_datetime(item.findtext("pubDate")),True)
                          for item in root.findall("channel/item")]
                else:
                    raise ValueError("Unbekanntes Feedformat")
            stories, seen = result["items"].copy(), set()
            for title,link,stamp,published in rows:
                title=(title or "").strip()
                link=(link or "").split("?")[0]
                fingerprint = " ".join(title.casefold().split())
                if (not title or not link.startswith(link_prefix)
                        or stamp.tzinfo is None or not now-timedelta(days=14) <= stamp <= now
                        or link in seen or fingerprint in seen):
                    continue
                seen.update((link,fingerprint))
                stories.append(dict(title=title,time=iso(stamp),url=link,source=source,
                                    timestamp_kind="veröffentlicht" if published else "Zeit laut Feed",
                                    **({"publication_date":stamp.date().isoformat()} if symbol=="NBIS" else {})))
            return dict(status="Unternehmenskontext · kein Regelfilter",
                        edgar_covered=result["status"]=="Kontext · kein Regelfilter",
                        newsroom_covered=source,
                        items=sorted(stories,key=lambda item:item["time"],reverse=True)[:5])
        except (OSError, ValueError, KeyError, AttributeError, TypeError, ElementTree.ParseError):
            return dict(result,status=source+" nicht erreichbar · "+result["status"],
                        edgar_covered=result["status"]=="Kontext · kein Regelfilter")


class ScanStore:
    def __init__(self, board, quotes=None, news=None, catalogs=None):
        self.board = board
        self.quotes = quotes or TwelveData()
        self.news = news or CompanyNews()
        self.catalogs = catalogs or [search_catalog, search_vontobel]
        self.lock = Lock()
        self.swing_lock = Lock()
        self.last_swing_refresh = None
        with board.connect() as db:
            db.executescript("""
            CREATE TABLE IF NOT EXISTS scanner_instruments (
                isin TEXT PRIMARY KEY, symbol TEXT NOT NULL, kind TEXT NOT NULL, side TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS scanner_instrument_terms (
                isin TEXT PRIMARY KEY, body TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS scanner_events (
                setup TEXT NOT NULL, time TEXT NOT NULL, state TEXT NOT NULL, body TEXT NOT NULL,
                PRIMARY KEY (setup,time,state)
            );
            CREATE TABLE IF NOT EXISTS scanner_news (
                symbol TEXT NOT NULL, url TEXT NOT NULL, body TEXT NOT NULL,
                PRIMARY KEY (symbol,url)
            );
            CREATE TABLE IF NOT EXISTS scanner_news_polls (
                symbol TEXT NOT NULL, time TEXT NOT NULL, PRIMARY KEY (symbol,time)
            );
            CREATE TABLE IF NOT EXISTS scanner_paper (
                id INTEGER PRIMARY KEY, setup TEXT NOT NULL, isin TEXT NOT NULL, phase TEXT NOT NULL,
                body TEXT NOT NULL, UNIQUE (setup,isin,phase)
            );
            CREATE TABLE IF NOT EXISTS swing_daily (
                symbol TEXT NOT NULL, day TEXT NOT NULL, body TEXT NOT NULL, PRIMARY KEY(symbol,day)
            );
            CREATE TABLE IF NOT EXISTS swing_calendar (
                symbol TEXT NOT NULL, day TEXT NOT NULL, title TEXT NOT NULL, body TEXT NOT NULL,
                PRIMARY KEY(symbol,day,title)
            );
            CREATE TABLE IF NOT EXISTS swing_extended (
                symbol TEXT NOT NULL, end TEXT NOT NULL, body TEXT NOT NULL, PRIMARY KEY(symbol,end)
            );
            CREATE TABLE IF NOT EXISTS swing_replay_regular (
                symbol TEXT NOT NULL, end TEXT NOT NULL, body TEXT NOT NULL, PRIMARY KEY(symbol,end)
            );
            CREATE TABLE IF NOT EXISTS swing_earnings_polls (
                symbol TEXT NOT NULL, time TEXT NOT NULL, through TEXT NOT NULL,
                PRIMARY KEY(symbol,time)
            );
            CREATE TABLE IF NOT EXISTS swing_reviews (
                symbol TEXT NOT NULL, time TEXT NOT NULL, body TEXT NOT NULL, PRIMARY KEY(symbol,time)
            );
            CREATE TABLE IF NOT EXISTS swing_issuer_quotes (
                setup TEXT NOT NULL, isin TEXT NOT NULL, source TEXT NOT NULL, observed TEXT NOT NULL,
                body TEXT NOT NULL, PRIMARY KEY(setup,isin,source,observed)
            );
            CREATE TABLE IF NOT EXISTS swing_product_reviews (
                setup TEXT NOT NULL, time TEXT NOT NULL, body TEXT NOT NULL, PRIMARY KEY(setup,time)
            );
            CREATE TABLE IF NOT EXISTS swing_ai_reviews (
                setup TEXT NOT NULL, time TEXT NOT NULL, body TEXT NOT NULL, PRIMARY KEY(setup,time)
            );
            """)

    def config(self, db):
        return self.board.get(db, "scanner-config", dict(symbols=DEFAULT_UNIVERSE, watch_only=False, settings=DEFAULTS))

    def configure(self, data):
        symbols = list(dict.fromkeys(data["symbols"]))
        if not symbols or any(symbol not in UNIVERSE for symbol in symbols):
            raise ValueError("Mindestens ein unterstütztes Nasdaq-Symbol wählen.")
        cfg = {"require_volume": data.get("require_volume") is True}
        for key, (low, high, step) in LIMITS.items():
            value = number(data[key], low, high)
            if step and value % step:
                raise ValueError(f"{key}: Vielfaches von {step} erforderlich.")
            cfg[key] = int(value) if step else value
        with self.board.connect() as db:
            self.board.put(db, "scanner-config", dict(symbols=symbols, watch_only=data.get("watch_only") is True,
                                                       settings=cfg))
        return {}

    def scan(self, symbols, now, cycle_key="scanner-cycle"):
        if not symbols or not self.quotes.key or not self.lock.acquire(blocking=False):
            return
        try:
            self.fetch_slice(symbols, now, cycle_key)
        finally:
            self.lock.release()

    def fetch_slice(self, symbols, now, cycle_key="scanner-cycle"):
        bounds = session(now.astimezone(NY).date())
        market = bool(bounds and bounds[0] <= now <= bounds[1]+BAR)
        if market and now < bounds[0]+BAR:
            return
        with self.board.connect() as db:
            cycle = self.board.get(db,cycle_key,{})
            before_first=bool(market and cycle.get("start") and dt(cycle["start"])<bounds[0]+BAR)
            if cycle.get("symbols") != symbols or cycle.get("market") != market or before_first or (
                    not cycle.get("pending") and now-dt(cycle["start"]) >= (timedelta(minutes=7) if market else timedelta(hours=2))):
                cycle = dict(symbols=symbols, start=iso(now), pending=symbols.copy(), items={}, market=market)
            minute, day = iso(now.replace(second=0,microsecond=0)), now.date().isoformat()
            limits = self.board.get(db,"scanner-credits",{})
            per_minute = limits.get("minute_used",0) if limits.get("minute")==minute else 0
            per_day = limits.get("day_used",0) if limits.get("day")==day else 0
            count = max(0,min(self.quotes.per_minute-per_minute,self.quotes.per_day-per_day,len(cycle["pending"])))
            chosen = cycle["pending"][:count]
            self.board.put(db,"scanner-credits",dict(minute=minute,day=day,minute_used=per_minute+count,day_used=per_day+count))
            self.board.put(db,cycle_key,cycle)
        if not chosen:
            return
        with ThreadPoolExecutor(max_workers=4) as pool:
            rows = list(pool.map(self.try_price,chosen))
        with self.board.connect() as db:
            for symbol,(bars,error) in zip(chosen,rows):
                cycle["items"][symbol] = error
                if error != "Anbieterlimit":
                    cycle["pending"].remove(symbol)
                db.executemany("INSERT OR REPLACE INTO bars VALUES(?,?,?)",
                               [(symbol,b["end"],json.dumps(b)) for b in bars])
            self.board.put(db,cycle_key,cycle)
            if not cycle["pending"] and not any(cycle["items"].values()):
                self.board.put(db,"scanner-complete:"+",".join(symbols), iso(datetime.now(UTC)))

    def try_price(self, symbol):
        try:
            series = self.quotes.acquire(symbol)
            return series, "" if series else "Keine abgeschlossenen Kerzen"
        except HTTPError as error:
            return [], "Anbieterlimit" if error.code==429 else f"Anbieterfehler HTTP {error.code}"
        except (OSError, ValueError, KeyError, TypeError) as error:
            return [], "Anbieterlimit" if "limit" in str(error).lower() else "Kursquelle nicht verfügbar / Symbol nicht zugänglich"

    def scanner_state(self, load=True, clock=None):
        now = clock.astimezone(UTC) if clock else datetime.now(UTC)
        with self.board.connect() as db:
            cfg = self.config(db)
            watch = self.board.get(db,"scanner-watch",[])
            instruments = [dict(isin=isin,symbol=symbol,kind=kind,side=side) for isin,symbol,kind,side in
                           db.execute("SELECT isin,symbol,kind,side FROM scanner_instruments ORDER BY symbol,isin")]
            marks = self.board.get(db,"scanner-positions",{})
            paper = {key:value for key,value in self.paper_positions(db).items()
                     if not key.startswith(swing.POLICY+"|")}
        symbols = [symbol for symbol in cfg["symbols"] if not cfg["watch_only"] or symbol in watch]
        symbols = list(dict.fromkeys([*symbols, *(row["symbol"] for row in instruments)]))
        tracked_symbols = [p["plan"]["symbol"] for p in [*marks.values(), *paper.values()]
                           if dt(p["plan"]["observed"]).astimezone(NY).date()==now.astimezone(NY).date()]
        fetch_symbols = list(dict.fromkeys(symbols+tracked_symbols+list(getattr(self.quotes,"benchmarks",())))) if symbols or tracked_symbols else []
        if load:
            self.scan(fetch_symbols,now)
        now = clock.astimezone(UTC) if clock else datetime.now(UTC)
        session_day = now.astimezone(NY).date()
        bounds = session(session_day)
        market = bool(bounds and bounds[0] <= now < bounds[1])
        plans, status, series = [], {}, {}
        with self.board.connect() as db:
            cycle = self.board.get(db,"scanner-cycle",{})
            items = cycle.get("items",{}) if cycle.get("symbols")==fetch_symbols else {}
            marks = self.board.get(db,"scanner-positions",{})
            last_day = None
            grouped = self.group_bars(db,now-timedelta(days=20),now)
            strategy_cfg = self.board.get(db,"scanner-session-settings:"+session_day.isoformat(),None)
            if strategy_cfg is None:
                strategy_cfg = cfg["settings"]
                if market and bounds and now >= bounds[0]+timedelta(minutes=strategy_cfg["opening"]):
                    self.board.put(db,"scanner-session-settings:"+session_day.isoformat(),strategy_cfg)
            need = max(strategy_cfg["opening"]//5,strategy_cfg["atr"]+1,strategy_cfg["trend"]+1)
            for symbol in symbols:
                bars = list(reversed(self.board.records(db,
                            "SELECT body FROM bars WHERE symbol=? AND end<=? ORDER BY end DESC LIMIT 80",(symbol,iso(now)))))
                if bars:
                    day = market_day(bars[-1])
                    last_day = max(last_day or day,day)
                    bars = [bar for bar in bars if market_day(bar)==day and bar["source"]==self.quotes.name]
                error = items.get(symbol)
                age = (now-dt(bars[-1]["end"])).total_seconds()/60 if bars else None
                fresh = bool(market and bars and market_day(bars[-1])==session_day and age<=8 and not error)
                valid_window = bool(bars and len(bars)>=need and contiguous(bars)
                                and dt(bars[0]["start"])==session(market_day(bars[0]))[0])
                today_bars = bool(bars and market_day(bars[-1])==session_day)
                status[symbol] = dict(fresh=fresh, evaluated=valid_window, age=age,
                    last=bars[-1]["end"] if bars else None, error=error, pending=symbol not in items,
                    session_bars=len(bars) if today_bars else 0, session_evaluated=today_bars and valid_window,
                    close=bars[-1]["close"] if today_bars else None)
                if bars and (valid_window or market_day(bars[-1])==session_day):
                    series[symbol] = bars
                    day=market_day(bars[-1])
                    observed = scan_session(symbol,bars,min(now,session(day)[1]),strategy_cfg,
                                            comparisons(grouped,day,symbol,bars))
                    for plan in observed:
                        entry = plan["entry"]
                        plan["fresh_entry"] = bool(fresh and plan["status"]==ENTRY and entry
                                                   and not plan.get("closed_entry")
                                                   and not plan["current"].get("temporary_block")
                                                   and (self.board.started_at is None or dt(entry["time"])>=self.board.started_at))
                        plan["historical"] = not fresh
                        plan["quote_stale"] = not fresh
                        if entry and not plan["fresh_entry"]:
                            plan["entry_unavailable"]=(plan.get("closed_entry") or {}).get("reason") or (
                                plan["current"].get("temporary_block") or (
                                "Aktueller Aktienkurs fehlt / Sitzung geschlossen" if not fresh else "Signal liegt vor dem Serverstart"))
                        self.save_events(db,plan)
                        plan["manual"] = marks.get(plan["id"])
                    plans.extend(observed)
            # Keep marked positions visible after watch filtering and across market days.
            known = {p["id"]:p for p in plans}
            paper_tracks={setup:dict(plan=record["plan"]) for setup,record in paper.items()}
            tracked=paper_tracks | marks
            # Preserve the rules of a tracked plan if the current watch computes it
            # with different settings. Otherwise keep the live entry decision.
            unresolved={key:record for key,record in tracked.items() if key not in known
                        or known[key]["parameters"]!=record["plan"]["parameters"]}
            if unresolved:
                plans=[p for p in plans if p["id"] not in unresolved]
                plans.extend(self.tracked_plans(db,unresolved,now,grouped))
            completed=self.board.get(db,"scanner-complete:"+",".join(fetch_symbols),None)
            audited=self.board.get(db,"scanner-evaluated:"+",".join(symbols),None)
            paper_ledger=self.paper_ledger(db)
            for p in plans:
                p["paper"]=paper_ledger.get(p["id"],[])
            if completed and not cycle.get("pending") and status and all(
                    row["evaluated"] and (row["fresh"] or not market) and not row["error"] for row in status.values()):
                self.board.put(db,"scanner-evaluated:"+",".join(symbols),completed)
                audited=completed
        plans = [p for p in plans if p["manual"] or p["paper"] or not p["historical"] or
                 (p["entry"] is not None and dt(p["entry"]["time"]).astimezone(NY).date()==session_day)]
        plans.sort(key=lambda p:score(p,now),reverse=True)
        return dict(now=iso(now), symbols=symbols, available=UNIVERSE, cfg=cfg, watch=watch, instruments=instruments, planned=len(symbols),
                    evaluated=sum(s["evaluated"] for s in status.values()), current=sum(s["fresh"] for s in status.values()),
                    market_open=market, configured=bool(self.quotes.key), status=status, completed=audited, fetched=completed,
                    source=self.quotes.name, description=self.quotes.description,
                    session=dict(open=iso(bounds[0]),first_bar=iso(bounds[0]+BAR),
                                 minimum_data_at=iso(bounds[0]+need*BAR),minimum_bars=need) if bounds else None,
                    circuit=cycle.get("pending",[]), latest_day=last_day.isoformat() if last_day else None,
                    plans=plans, series={s:bars for s,bars in series.items() if any(p["symbol"]==s for p in plans)})

    def save_events(self, db, plan):
        db.executemany("INSERT OR IGNORE INTO scanner_events VALUES(?,?,?,?)",
                       [(plan["id"],e["time"],e["state"],json.dumps(e)) for e in plan.get("events",[])])

    def tracked_plans(self, db, marks, now, grouped):
        results = []
        for record in marks.values():
            old=record["plan"]
            symbol=old["symbol"]
            day=dt(old["observed"]).astimezone(NY).date()
            start, end=session(day)
            candles=self.board.records(db,"SELECT body FROM bars WHERE symbol=? AND end>? AND end<=? ORDER BY end",
                                        (symbol,iso(start),iso(min(now,end))))
            p=next((p for p in scan_session(symbol,candles,now,old["parameters"],comparisons(grouped,day,symbol,candles))
                    if p["id"]==old["id"]),old)
            self.save_events(db,p)
            p.update(manual={k:record[k] for k in ("time","price","instrument","currency")} if "time" in record else None,
                     historical=True, fresh_entry=False,
                     tracked_series=candles)
            results.append(p)
        return results

    def save_mark(self, data):
        state=self.scanner_state(load=False)
        p=next((x for x in state["plans"] if x["id"]==data["id"] and x["fresh_entry"]),None)
        if p is None:
            raise ValueError("Nur ein aktuell bestätigtes Setup kann übernommen werden.")
        name=str(data.get("instrument") or "").strip().upper()
        currency=str(data.get("currency") or "").upper()
        if not re.fullmatch(r"[A-Z0-9.]{1,12}",name) or not re.fullmatch(r"[A-Z]{3}",currency):
            raise ValueError("Instrument und Währung für die Ausführung prüfen.")
        price=number(data["price"],.00000001,10000000)
        with self.board.connect() as db:
            db.execute("BEGIN IMMEDIATE")
            marks=self.board.get(db,"scanner-positions",{})
            if p["id"] in marks:
                raise ValueError("Einstieg ist bereits markiert.")
            marks[p["id"]]=dict(plan=p,price=price,instrument=name,currency=currency,time=state["now"])
            self.board.put(db,"scanner-positions",marks)
        return {}

    def watch(self,data):
        symbols=list(dict.fromkeys(data["symbols"]))
        if any(s not in UNIVERSE for s in symbols):
            raise ValueError("Unbekannte Aktie.")
        with self.board.connect() as db:
            self.board.put(db,"scanner-watch",symbols)
        return {}

    def lookup_wkn(self,data):
        wkn=str(data["wkn"]).strip().upper()
        if not re.fullmatch(r"[A-Z0-9]{6}",wkn):
            raise ValueError("Eine WKN hat sechs Zeichen.")
        with self.board.connect() as db:
            match=next((p for p in self.board.products(db) if p["wkn"]==wkn),None)
        if match:
            return dict(isin=match["isin"],symbol=match["symbol"],side=match["side"],kind="warrant",verified=True)
        if wkn in KNOWN_WKN:
            return dict(isin=KNOWN_WKN[wkn],symbol="NBIS",side="Call",kind="warrant",verified=True)
        prefix="DE000"+wkn
        digits="".join(str(int(c,36)) for c in prefix)
        total=sum(sum(map(int,str(int(c)*(2-i%2)))) for i,c in enumerate(reversed(digits)))
        return dict(isin=prefix+str(-total%10),verified=False)

    def watch_instrument(self,data):
        isin=str(data["isin"]).strip().upper()
        if not re.fullmatch(r"[A-Z]{2}[A-Z0-9]{9}[0-9]",isin):
            raise ValueError("ISIN-Format ungültig.")
        with self.board.connect() as db:
            if data.get("remove") is True:
                db.execute("DELETE FROM scanner_instruments WHERE isin=?",(isin,))
                db.execute("DELETE FROM scanner_instrument_terms WHERE isin=?",(isin,))
            else:
                digits="".join(str(int(c,36)) for c in isin)
                if sum(sum(map(int,str(int(c)*(1+i%2)))) for i,c in enumerate(reversed(digits)))%10:
                    raise ValueError("ISIN-Prüfziffer ungültig.")
                symbol=str(data["symbol"]).strip().upper()
                kind,side=data["kind"],data["side"]
                if not re.fullmatch(r"[A-Z][A-Z0-9]{0,9}",symbol) or kind not in ("warrant","knockout","factor") or side not in ("Call","Put"):
                    raise ValueError("Basiswert, Produkttyp und Richtung prüfen.")
                db.execute("""INSERT INTO scanner_instruments VALUES (?,?,?,?)
                              ON CONFLICT(isin) DO UPDATE SET symbol=excluded.symbol,kind=excluded.kind,side=excluded.side""",
                           (isin,symbol,kind,side))
                terms={}
                if kind=="knockout" and data.get("barrier"):
                    terms["barrier"]=number(data["barrier"],.00000001,10000000)
                if kind=="factor" and data.get("factor"):
                    terms["factor"]=number(data["factor"],1,100)
                db.execute("INSERT OR REPLACE INTO scanner_instrument_terms VALUES (?,?)",(isin,json.dumps(terms)))
        return {}

    def products(self,data):
        state=self.scanner_state(load=False)
        plan=next((p for p in state["plans"] if p["id"]==data.get("id") and p["fresh_entry"]),None)
        if not plan:
            return dict(status="not_active",results=[])
        price=state["series"][plan["symbol"]][-1]["close"]
        return self.product_candidates(plan,price,data)

    def product_candidates(self,plan,price,data):
        payload=dict(data,symbol=plan["symbol"],side=plan["side"],price=price,currency=plan["currency"])
        results, outcomes={}, []
        with ThreadPoolExecutor(max_workers=3) as pool:
            outcomes=list(pool.map(lambda source:source(payload),self.catalogs))
        for report in outcomes:
            for product in report["results"]:
                if product["side"]==plan["side"] and product["symbol"]==plan["symbol"]:
                    results.setdefault(product["isin"],product)
        first=next((report for report in outcomes if report.get("filters")),outcomes[0])
        ordered=rank_products(list(results.values()),datetime.now(UTC))
        state="ok" if ordered else next((s for s in ("unavailable","empty","unsupported")
                                        if any(r["status"]==s for r in outcomes)),first["status"])
        return dict(first,status=state,results=ordered[:3],
                    sources=[dict(issuer=r["issuer"],status=r["status"]) for r in outcomes])

    def paper_positions(self, db):
        return {entry["setup"]:entry for entry in self.board.records(db,
                 "SELECT body FROM scanner_paper WHERE phase='entry' ORDER BY id")}

    def paper_ledger(self, db):
        ledger=defaultdict(list)
        trades=defaultdict(dict)
        for row in self.board.records(db,"SELECT body FROM scanner_paper ORDER BY id"):
            trades[row["setup"],row["isin"]][row["phase"]]=dict(row)
        for (setup,isin),stages in trades.items():
            entry=stages["entry"]
            exit=stages.get("exit")
            ledger[setup].append(dict(isin=isin,entry={k:v for k,v in entry.items() if k!="plan"},
                exit=exit,pnl=euro_pnl(entry,exit) if exit else None))
        return ledger

    def paper_trade(self, data):
        setup,phase=data["setup"],data["phase"]
        is_swing=setup.startswith(swing.POLICY+"|")
        experimental=setup.startswith(PAPER_PREFIX)
        state=self.swing_state(load=False) if is_swing else self.scanner_state(load=False)
        now=dt(state["now"])
        isin=str(data["isin"]).strip().upper()
        if phase not in ("entry","exit") or not re.fullmatch(r"[A-Z]{2}[A-Z0-9]{9}[0-9]",isin):
            raise ValueError("ISIN und Aktion prüfen.")
        digits="".join(str(int(c,36)) for c in isin)
        if sum(sum(map(int,str(int(c)*(1+i%2)))) for i,c in enumerate(reversed(digits)))%10:
            raise ValueError("Ungültige ISIN-Prüfziffer.")
        record=dict(observation(data,now),setup=setup,phase=phase,isin=isin,
                    fee=number(data["fee"],0,1000))
        if phase=="entry":
            if is_swing:
                if data.get("contract_checked")!="on":
                    raise ValueError("Basiswert und Call-/Put-Richtung des Scheins in TR prüfen.")
                ideas=state.get("premarket_paper",[]) if experimental else state["cards"]
                candidate=next((p for p in ideas if p.get("id")==setup
                                and p["status"]=="Einstiegsbedingung erfüllt"),None)
                if experimental and (data.get("tradable_checked")!="on" or not candidate or
                                     now>=dt(candidate["entry_until"])):
                    raise ValueError("Vorbörsen-Paper-Einstieg braucht ein offenes Testsignal und bestätigte aktuelle TR-Handelbarkeit.")
                plan=dict(candidate,entry=candidate["signal"]) if candidate else None
            else:
                plan=next((p for p in state["plans"] if p["id"]==setup and p["fresh_entry"]),None)
            if not plan or dt(record["observed"])<dt(plan["entry"]["time"]):
                raise ValueError("Ein Paper-Einstieg benötigt ein gültiges Signal und einen danach beobachteten Quote.")
            units=number(data["units"],1,1000000)
            if not units.is_integer():
                raise ValueError("Eine ganze Stückzahl eingeben.")
            record.update(units=int(units),plan={k:v for k,v in plan.items() if k not in ("reviews","paper")})
        with self.board.connect() as db:
            db.execute("BEGIN IMMEDIATE")
            if phase=="exit":
                entries=self.board.records(db,"SELECT body FROM scanner_paper WHERE setup=? AND isin=? AND phase='entry'",(setup,isin))
                if not entries or dt(record["observed"])<=dt(entries[0]["observed"]):
                    raise ValueError("Der Ausstiegsquote muss nach dem Paper-Einstieg beobachtet worden sein.")
            existing=db.execute("SELECT 1 FROM scanner_paper WHERE setup=? AND isin=? AND phase=?",(setup,isin,phase)).fetchone()
            if existing:
                raise ValueError("Dieser Paper-Quote ist bereits gespeichert.")
            db.execute("INSERT INTO scanner_paper(setup,isin,phase,body) VALUES(?,?,?,?)",(setup,isin,phase,json.dumps(record)))
        return {}

    def context(self,symbol):
        if symbol not in UNIVERSE:
            return dict(status="Basiswert nicht abgedeckt",items=[])
        now=datetime.now(UTC)
        with self.board.connect() as db:
            cached=self.board.get(db,"edgar:"+symbol,None)
        if cached and now-dt(cached["at"])<timedelta(minutes=15):
            return cached["data"]
        result=self.news.acquire(symbol,now)
        received=datetime.now(UTC)
        with self.board.connect() as db:
            existing={x["url"]:x for x in self.board.records(db,"SELECT body FROM scanner_news WHERE symbol=?",(symbol,))}
        used_titles=set()
        additions=[]
        for item in result["items"]:
            title=" ".join(item["title"].casefold().split())
            if title in used_titles:
                continue
            used_titles.add(title)
            if item["url"] not in existing:
                related=next(( old for old in existing.values()
                    if " ".join(old["title"].casefold().split())==title),None)
                item=dict(item,first_seen=related["first_seen"] if related else iso(received))
                if related:
                    item.update(company=related["company"],event=related["event"],
                                contribution=related["contribution"],important=related["important"],
                                published=item["time"] if item.get("timestamp_kind")!="Zeit laut Feed" else None)
                else:
                    item=annotate_news(symbol,UNIVERSE[symbol],item)
                existing[item["url"]]=item
                additions.append(item)
        with self.board.connect() as db:
            db.execute("BEGIN IMMEDIATE")
            db.executemany("INSERT OR IGNORE INTO scanner_news VALUES(?,?,?)",
                           [(symbol,item["url"],json.dumps(item)) for item in additions])
            saved={x["url"]:x for x in self.board.records(db,"SELECT body FROM scanner_news WHERE symbol=?",(symbol,))}
            result["items"]=list({x["title"].casefold():saved[x["url"]] for x in reversed(result["items"]) if x["url"] in saved}.values())[::-1]
            # Only a successful, timestamped SEC response is evidence of news coverage.
            if getattr(getattr(self.news,"edgar",None),"contact",None) and (
                    result.get("edgar_covered",False) or result["status"]=="Kontext · kein Regelfilter"):
                db.execute("INSERT OR IGNORE INTO scanner_news_polls VALUES(?,?)",(symbol,iso(received)))
            self.board.put(db,"edgar:"+symbol,dict(at=iso(received),data=result))
        return result

    def group_bars(self, db, start, end):
        bars=self.board.records(db,"SELECT body FROM bars WHERE end>=? AND end<=? ORDER BY end",(iso(start),iso(end)))
        grouped=defaultdict(list)
        for bar in bars:
            if bar["source"]==self.quotes.name:
                grouped[(market_day(bar),bar["symbol"])].append(bar)
        return grouped

    def swing_session_bars(self, db, grouped, now):
        bounds = session(now.astimezone(NY).date())
        if not bounds or now<bounds[0]+BAR:
            return grouped
        supplemental = defaultdict(list)
        for bar in self.board.records(db,"SELECT body FROM swing_replay_regular WHERE end>? AND end<=? ORDER BY end",
                                      (iso(bounds[0]),iso(min(now,bounds[1])))):
            supplemental[market_day(bar),bar["symbol"]].append(bar)
        for key,bars in supplemental.items():
            current = grouped.get(key,[])
            continuous = all(dt(bar["start"])==bounds[0]+index*BAR for index,bar in enumerate(bars))
            if continuous and (not current or bars[-1]["end"]>current[-1]["end"]):
                grouped[key] = bars
        return grouped

    def history(self):
        now=datetime.now(UTC)
        with self.board.connect() as db:
            cfg=self.config(db)
            grouped=self.group_bars(db,now-timedelta(days=90),now)
        return cfg["settings"],grouped

    def playback(self, data):
        settings, grouped=self.history()
        examples=defaultdict(list)
        for bar in json.loads((Path(__file__).parent/"data"/"replay_examples.json").read_text()):
            examples[(market_day(bar),bar["symbol"])].append(bar)
        samples=demo_history(("AAPL","NVDA"))
        fixtures=defaultdict(list)
        for bar in samples:
            fixtures[(market_day(bar),bar["symbol"])].append(bar)
        real_keys=sorted((key for key in grouped if key[1] in UNIVERSE),reverse=True)
        options=[dict(id=f"example|{day}|{symbol}",day=day.isoformat(),symbol=symbol,real=True,example=True)
                 for day,symbol in sorted(examples,key=lambda key:key[1])]
        options.extend(dict(id=f"{day}|{symbol}",day=day.isoformat(),symbol=symbol,real=True) for day,symbol in real_keys)
        options.extend(dict(id=f"test|{day}|{symbol}",day=day.isoformat(),symbol=symbol,real=False)
                       for day,symbol in sorted(fixtures))
        def session_bars(option):
            source=examples if option.get("example") else grouped if option["real"] else fixtures
            return source[(datetime.fromisoformat(option["day"]).date(),option["symbol"])]

        options=[o for o in options if o.get("example") or len(session_bars(o)) >= settings["opening"]//5]
        choice=next((o for o in options if o["id"]==data.get("session")),None)
        choice=choice or (options[0] if options else None)
        if not choice:
            return dict(options=[],plans=[],bars=[],step=0,total=0)
        all_bars=session_bars(choice)
        if choice.get("example"):
            settings=DEFAULTS
        step=len(all_bars) if data.get("full") is True else max(1,min(int(data.get("step",1)),len(all_bars)))
        day, symbol=datetime.fromisoformat(choice["day"]).date(),choice["symbol"]
        context=comparisons(grouped,day,symbol,all_bars) if choice["real"] else {}
        while True:
            bars=all_bars[:step]
            now=dt(bars[-1]["end"])
            plans=scan_session(choice["symbol"],bars,now,settings,context)
            if not data.get("next_exit") or step>=len(all_bars) or any(p["entry"] and p["exit"] for p in plans):
                break
            step+=1
        scheduled_close=session(market_day(all_bars[-1]))[1]
        complete=dt(all_bars[-1]["end"])==scheduled_close and dt(all_bars[0]["start"])==session(market_day(all_bars[0]))[0] and contiguous(all_bars)
        return dict(options=options,choice=choice,now=iso(now),step=step,total=len(all_bars),
                    scheduled_close=iso(scheduled_close),complete=complete,
                    plans=plans,bars=bars)

    def swing_refresh(self, symbols, now):
        acquire = getattr(self.quotes, "acquire_daily", None)
        nasdaq_enabled = isinstance(self.quotes, TwelveData)
        if not (nasdaq_enabled or acquire and self.quotes.key) or not self.lock.acquire(blocking=False):
            return
        try:
            latest = swing.latest_completed_session(now)
            if latest is None:
                return
            latest_day = latest.isoformat()
            minute = iso(now.replace(second=0, microsecond=0))
            day = now.date().isoformat()
            def completed(bars):
                return any(bar["day"] == latest_day for bar in bars)

            def daily(symbol, source):
                try:
                    return source(symbol)
                except (OSError, ValueError, TypeError, KeyError, IndexError):
                    return []

            with self.board.connect() as db:
                existing = dict(db.execute("SELECT symbol,MAX(day) FROM swing_daily GROUP BY symbol"))
                attempted = self.board.get(db, "swing-fetch:"+latest_day, {})
                next_retry = now-timedelta(minutes=10)
                needed = [s for s in symbols if existing.get(s,"") < latest_day
                          and (s not in attempted or dt(attempted[s])<=next_retry)]
                needed.sort(key=lambda symbol: attempted.get(symbol,""))
                limits = self.board.get(db, "scanner-credits", {})
                used_min = limits.get("minute_used",0) if limits.get("minute")==minute else 0
                used_day = limits.get("day_used",0) if limits.get("day")==day else 0
                available = max(0,min(self.quotes.per_minute-used_min,self.quotes.per_day-used_day))
                selected = needed[:8 if nasdaq_enabled else available]
                if not selected:
                    return
                attempted.update({s:iso(now) for s in selected})
                self.board.put(db,"swing-fetch:"+latest_day,attempted)

            results = {}
            with ThreadPoolExecutor(max_workers=4) as pool:
                if nasdaq_enabled:
                    results.update(zip(selected,pool.map(lambda symbol:daily(symbol, lambda s:nasdaq_daily(s,now)),
                                                         selected)))
                primary = [symbol for symbol in selected if not completed(results.get(symbol,()))][:available]
                if self.quotes.key and acquire and primary:
                    with self.board.connect() as db:
                        self.board.put(db,"scanner-credits",dict(minute=minute,day=day,
                            minute_used=used_min+len(primary),day_used=used_day+len(primary)))
                    for symbol,bars in zip(primary,pool.map(lambda symbol:daily(symbol, acquire),primary)):
                        if bars:
                            results[symbol]=bars
                if nasdaq_enabled:
                    remaining = [symbol for symbol in selected if not completed(results.get(symbol,()))]
                    for symbol,bars in zip(remaining,pool.map(lambda symbol:daily(symbol, lambda s:yahoo_daily(s,now)),
                                                            remaining)):
                        if completed(bars):
                            results[symbol]=bars
            with self.board.connect() as db:
                db.executemany("INSERT OR REPLACE INTO swing_daily VALUES(?,?,?)",
                               [(symbol,bar["day"],json.dumps(bar)) for symbol,bars in results.items() for bar in bars])
        finally:
            self.lock.release()

    def refresh_extended(self,symbols,now):
        acquire=getattr(self.quotes,"acquire_extended",None)
        local=now.astimezone(NY)
        bounds=session(local.date())
        if not (acquire and self.quotes.key and bounds and 4<=local.hour<20
                and self.lock.acquire(blocking=False)):
            return
        try:
            minute=iso(now.replace(second=0,microsecond=0))
            day=now.date().isoformat()
            with self.board.connect() as db:
                status=self.board.get(db,"swing-extended-status",{})
                last_limit=self.board.get(db,"swing-extended-limit",None)
                limits=self.board.get(db,"scanner-credits",{})
                used_min=limits.get("minute_used",0) if limits.get("minute")==minute else 0
                used_day=limits.get("day_used",0) if limits.get("day")==day else 0
                can_use_twelve=(used_min<self.quotes.per_minute and used_day<self.quotes.per_day and
                                (not last_limit or now-dt(last_limit)>=timedelta(minutes=15)))
                regular=bounds[0]<=now<bounds[1]
                interval=timedelta(hours=12) if regular else timedelta(minutes=7)
                eligible=[s for s in symbols if s not in status or
                          now-dt(status[s]["at"])>=interval]
                if not eligible:
                    return
                symbol=min(eligible,key=lambda s:status.get(s,{}).get("at",""))
                if can_use_twelve:
                    self.board.put(db,"scanner-credits",dict(minute=minute,day=day,
                                   minute_used=used_min+1,day_used=used_day+1))
            bars=[]
            replay_bars=[]
            error=None
            limited=False
            if can_use_twelve:
                try:
                    bars=acquire(symbol)
                except (OSError,ValueError,TypeError,KeyError) as exc:
                    limited=getattr(exc,"code",None)==429 or str(exc)=="Twelve Data Anbieterlimit"
            if not bars or now-dt(bars[-1]["end"])>2*BAR:
                try:
                    chart=yahoo_sessions(symbol,now,days="60d" if not status.get(symbol,{}).get("yahoo") else "5d")
                    fallback=[bar for bar in chart if bar["session"]!="regular"]
                    replay_bars=[bar for bar in chart if bar["session"]=="regular"]
                except (OSError,ValueError,TypeError,KeyError,IndexError):
                    fallback=[]
                    error="Vor- und Nachbörse vom Anbieter nicht verfügbar" if not bars else None
                bars=[*bars,*fallback]
            else:
                fallback=[]
            with self.board.connect() as db:
                status[symbol]=dict(at=iso(now),error=error,yahoo=bool(fallback) or status.get(symbol,{}).get("yahoo",False))
                self.board.put(db,"swing-extended-status",status)
                if limited:
                    self.board.put(db,"swing-extended-limit",iso(now))
                db.executemany("INSERT OR IGNORE INTO swing_extended VALUES(?,?,?)",
                               [(symbol,b["end"],json.dumps(b)) for b in bars])
                db.executemany("INSERT OR IGNORE INTO swing_replay_regular VALUES(?,?,?)",
                               [(symbol,b["end"],json.dumps(b)) for b in replay_bars])
        finally:
            self.lock.release()

    def save_swing_event(self, data):
        symbol = data["symbol"]
        if symbol not in UNIVERSE and not (symbol=="*" and data["kind"]=="Makro"):
            raise ValueError("Unbekannte Aktie.")
        event = manual_event(data,datetime.now(UTC))
        self.store_swing_events([event])
        return {}

    def store_swing_events(self, events):
        with self.board.connect() as db:
            db.executemany("INSERT OR IGNORE INTO swing_calendar VALUES(?,?,?,?)",
                           [(e["symbol"],e["day"],e["title"],json.dumps(e)) for e in events])
            db.executemany("""UPDATE swing_calendar SET body=json_set(body,'$.scheduled_at',?,
                              '$.schedule_source_url',?,'$.schedule_first_seen',?)
                              WHERE symbol=? AND day=? AND title=?
                              AND json_extract(body,'$.scheduled_at') IS NULL""",
                           [(e["scheduled_at"],e["url"],e["first_seen"],e["symbol"],e["day"],e["title"])
                            for e in events if e.get("scheduled_at")])

    def refresh_earnings(self,symbols,now):
        if not getattr(self.quotes,"key",None) or self.quotes.per_minute<40 or os.getenv("SWING_TWELVE_EARNINGS")!="1":
            return
        if not self.lock.acquire(blocking=False):
            return
        try:
            minute=iso(now.replace(second=0,microsecond=0))
            day=now.date().isoformat()
            with self.board.connect() as db:
                last=self.board.get(db,"swing-earnings-at",None)
                if last and now-dt(last)<timedelta(hours=24):
                    return
                limits=self.board.get(db,"scanner-credits",{})
                used_min=limits.get("minute_used",0) if limits.get("minute")==minute else 0
                used_day=limits.get("day_used",0) if limits.get("day")==day else 0
                if used_min+40>self.quotes.per_minute or used_day+40>self.quotes.per_day:
                    return
                self.board.put(db,"scanner-credits",dict(minute=minute,day=day,
                    minute_used=used_min+40,day_used=used_day+40))
                self.board.put(db,"swing-earnings-at",iso(now))
            today=now.astimezone(NY).date()
            through=today+timedelta(days=21)
            try:
                observed=twelve_earnings(self.quotes.key,today,through,symbols)
                self.store_swing_events(observed)
                with self.board.connect() as db:
                    received=iso(datetime.now(UTC))
                    db.executemany("INSERT OR IGNORE INTO swing_earnings_polls VALUES(?,?,?)",
                                   [(symbol,received,through.isoformat()) for symbol in symbols])
                status="Earnings-Kalender abgerufen"
            except (OSError,ValueError,TypeError,KeyError):
                status="Earnings-Kalender vom Anbieter nicht verfügbar"
            with self.board.connect() as db:
                self.board.put(db,"swing-earnings-status",status)
        finally:
            self.lock.release()

    def refresh_swing(self):
        if not self.swing_lock.acquire(blocking=False):
            return self.swing_state(load=False)
        try:
            now=datetime.now(UTC)
            if self.last_swing_refresh and now-self.last_swing_refresh<timedelta(seconds=45):
                return self.swing_state(load=False)
            result=self.swing_state()
            self.last_swing_refresh=datetime.now(UTC)
            return result
        finally:
            self.swing_lock.release()

    def swing_state(self, load=True, clock=None):
        now = clock or datetime.now(UTC)
        today = now.astimezone(NY).date()
        with self.board.connect() as db:
            symbols = [*self.config(db)["symbols"], *DEFAULT_SWING_UNIVERSE]
            instruments = [dict(isin=isin,symbol=symbol,kind=kind,side=side) for isin,symbol,kind,side in
                           db.execute("SELECT isin,symbol,kind,side FROM scanner_instruments ORDER BY symbol,isin")]
            instrument_terms={isin:json.loads(body) for isin,body in db.execute("SELECT isin,body FROM scanner_instrument_terms")}
            saved_symbols=[p["symbol"] for p in self.board.products(db)
                           if p.get("confirmed") and p["expiry"]>today.isoformat()]
            ledger=self.paper_ledger(db)
            open_symbols=[p["plan"]["symbol"] for key,p in self.paper_positions(db).items()
                          if key.startswith(swing.POLICY+"|") and any(not t["exit"] for t in ledger.get(key,[]))]
            symbols = [s for s in dict.fromkeys([*open_symbols, *saved_symbols, *(row["symbol"] for row in instruments), *symbols]) if s != MARKET]
            last_calendar = self.board.get(db,"swing-bls-at",None)
            fed_initialized = self.board.get(db,"swing-fed-status",None)
            lookup = [s for s in symbols if s in UNIVERSE and (not (cached:=self.board.get(db,"edgar:"+s,None))
                      or now-dt(cached["at"])>=timedelta(minutes=15))]
        if load:
            self.swing_refresh([MARKET,*symbols],now)
            self.refresh_earnings(symbols,now)
            self.scan([MARKET,*symbols],now,cycle_key="swing-scan-cycle")
            self.refresh_extended(list(dict.fromkeys([*open_symbols,*symbols])),now)
            if not last_calendar or not fed_initialized or now-dt(last_calendar)>timedelta(hours=6):
                with self.board.connect() as db:
                    self.board.put(db,"swing-bls-at",iso(now))
                try:
                    self.store_swing_events(bls_calendar())
                    with self.board.connect() as db:
                        self.board.put(db,"swing-bls-status","Kalender vom Bureau of Labor Statistics abgerufen")
                except (OSError,ValueError):
                    with self.board.connect() as db:
                        self.board.put(db,"swing-bls-status","BLS-Kalender aktuell nicht erreichbar")
                try:
                    self.store_swing_events(fed_calendar(today))
                    fed_status="Fed-Kalender abgerufen"
                except (OSError,ValueError,KeyError):
                    fed_status="Fed-Kalender aktuell nicht erreichbar"
                with self.board.connect() as db:
                    self.board.put(db,"swing-fed-status",fed_status)
            if SWING_ARCHIVE.exists():
                self.store_swing_events([dict(e,first_seen=iso(now)) for e in json.loads(SWING_ARCHIVE.read_text())
                                        if e["kind"]!="Nachricht" and e["day"]>=today.isoformat()
                                        and dt(e["public_by"])<=now])
            with ThreadPoolExecutor(max_workers=3) as pool:
                list(pool.map(self.context,lookup[:3]))
            if clock is None:
                now=datetime.now(UTC)
                today=now.astimezone(NY).date()
        with self.board.connect() as db:
            if load:
                db.execute("BEGIN IMMEDIATE")
            grouped = self.swing_session_bars(db,self.group_bars(db,now-timedelta(days=90),now),now)
            extended_status=self.board.get(db,"swing-extended-status",{})
            extended_limit=self.board.get(db,"swing-extended-limit",None)
            extended={}
            for symbol in symbols:
                rows=self.board.records(db,"SELECT body FROM swing_extended WHERE symbol=? AND end<=? ORDER BY end DESC LIMIT 1",
                                        (symbol,iso(now)))
                bar=rows[0] if rows else None
                extended[symbol]=dict(bar=bar, fresh=bool(bar and now-dt(bar["end"])<=2*BAR),
                                      error=extended_status.get(symbol,{}).get("error") or
                                      ("Anbieterlimit für Vor- und Nachbörse" if extended_limit and
                                       not bar and now-dt(extended_limit)<timedelta(minutes=15) else None))
            history = swing.day_history(grouped)
            for bar in self.board.records(db,"SELECT body FROM swing_daily ORDER BY day"):
                if dt(bar["end"]) <= now:
                    self.add_swing_daily(history,bar)
            events = self.board.records(db,"SELECT body FROM swing_calendar ORDER BY day")
            earnings_polls=defaultdict(list)
            last_news_poll=dict(db.execute("SELECT symbol,MAX(time) FROM scanner_news_polls WHERE time<=? GROUP BY symbol",(iso(now),)))
            for symbol,stamp,through in db.execute("SELECT symbol,time,through FROM swing_earnings_polls"):
                earnings_polls[symbol].append((dt(stamp),date.fromisoformat(through)))
            calendar_status=self.board.get(db,"swing-bls-status","BLS-Kalender noch nicht geprüft")
            fed_status=self.board.get(db,"swing-fed-status","Fed-Kalender noch nicht geprüft")
            earnings_status=self.board.get(db,"swing-earnings-status","Earnings aus belegten IR-Terminen")
            news = self.board.records(db,"SELECT body FROM scanner_news")
            previous = {symbol:json.loads(body) for symbol,body in db.execute(
                "SELECT symbol,body FROM swing_reviews WHERE time IN (SELECT MAX(time) FROM swing_reviews GROUP BY symbol) ORDER BY time")}
            cards = []
            latest_completed = swing.latest_completed_session(now)
            premarket_paper=[]
            tr_hours=tr_derivative_status(now)
            premarket_hours=None
            if session(today):
                pre_open,pre_close=premarket_window(today)
                premarket_hours=dict(opens=iso(pre_open),closes=iso(pre_close),active=pre_open<=now<pre_close)
            paper=self.paper_ledger(db)
            for symbol in symbols:
                series = history.get(symbol,{})
                latest = max(series,default=None)
                plan = swing.thesis(symbol,latest,history) if latest else None
                if plan is None:
                    cards.append(dict(symbol=symbol,status="Trade auslassen",reason="21 lückenlose Tageskerzen fehlen", count=len(series)))
                    continue
                horizon = swing.following_sessions(latest,5)
                if len(horizon)!=5:
                    continue
                peers=set(swing.peer_group(symbol))
                calendar=[e for e in events if e["symbol"] in peers | {symbol,"*"}]
                companies={UNIVERSE[s] for s in peers | {symbol} if s in UNIVERSE}
                own_news=[e for e in news if e.get("symbol") in peers | {symbol} or e.get("company") in companies]
                earnings=next((e for e in calendar if e["symbol"]==symbol and e["kind"]=="Earnings"
                               and e["day"]>=today.isoformat() and dt(e["first_seen"])<=now),None)
                _, upcoming, _ = swing.context_gate(plan,calendar,own_news,now,horizon[-1],variant=0)
                holding=swing.holding_plan(plan,horizon,upcoming)
                hold_end=date.fromisoformat(holding["end"])
                calendar_covered,coverage_stamp=swing.earnings_coverage(earnings_polls[symbol],now,hold_end)
                context = swing.live_context(plan,calendar,own_news,now,hold_end,
                                             earnings is not None or calendar_covered)
                relevant=context["news"]
                risk=next(iter(context["warnings"]),None)
                relevant=[swing_impact(e,plan["sign"]) if e.get("company")==UNIVERSE.get(symbol,symbol) else
                          dict(e,impact="Gemischt",impact_reason="Branchenmeldung. Die Wirkung auf diese Aktie ist offen.") for e in relevant]
                relevant_urls={e.get("url") for e in relevant}
                headlines=sorted((e for e in own_news if e.get("url") and e["url"] not in relevant_urls
                                  and (e.get("symbol")==symbol or e.get("company")==UNIVERSE.get(symbol,symbol))
                                  and e.get("first_seen") and dt(e["first_seen"])<=now
                                  and (stamp:=e.get("published") or e.get("publication_date"))
                                  and timedelta(0)<=now-dt(stamp if "T" in stamp else stamp+"T00:00:00Z")<=timedelta(days=3)),
                                 key=lambda e:e.get("published") or e["publication_date"],reverse=True)[:4]
                intraday=grouped.get((horizon[0],symbol),[])
                timing_status, timing_reason, signal=swing.timing(plan,intraday,now)
                status, reason=timing_status,timing_reason
                stale_daily = bool(latest_completed and latest < latest_completed)
                if stale_daily:
                    status, reason = "Trade auslassen", "Tagesdaten veraltet · aktueller Kursabruf fehlt"
                    signal = None
                open_at,close_at=session(horizon[0])
                next_check=None
                entry_until=None
                if status=="Beobachten":
                    intervals=max(1,(now-open_at)//BAR+1)
                    next_check=iso(min(close_at,open_at+intervals*BAR))
                if status=="Einstiegsbedingung erfüllt" and signal:
                    entry_until=iso(min(close_at,dt(signal["time"])+timedelta(minutes=15)))
                price_at=intraday[-1]["end"] if intraday else plan["time"]
                price_source=intraday[-1]["source"] if intraday else plan["source"]
                missing_current_bar = (open_at+BAR<=now<close_at and
                                       (not intraday or now-dt(price_at)>timedelta(minutes=8)))
                news_checked_at=last_news_poll.get(symbol)
                news_cache=self.board.get(db,"edgar:"+symbol,{})
                newsroom=(news_cache.get("data",{}).get("newsroom_covered")
                          if news_cache.get("at") and dt(news_cache["at"])<=now else None)
                newsroom_at=news_cache.get("at") if newsroom else None
                fingerprint=dict(day=plan["day"], signal=signal, status=status, reason=reason,
                    market=plan["market"],sector=plan["sector"],price=intraday[-1]["close"] if intraday else plan["close"],
                    context_warnings=context["warnings"],events=[e["title"] for e in upcoming],news=[e["title"] for e in relevant+headlines],holding=holding,
                    ranking=swing.rank_evidence(plan),news_checked_at=news_checked_at,newsroom_at=newsroom_at)
                old=previous.get(symbol,{}).get("current")
                changed={k:v for k,v in fingerprint.items() if not old or v!=old.get(k)}
                card=dict(plan,status=status,reason=reason,signal=signal,earnings=earnings,price_at=price_at,stale_daily=stale_daily,
                          next_check_at=next_check,entry_until=entry_until,price_source=price_source,
                          missing_current_bar=missing_current_bar,
                          hold_until=iso(session(hold_end)[1]),
                          entry_checks=dict(timing_status=timing_status,timing_reason=timing_reason,context_warnings=context["warnings"]),
                          earnings_checked_at=iso(coverage_stamp) if coverage_stamp else None,
                          events=upcoming,news=relevant,headlines=headlines,current=fingerprint,news_checked_at=news_checked_at,
                          newsroom=newsroom,newsroom_at=newsroom_at,**holding,
                          changed=changed, previous=old, counterargument=risk or
                          "Eine Kurslücke über Nacht kann den Ausstieg am geplanten Stop verhindern.")
                if horizon[0]==today and plan["sign"] and premarket_window(today)[0]<=now<open_at:
                    pre_start,_=premarket_window(today)
                    rows=self.board.records(db,"SELECT body FROM swing_extended WHERE symbol=? AND end>? AND end<=? ORDER BY end",
                                            (symbol,iso(pre_start),iso(now)))
                    test=premarket_signal(card,rows,now,today,risk,tr_hours["status"])
                    if test:
                        until=test.pop("entry_until")
                        premarket_paper.append(dict(card,**test,id=PAPER_PREFIX+plan["id"],experimental=True,
                                                   entry_until=iso(until) if until else None,held=False))
                if changed and load:
                    db.execute("INSERT OR IGNORE INTO swing_reviews VALUES(?,?,?)",
                               (symbol,iso(now),json.dumps(card)))
                cards.append(card)
            for setup, record in self.paper_positions(db).items():
                if not setup.startswith(swing.POLICY+"|"):
                    continue
                old=record["plan"]
                entered=dt(record["observed"])
                duration=old.get("hold_days",5)
                held_days=swing.following_sessions(entered.astimezone(NY).date()-timedelta(days=1),duration)
                if len(held_days)!=duration:
                    cards.append(dict(old,paper=paper[setup],held=True,status="Halten",
                                      reason="Handelskalender bis zum Zeitausstieg fehlt"))
                    continue
                deadline=session(held_days[-1])[1]
                open_trades=[t for t in paper[setup] if not t["exit"]]
                extended_bars=[]
                extended_events=[]
                if open_trades:
                    first_open=min(dt(t["entry"]["observed"]) for t in open_trades)
                    extended_bars=[bar for bar in self.board.records(db,"SELECT body FROM swing_extended "
                        "WHERE symbol=? AND end>? AND end<=? ORDER BY end",
                        (old["symbol"],iso(first_open),iso(min(deadline,now)))) if dt(bar["start"])>=first_open]
                    direction="Call" if old["sign"]>0 else "Put"
                    knockouts={p["isin"]:instrument_terms.get(p["isin"],{}).get("barrier") for p in instruments
                               if p["kind"]=="knockout" and p["symbol"]==old["symbol"] and p["side"]==direction}
                    extended_events=swing.extended_exit_observations(old,extended_bars,[
                        dict(isin=t["isin"],barrier=knockouts[t["isin"]],opened=dt(t["entry"]["observed"]))
                        for t in open_trades if knockouts.get(t["isin"]) is not None])
                candles=[]
                session_end=entered
                for held_day in held_days:
                    group=grouped.get((held_day,old["symbol"]),[])
                    if not group and held_day!=held_days[0]:
                        daily=history.get(old["symbol"],{}).get(held_day)
                        group=[daily] if daily and "start" in daily else []
                    candles.extend(b for b in group if dt(b["start"])>=entered)
                    if group:
                        session_end=dt(group[-1]["end"])
                    if session_end<session(held_day)[1]:
                        break
                triggered=swing.exit_event(old,candles,deadline)
                if not triggered and now>=deadline:
                    triggered=dict(time=iso(deadline),price=None,reason="Zeitlimit erreicht · Ausstiegskurs fehlt")
                if all(trade["exit"] for trade in paper[setup]):
                    triggered=triggered or dict(time=paper[setup][-1]["exit"]["observed"],price=None,
                                                reason="Manueller Paper-Ausstieg erfasst")
                after_entry=[e for e in news if e.get("company")==UNIVERSE.get(old["symbol"])
                             and entered<dt(e["first_seen"])<=now and (
                                 (e.get("published") and entered<dt(e["published"])<=now) or
                                 (not e.get("published") and entered.date().isoformat()<=
                                  (e.get("publication_date") or "")<=now.date().isoformat()))]
                recent_news=[e for e in after_entry if e.get("important")]
                headlines=sorted((e for e in after_entry if not e.get("important")),
                                 key=lambda e:e["first_seen"],reverse=True)[:4]
                new_events=[e for e in events
                            if e["symbol"] in {old["symbol"],"*",*swing.peer_group(old["symbol"])}
                            and today.isoformat()<=e["day"]<=held_days[-1].isoformat()
                            and entered<dt(e["first_seen"])<=now]
                position_status="Ausstieg ausgelöst" if triggered else "Halten"
                reason=(triggered["reason"] if triggered else
                        "Neue Meldung oder Termin seit Einstieg · Position erneut prüfen" if recent_news or new_events else
                        "Stop, Ziel und maximales Haltedatum gelten weiter")
                current=dict(old["current"],status=position_status,reason=reason,
                             price=candles[-1]["close"] if candles else old["current"]["price"],
                             news=[e["title"] for e in recent_news],events=[e["title"] for e in new_events],
                             extended_events=extended_events)
                prior=self.board.records(db,"SELECT body FROM swing_reviews WHERE symbol=? ORDER BY time DESC LIMIT 1",(setup,))
                previous_position=prior[0]["current"] if prior else old["current"]
                changed={k:v for k,v in current.items() if v!=previous_position.get(k)}
                next_close=next((session(day)[1] for day in held_days if session(day)[1]>now),None)
                next_check=None if triggered else iso(now if recent_news or new_events else next_close or deadline)
                position=dict(old,paper=paper[setup],held=True,exit=triggered,fresh_entry=False,
                    extended_events=extended_events,extended_last_at=extended_bars[-1]["end"] if extended_bars else None,
                    next_check_at=next_check,entry_until=None,
                    reassess=bool(not triggered and (recent_news or new_events)),
                    headlines=headlines,entry_checks=None,
                    status=position_status,reason=reason,news=[swing_impact(e,old["sign"]) for e in recent_news],events=new_events,current=current,
                    previous=previous_position,changed=changed,check_day=held_days[2].isoformat(),
                    hold_until=iso(deadline))
                if changed and load:
                    db.execute("INSERT OR IGNORE INTO swing_reviews VALUES(?,?,?)",
                               (setup,iso(now),json.dumps(position)))
                cards.append(position)
        for card in cards:
            if card.get("sign"):
                context=[card.get(key) for key in ("day","status","reason","hold_days","end","earnings",
                                                  "events","news","headlines","indicators")]
                card["ai_context"]=sha256(json.dumps(context,sort_keys=True).encode()).hexdigest()
        cards.sort(key=lambda c: (c["status"]!="Einstiegsbedingung erfüllt", c["status"]!="Beobachten",
                                  not c.get("sign"), -c.get("current",{}).get("ranking",{}).get("score",0),-abs(c.get("change",0)),c["symbol"]))
        for instrument in instruments:
            if instrument["kind"]=="warrant":
                continue
            instrument.update(instrument_terms.get(instrument["isin"],{}))
            series=history.get(instrument["symbol"],{})
            days=sorted(series)[-6:]
            if days and swing.following_sessions(days[0],len(days)-1)!=days[1:]:
                days=days[-1:]
            sign=1 if instrument["side"]=="Call" else -1
            plan=next((c for c in cards if c["symbol"]==instrument["symbol"] and c.get("sign")==sign and not c.get("held")),None)
            intraday=grouped.get((today,instrument["symbol"]),[])
            instrument["assessment"]=assess_leveraged(instrument,plan,[series[d]["close"] for d in days],intraday)
        upcoming_events=[event for event in events if today.isoformat()<=event["day"]<=(today+timedelta(days=14)).isoformat()
                         and event["symbol"] in {"*", *symbols} and dt(event["first_seen"])<=now]
        if any(e.get("public_by") and e["source"]=="Bureau of Labor Statistics" for e in upcoming_events):
            calendar_status += " · Belegte BLS-Archivtermine verfügbar"
        reviews={}
        reports={}
        with self.board.connect() as db:
            for setup in {card["id"] for card in cards if card.get("id") and card.get("sign")}:
                snapshots=self.board.records(db,"SELECT body FROM swing_ai_reviews WHERE setup=? AND time<=? "
                                                 "ORDER BY time DESC LIMIT 20",(setup,iso(now)))
                for snapshot in snapshots:
                    review=snapshot["review"]
                    suffix=review.get("isin") or ("gehalten" if snapshot["plan"].get("held") else "")
                    reviews.setdefault(setup+("|"+suffix if suffix else ""),review)
                latest=self.board.records(db,"SELECT body FROM swing_product_reviews WHERE setup=? AND time<=? "
                                              "ORDER BY time DESC LIMIT 1",(setup,iso(now)))
                if latest:
                    reports[setup]={key:value for key,value in latest[0].items() if key!="plan"}
        return dict(policy=swing.POLICY,now=iso(now),cards=cards,available=UNIVERSE,sectors=SWING_SECTORS,instruments=instruments,
                    hours=dict(us=us_session_status(now),tr=tr_hours,premarket=premarket_hours),premarket_paper=premarket_paper,
                    extended=extended,
                    upcoming_events=upcoming_events,ai_reviews=reviews,product_reports=reports,
                    calendar_status=f"{calendar_status} · {fed_status} · {earnings_status}")

    def swing_ai(self,data):
        if data.get("mode")=="intraday":
            state=self.scanner_state(load=False)
            candidate=next((p for p in state["plans"] if p["id"]==data.get("id")
                            and not p["historical"] and p["status"]=="Beobachten"),None)
            if not candidate:
                raise ValueError("Dieses Beobachtungs-Setup ist nicht mehr aktuell.")
            with self.board.connect() as db:
                cached=self.board.get(db,"edgar:"+candidate["symbol"],{})
            notes=cached.get("data",{}).get("items",[])
            return dict(run_review(dict(candidate,news=notes)),as_of=state["now"])
        state=self.swing_state(load=False)
        candidate=next((p for p in state["cards"] if p.get("id")==data.get("id") and p.get("sign")
                        and bool(p.get("held"))==(data.get("held") is True)),None)
        if not candidate:
            raise ValueError("Diese Swing-Idee ist nicht mehr verfügbar.")
        isin=data.get("isin")
        if isin:
            if data.get("automatic") is True and (candidate["status"]!="Einstiegsbedingung erfüllt" or
                    not candidate.get("entry_until") or dt(state["now"])>=dt(candidate["entry_until"])):
                raise ValueError("Das Einstiegsfenster ist inzwischen geschlossen.")
            if candidate.get("held") or not isinstance(isin,str):
                raise ValueError("Produktprüfung für diese Swing-Idee nicht verfügbar.")
            side="Call" if candidate["sign"]>0 else "Put"
            watched=next((p for p in state["instruments"] if p["isin"]==isin
                          and p["symbol"]==candidate["symbol"] and p["side"]==side),None)
            with self.board.connect() as db:
                row=db.execute("SELECT body FROM swing_product_reviews WHERE setup=? ORDER BY time DESC LIMIT 1",
                               (candidate["id"],)).fetchone()
                saved=next((p for p in self.board.products(db) if p["isin"]==isin and
                            p["symbol"]==candidate["symbol"] and p["side"]==side and p["currency"]=="EUR"),None)
                saved_quote=self.board.quote_map(db,dt(state["now"]),[saved]).get(isin) if saved else None
                if saved_quote and dt(state["now"])-dt(saved_quote["observed"])>timedelta(minutes=5):
                    saved_quote=None
            snapshot=json.loads(row[0]) if row else {}
            product=next((p for p in snapshot.get("results",[]) if p["isin"]==isin),None)
            if watched and (not product or data.get("tr_quote")):
                ai_product=dict(watched, confirmed=False, quote=None, cost=None, headroom=False)
                if saved and watched["kind"]=="warrant":
                    ai_product.update({key:saved[key] for key in ("issuer","strike","expiry","last_trade")})
                    ai_product.update(confirmed=bool(saved["confirmed"]),quote=saved_quote)
                if data.get("tr_quote"):
                    tr_quote=data["tr_quote"]
                    if not isinstance(tr_quote,dict) or tr_quote.get("confirmed") is not True:
                        raise ValueError("Bitte die Handelbarkeit der ISIN in Trade Republic bestätigen.")
                    quote=observation(dict(tr_quote,source="Trade Republic · manuell erfasst"),dt(state["now"]))
                    budget,buy,sell=(Decimal(str(number(tr_quote.get(key),minimum,maximum)))
                                     for key,minimum,maximum in (("budget",1,100000),("buy_fee",0,1000),("sell_fee",0,1000)))
                    bid,ask=Decimal(str(quote["bid"])),Decimal(str(quote["ask"]))
                    units=int(max(Decimal(0),budget-buy)//ask)
                    if not units:
                        raise ValueError("Das Budget reicht beim beobachteten Briefkurs für kein Stück.")
                    cost=units*(ask-bid)+buy+sell
                    ai_product.update(quote=quote,confirmed=True,units=units,cost=float(cost),budget=float(budget),
                                      buy_fee=float(buy),sell_fee=float(sell),
                                      break_even_bid=float(ask+(buy+sell)/units))
                    price_at=candidate.get("price_at")
                    if (watched["kind"]=="factor" and price_at and
                            timedelta(0)<=dt(state["now"])-dt(price_at)<=timedelta(minutes=8)):
                        ai_product["factor_estimate"]=factor_holding_estimate(ai_product,candidate)
            else:
                if not product:
                    raise ValueError("Bitte zuerst die Produktsuche aktualisieren.")
                quote=product.get("quote")
                model=product.get("swing_model") or {}
                fresh=bool(quote and timedelta(0)<=dt(state["now"])-dt(quote["observed"])<=timedelta(minutes=5))
                target_cases=[r for r in model.get("cases",[]) if fresh and
                    r.get("exit_day")==candidate.get("end") and r["days"]==candidate.get("hold_days")
                    and r["scenario"]=="Richtung wie erwartet"]
                ai_product=dict(kind="warrant",
                    isin=isin, issuer=product["issuer"], strike=product["strike"], expiry=product["expiry"],
                    last_trade=product.get("last_trade"),
                    assessed_at=snapshot.get("assessed_at"),
                    confirmed=bool(product.get("confirmed")), quote=quote if fresh else None,
                    cost=model.get("immediate_cost") if fresh else None, units=model.get("units") if fresh else None,
                    headroom=bool(target_cases and not model.get("little_headroom")),
                    target_scenarios=target_cases)
            if ai_product["kind"]=="warrant":
                end=candidate.get("end")
                expiry=ai_product.get("expiry")
                last_trade=ai_product.get("last_trade")
                if end and expiry and last_trade and min(expiry,last_trade)<=end:
                    ai_product["term_issue"]="Letzter Handelstag oder Laufzeit endet vor oder am geplanten Ausstieg."
                    ai_product["headroom"]=False
            candidate=dict(candidate,ai_product=ai_product)
        review=dict(run_review(candidate),as_of=state["now"],ai_context=candidate.get("ai_context"))
        if isin:
            product=candidate["ai_product"]
            review["isin"]=isin
            review["quote_observed"]=(product["quote"] or {}).get("observed")
            review["product_assessed_at"]=product.get("assessed_at")
            review["entry_open"]=bool(candidate.get("status")=="Einstiegsbedingung erfüllt" and
                candidate.get("entry_until") and dt(state["now"])<dt(candidate["entry_until"]))
            review["entry_reason"]=candidate.get("reason")
            review["product_ready"]=bool(product["confirmed"] and product["cost"] is not None and product["headroom"])
            if "break_even_bid" in product:
                review["tr_costs"]={key:product[key] for key in ("quote","cost","units","break_even_bid")}
                review["factor_estimate"]=product.get("factor_estimate")
            if not review["product_ready"] and review.get("assessment")=="Eher dafür":
                review["assessment"]="Gemischt"
            if review.get("model"):
                assessment=product.get("assessment") or {}
                review["product_notes"]=[text for text in (
                    assessment.get("status"),
                    product.get("term_issue"),
                    "Aktueller Geld- und Briefkurs für diese ISIN fehlt" if not product["quote"] else None,
                    "Handelbarkeit der ISIN in Trade Republic nicht persönlich bestätigt" if not product["confirmed"] else None,
                ) if text]
        if review.get("model"):
            with self.board.connect() as db:
                db.execute("INSERT OR IGNORE INTO swing_ai_reviews VALUES (?,?,?)",
                           (candidate["id"],iso(datetime.now(UTC)),json.dumps(dict(plan=candidate,review=review))))
        return review

    def swing_products(self,data):
        state=self.swing_state(load=False)
        plan=next((p for p in state["cards"] if p.get("id")==data.get("id") and not p.get("held") and p.get("sign")),None)
        if not plan:
            raise ValueError("Swing-Idee ist nicht mehr verfügbar.")
        if data.get("automatic") is True:
            active_entry = (plan["status"]=="Einstiegsbedingung erfüllt" and plan.get("entry_until")
                            and dt(state["now"])<dt(plan["entry_until"]))
            if not active_entry and plan["status"]!="Beobachten":
                raise ValueError("Die Idee ist inzwischen nicht mehr aktiv.")
        budget=number(data.get("budget",500),1,100000)
        buy=number(data.get("buy_fee",1),0,1000)
        sell=number(data.get("sell_fee",1),0,1000)
        fx=number(data["fx"],.1,10) if data.get("standard_fx")=="on" and data.get("fx") else None
        report=self.product_candidates(dict(plan,currency="USD",side="Call" if plan["sign"]>0 else "Put"),
                                       plan["current"]["price"],dict(min_days=21,max_days=150,distance=12))
        now=datetime.now(UTC)
        side="Call" if plan["sign"]>0 else "Put"
        today=now.astimezone(NY).date()
        with self.board.connect() as db:
            saved=[p for p in self.board.products(db) if p["symbol"]==plan["symbol"] and p["side"]==side
                   and p["currency"]=="EUR" and p["confirmed"]]
            quotes=self.board.quote_map(db,now,saved)
        found={p["isin"]:p for p in report["results"] if p.get("last_trade") and min(p["last_trade"],p["expiry"])>plan["end"]}
        for product in saved:
            last=product.get("last_trade")
            if not last or min(last,product["expiry"])<=plan["end"]:
                continue
            quote=quotes.get(product["isin"])
            candidate=found.get(product["isin"])
            if candidate and any(candidate[k]!=product[k] for k in ("strike","ratio","expiry","currency")):
                # Keep the user's documented contract and do not attach an inconsistent issuer quote.
                candidate=None
            if not candidate:
                candidate=dict(product,quote=None,
                               days=(date.fromisoformat(product["expiry"])-today).days,
                               distance_pct=abs(100*(product["strike"]/plan["current"]["price"]-1)))
                found[product["isin"]]=candidate
            candidate["confirmed"]=product["confirmed"]
            if quote and (not candidate["quote"] or quote["observed"]>candidate["quote"]["observed"]):
                spread=quote["ask"]-quote["bid"]
                candidate["quote"]=dict(quote,spread=spread,spread_pct=100*spread/quote["ask"])
        candidates=rank_products(list(found.values()),now)
        for product in candidates:
            product["swing_model"]=scenarios(plan,product,now,budget,buy,sell,fx)
            comparable=product["swing_model"].get("immediate_cost") is not None
            model=product["swing_model"]
            product["selection_reason"]=("In TR bestätigt, frischer Kurs und Spielraum im Modell"
                if comparable and product.get("confirmed") and model["cases"] and not model.get("little_headroom")
                else "Frischer Kurs und persönlich in TR bestätigt" if comparable and product.get("confirmed")
                else "Frischer Kurs, Handelbarkeit in TR prüfen" if comparable
                else "Persönlich in TR bestätigt, Kosten unklar" if product.get("confirmed")
                else "Basispreis und Restlaufzeit im Suchfilter")
        report["results"]=sorted(candidates,key=swing_product_priority)[:3]
        report["assessed_at"]=iso(now)
        report.update(budget=budget,buy_fee=buy,sell_fee=sell,fx=fx)
        if report["results"]:
            report["status"]="ok"
        self.record_swing_issuer_quotes(plan["id"],report["results"],now)
        if not report["results"]:
            report["assessment"]="Kein Optionsschein mit belegten Vertragsdaten im Suchbereich gefunden."
        elif all(p["swing_model"].get("immediate_cost") is None for p in report["results"]):
            report["assessment"]="Kein Kandidat mit frischem Geld- und Briefkurs und handelbarer Stückzahl im Budget."
        elif all(not p["swing_model"]["cases"] or p["swing_model"].get("little_headroom") for p in report["results"]):
            report["assessment"]="Kein Kandidat mit ausreichend belegtem Spielraum nach Kosten."
        with self.board.connect() as db:
            snapshot=dict(plan=plan,results=report["results"],sources=report.get("sources",[]),assessment=report.get("assessment"),
                          assessed_at=report["assessed_at"],
                          automatic=data.get("automatic") is True,
                          budget=budget,buy_fee=buy,sell_fee=sell,fx=fx)
            db.execute("INSERT INTO swing_product_reviews VALUES (?,?,?)",(plan["id"],iso(now),json.dumps(snapshot)))
        return report

    def record_swing_issuer_quotes(self, setup, products, now):
        with self.board.connect() as db:
            for product in products:
                quote=product.get("quote")
                product["quote_history"]=[]
                if quote and product.get("currency")=="EUR":
                    try:
                        record=observation(quote,now)
                    except (ValueError, TypeError, KeyError):
                        pass
                    else:
                        db.execute("INSERT OR IGNORE INTO swing_issuer_quotes VALUES(?,?,?,?,?)",
                                   (setup,product["isin"],record["source"],record["observed"],json.dumps(record)))
                product["quote_history"]=self.board.records(db,
                    "SELECT body FROM swing_issuer_quotes WHERE setup=? AND isin=? ORDER BY observed DESC LIMIT 6",
                    (setup,product["isin"]))

    def swing_journal(self, page=0):
        limit=20
        with self.board.connect() as db:
            rows=db.execute("""SELECT kind,time,body FROM (
                SELECT 'setup' AS kind,time,body,symbol AS ref FROM swing_reviews
                UNION ALL
                SELECT 'products' AS kind,time,body,setup AS ref FROM swing_product_reviews
                UNION ALL
                SELECT 'ai' AS kind,time,body,setup AS ref FROM swing_ai_reviews
                UNION ALL
                SELECT 'paper' AS kind,json_extract(COALESCE(done.body, entered.body),'$.received') AS time,
                       json_object('entry',json(entered.body),'exit',json(done.body)) AS body,
                       entered.setup || '|' || entered.isin AS ref
                FROM scanner_paper AS entered LEFT JOIN scanner_paper AS done
                ON entered.setup=done.setup AND entered.isin=done.isin AND done.phase='exit'
                WHERE entered.phase='entry' AND entered.setup LIKE ?
            ) ORDER BY time DESC,kind,ref LIMIT ? OFFSET ?""",(swing.POLICY+"|%",limit+1,max(page,0)*limit)).fetchall()
        entries=[]
        for kind,stamp,body in rows[:limit]:
            data=json.loads(body)
            if kind=="paper":
                data["plan"]=data["entry"].pop("plan")
                data["pnl"]=euro_pnl(data["entry"],data["exit"]) if data["exit"] else None
            entries.append(dict(kind=kind,time=stamp,data=data))
        return dict(entries=entries,more=len(rows)>limit)

    def swing_report(self):
        _,grouped=self.history()
        history=swing.day_history(grouped)
        with self.board.connect() as db:
            for bar in self.board.records(db,"SELECT body FROM swing_daily ORDER BY day"):
                self.add_swing_daily(history,bar)
            events=self.board.records(db,"SELECT body FROM swing_calendar ORDER BY day")
            news=defaultdict(list)
            earnings_polls=defaultdict(list)
            news_polls=defaultdict(list)
            premarket=defaultdict(list)
            for bar in self.board.records(db,"SELECT body FROM swing_extended ORDER BY end"):
                if bar.get("session")=="premarket":
                    premarket[market_day(bar),bar["symbol"]].append(bar)
            supplemental_regular=defaultdict(list)
            for bar in self.board.records(db,"SELECT body FROM swing_replay_regular ORDER BY end"):
                supplemental_regular[market_day(bar),bar["symbol"]].append(bar)
            for symbol,stamp,through in db.execute("SELECT symbol,time,through FROM swing_earnings_polls"):
                earnings_polls[symbol].append((dt(stamp),date.fromisoformat(through)))
            for symbol,stamp in db.execute("SELECT symbol,time FROM scanner_news_polls"):
                news_polls[symbol].append(dt(stamp))
            for symbol,body in db.execute("SELECT symbol,body FROM scanner_news ORDER BY symbol,url"):
                news[symbol].append(json.loads(body))
            paper=defaultdict(list)
            premarket_trades=defaultdict(list)
            for setup,trades in self.paper_ledger(db).items():
                if setup.startswith(swing.POLICY+"|"):
                    for trade in trades:
                        collection=premarket_trades if setup.startswith(PAPER_PREFIX) else paper
                        collection[trade["isin"]].append(trade)
        if SWING_ARCHIVE.exists():
            for item in json.loads(SWING_ARCHIVE.read_text()):
                if item["kind"]=="Nachricht":
                    news[item["symbol"]].append(item)
                else:
                    events.append(item)
        report=swing.replay(history,grouped,events,news,earnings_polls,news_polls)
        comparison_regular=dict(grouped)
        for key,bars in supplemental_regular.items():
            bounds=session(key[0])
            if bounds and not complete_replay_bars(grouped.get(key,[]),bounds) and complete_replay_bars(bars,bounds):
                comparison_regular[key]=bars
        report["premarket_comparison"]=compare_premarket(history,comparison_regular,premarket,events,news,earnings_polls)
        for key,collection in (("paper_by_isin",paper),("premarket_paper_by_isin",premarket_trades)):
            report[key]=[]
            for isin,trades in sorted(collection.items()):
                values=[t["pnl"] for t in trades if t["pnl"] is not None]
                report[key].append(dict(isin=isin,total=len(trades),measured=len(values),
                                        net=round(sum(values),2) if values else None))
        return report

    @staticmethod
    def add_swing_daily(history,bar):
        day=date.fromisoformat(bar["day"])
        series=history.setdefault(bar["symbol"],{})
        intraday=series.get(day)
        if bar.get("volume") is None and intraday and intraday.get("volume") is not None:
            bar=dict(bar,volume=intraday["volume"],volume_source=intraday["source"])
        series[day]=bar

    def report(self):
        _, grouped=self.history()
        settings=DEFAULTS.copy()
        if not grouped:
            for bar in json.loads((Path(__file__).parent/"data"/"replay_examples.json").read_text()):
                grouped.setdefault((market_day(bar),bar["symbol"]),[]).append(bar)
        days=sorted({day for day,symbol in grouped if symbol in UNIVERSE and day<datetime.now(NY).date()})
        half=len(days)//2
        test=days[half:]
        archive=defaultdict(list)
        with self.board.connect() as db:
            polls=defaultdict(list)
            for symbol, stamp in db.execute("SELECT symbol,time FROM scanner_news_polls"):
                polls[symbol].append(dt(stamp))
            for symbol, body in db.execute("SELECT symbol,body FROM scanner_news"):
                item=json.loads(body)
                if item.get("published") and item.get("important"):
                    archive[symbol].append(item)
        checks = [(symbol, dt(plan["entry"]["time"]))
                  for (day,symbol),bars in grouped.items() if day in test and symbol in UNIVERSE
                  for plan in scan_session(symbol,bars,dt(bars[-1]["end"]),settings) if plan["entry"]]
        covered = sum(any(stamp<=at and at-stamp<=timedelta(minutes=15) for stamp in polls[symbol])
                      for symbol,at in checks)
        news_ready = bool(checks and covered==len(checks))
        return dict(policy=POLICY_VERSION,development=[d.isoformat() for d in days[:half]],
                    test=[d.isoformat() for d in test], news_covered=covered, news_required=len(checks),
                    news_ready=news_ready, scenarios=compare_variants(grouped,test,settings,scan_session,
                                                         update_exit,archive if news_ready else None))


def swing_product_priority(product):
    model=product["swing_model"]
    cost=model.get("immediate_cost")
    headroom=bool(cost is not None and model["cases"] and not model.get("little_headroom"))
    return (not product.get("confirmed"),not headroom,cost is None,
            cost/(model["units"]*product["quote"]["ask"]) if cost is not None else float("inf"))


def rank_products(products, now):
    current = [p for p in products if p["quote"] and
               timedelta(0) <= now-dt(p["quote"]["observed"]) <= timedelta(minutes=5)]
    if len(current) >= 2:
        latest = max(dt(p["quote"]["observed"]) for p in current)
        current = [p for p in current if latest-dt(p["quote"]["observed"]) <= timedelta(minutes=2)]
    comparable = {p["isin"] for p in current} if len(current) >= 2 else set()
    ordered = sorted(products,key=lambda p:(p.get("issuer_tr_flag") is False,p["isin"] not in comparable,
                    p["quote"]["spread_pct"] if p["isin"] in comparable else p["distance_pct"],p["days"],p["isin"]))
    return [dict(p, ranked_by_spread=p["isin"] in comparable) for p in ordered]


def report_window(grouped, days, settings):
    plans=[]
    for (day,symbol),bars in grouped.items():
        if day in days:
            plans.extend(scan_session(symbol,bars,dt(bars[-1]["end"]),settings))
    entries=[p for p in plans if p["entry"]]
    realized=[p for p in entries if p["status"]==EXIT and p["exit"]["price"] is not None]
    realized.sort(key=lambda p:p["exit"]["time"])
    changes=[100*(p["exit"]["price"]/p["entry"]["price"]-1)*(1 if p["side"]=="Call" else -1) for p in realized]
    total=peak=drawdown=0
    for change in changes:
        total+=change
        peak=max(peak,total)
        drawdown=max(drawdown,peak-total)
    reasons={}
    for p in plans:
        if p["exit"]:
            reason=p["exit"]["reason"]
            reasons[reason]=reasons.get(reason,0)+1
    return dict(start=days[0].isoformat() if days else None,end=days[-1].isoformat() if days else None,
                sessions=len(days),observed=len(plans),entries=len(entries),measured=len(changes),
                wins=sum(x>0 for x in changes),losses=sum(x<0 for x in changes),drawdown=drawdown,
                mean=sum(changes)/len(changes) if changes else None,reasons=reasons)
