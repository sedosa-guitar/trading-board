import csv
import io
from http.client import IncompleteRead
import json
import math
import os
import re
import sqlite3
from contextlib import closing, contextmanager
from decimal import Decimal
from pathlib import Path
from urllib.parse import urlencode, urlsplit
from urllib.request import Request, urlopen

from engine import (BAR, DE, DEFAULTS, HOLIDAYS, NY, REPLAY_DAY, SYMBOLS, UTC, candle, candidates,
                    costs, date, datetime, dt, iso, outcome, product_selection, replay, rules, session, timedelta)
from ranking import RANK_VERSION, compare_rankings, demo_history, priority, priority_key
from trading_hours import extended_session

FIELDS = ("isin", "wkn", "issuer", "symbol", "side", "strike", "strike_currency", "ratio",
          "expiry", "currency", "confirmed", "last_trade", "url", "kind", "settlement")
LIMITS = dict(opening=(10, 90, 5), trend=(3, 20, 1), pullback=(.01, 5, 0),
              horizon=(5, 120, 5), buffer=(0, 365, 1), spread=(0, 100, 0),
              quote_age=(1, 30, 1), budget=(0, 1000000, 0), buy_fee=(0, 1000, 0),
              sell_fee=(0, 1000, 0))
CONTRACT_FIELDS = ("symbol", "side", "strike", "ratio", "currency", "expiry")
POLL = timedelta(minutes=2)
POLL_CLOSED = timedelta(hours=2)


def number(value, low, high):
    amount = float(value)
    if not math.isfinite(amount) or not low <= amount <= high:
        raise ValueError(f"Zahl außerhalb des Bereichs {low}–{high}.")
    return amount


def validate_product(data, today):
    p = {k: str(data.get(k) or "").strip() for k in FIELDS}
    p["isin"] = p["isin"].upper()
    p["wkn"] = p["wkn"].upper()
    p["symbol"] = p["symbol"].upper()
    if not re.fullmatch(r"[A-Z]{2}[A-Z0-9]{9}[0-9]", p["isin"]):
        raise ValueError("ISIN-Format ungültig.")
    digits = "".join(str(int(c, 36)) for c in p["isin"])
    if sum(sum(map(int, str(int(c) * (1 + i % 2)))) for i, c in enumerate(reversed(digits))) % 10:
        raise ValueError("ISIN-Prüfziffer ungültig.")
    if p["wkn"] and not re.fullmatch(r"[A-Z0-9]{6}", p["wkn"]):
        raise ValueError("WKN-Format ungültig.")
    if (p["kind"] != "classic" or not re.fullmatch(r"[A-Z][A-Z0-9]{0,9}",p["symbol"]) or p["side"] not in ("Call", "Put")
            or p["strike_currency"] != "USD" or not re.fullmatch(r"[A-Z]{3}", p["currency"])
            or not 1 <= len(p["issuer"]) <= 100):
        raise ValueError("Emittent, Basiswert, Währungen und klassischen Optionsschein prüfen.")
    if p["settlement"] not in ("", "standard_fx", "same_currency"):
        raise ValueError("Auszahlungsart ungültig.")
    if p["settlement"] == "same_currency" and p["currency"] != "USD":
        raise ValueError("Gleiche Währung erfordert USD als Produktwährung.")
    if p["settlement"] == "standard_fx" and p["currency"] != "EUR":
        raise ValueError("Die unterstützte Währungsumrechnung lautet USD nach EUR.")
    p["strike"] = number(p["strike"], .00000001, 1000000)
    p["ratio"] = number(p["ratio"], .00000001, 1000000)
    for key in ("expiry", "last_trade", "confirmed"):
        if p[key] or key == "expiry":
            p[key] = date.fromisoformat(p[key]).isoformat()
    if p["last_trade"] > p["expiry"] or p["confirmed"] > today.isoformat():
        raise ValueError("Handelstag oder TR-Bestätigungsdatum ungültig.")
    if p["url"]:
        link = urlsplit(p["url"])
        if link.scheme != "https" or not link.hostname or link.username:
            raise ValueError("Emittentenlink muss eine HTTPS-Adresse sein.")
    return p


def demo_products():
    products = []
    for symbol in SYMBOLS:
        for side in ("Call", "Put"):
            for n in range(1, 4):
                products.append(dict(zip(FIELDS, (f"DEMO-{symbol}-{side.upper()}-{n}", "",
                    "Replay-Beispiel", symbol, side, {"AAPL": 190, "MSFT": 420, "NVDA": 140}[symbol]+n,
                    "USD", .1, f"2027-0{n+1}-19", "EUR", "2026-11-20", "", "",
                    "classic", "standard_fx")), demo=True))
    return products


NYSE_SWING = frozenset("""
    JPM BAC GS V MA XOM CVX COP SLB UNH JNJ LLY MRK CAT DE GE
    PG KO MCD HD LOW NEE DUK SO
""".split())


def listing(symbol):
    if symbol in NYSE_SWING:
        return "NYSE", "XNYS", "Common Stock"
    if symbol == "QQQ":
        return "NASDAQ", "XNMS", "ETF"
    return "NASDAQ", "XNGS", "Common Stock"


def provider(symbol, key=None, urlopen_fn=urlopen, outputsize=400, interval="5min", extended=False):
    params = urlencode(dict(symbol=symbol, exchange=listing(symbol)[0], interval=interval, outputsize=outputsize,
                            timezone="UTC", prepost="true" if extended else "false"))
    request = Request("https://api.twelvedata.com/time_series?" + params,
                      headers={"Authorization": f"apikey {key}"} if key else {})
    try:
        with urlopen_fn(request, timeout=8) as response:
            raw = json.load(response)
    except IncompleteRead as error:
        raise OSError("Unvollständige Kursantwort von Twelve Data") from error
    return parse_feed(symbol, raw, datetime.now(UTC), interval, extended)


def parse_feed(symbol, raw, now, interval="5min", extended=False):
    if raw.get("code") == 429:
        raise ValueError("Twelve Data Anbieterlimit")
    meta = raw.get("meta", {})
    exchange, mic, kind = listing(symbol)
    if (raw.get("status") != "ok" or meta.get("symbol") != symbol or meta.get("exchange") != exchange
            or meta.get("currency") != "USD" or meta.get("interval") != interval
            or (meta.get("type"), meta.get("mic_code")) != (kind, mic)):
        raise ValueError("Twelve Data: Zugriff oder Instrument-Metadaten prüfen.")
    bars = {}
    for item in raw["values"]:
        if interval == "1day":
            day = date.fromisoformat(item["datetime"])
            bounds = session(day)
            if bounds and bounds[1]+BAR <= now:
                o,h,l,c = (number(item[k], .00000001, 10000000) for k in ("open","high","low","close"))
                if l <= min(o,c) <= max(o,c) <= h:
                    bars[day] = dict(day=day.isoformat(), start=iso(bounds[0]), end=iso(bounds[1]),
                        received=iso(now), open=o, high=h, low=l, close=c,
                        symbol=symbol, currency="USD", source="Twelve Data · Tageskerze")
                    try:
                        bars[day]["volume"] = number(item["volume"],0,1e12)
                    except (KeyError, ValueError, TypeError):
                        bars[day]["volume"] = None
            continue
        start = datetime.strptime(item["datetime"], "%Y-%m-%d %H:%M:%S").replace(tzinfo=UTC)
        bounds = session(start.astimezone(NY).date())
        if not bounds or start+BAR>now or (start-bounds[0]) % BAR:
            continue
        regular=bounds[0] <= start and start+BAR<=bounds[1]
        phase=extended_session(start) if extended else None
        if (extended and not phase) or (not extended and not regular):
            continue
        o, h, l, c = (number(item[k], .00000001, 10000000) for k in ("open", "high", "low", "close"))
        if l <= min(o, c) <= max(o, c) <= h:
            record = candle(start, o, h, l, c, "Twelve Data", symbol, now)
            if extended:
                record["session"]=phase
                record["source"]="Twelve Data · außerbörsliche US-Sitzung"
            record["venue"] = meta["mic_code"]
            try:
                record["volume"] = number(item["volume"], 0, 1e12)
            except (KeyError, ValueError, TypeError):
                record["volume"] = None
            bars[start] = record
    return [bars[t] for t in sorted(bars)]


class Board:
    def __init__(self, path, started_at=None):
        self.path = path
        self.started_at = started_at
        with self.connect() as db:
            db.executescript("""
            PRAGMA journal_mode=WAL;
            CREATE TABLE IF NOT EXISTS kv (key TEXT PRIMARY KEY, value TEXT NOT NULL);
            CREATE TABLE IF NOT EXISTS products (isin TEXT PRIMARY KEY, body TEXT NOT NULL);
            CREATE TABLE IF NOT EXISTS quotes (isin TEXT, observed TEXT, body TEXT NOT NULL,
                PRIMARY KEY (isin, observed));
            CREATE TABLE IF NOT EXISTS bars (symbol TEXT, end TEXT, body TEXT NOT NULL,
                PRIMARY KEY (symbol, end));
            CREATE TABLE IF NOT EXISTS journal (mode TEXT, id TEXT, time TEXT, body TEXT NOT NULL,
                PRIMARY KEY (mode, id));
            """)

    @contextmanager
    def connect(self):
        with closing(sqlite3.connect(self.path, timeout=35)) as db:
            db.execute("PRAGMA busy_timeout=35000")
            with db:
                yield db

    @staticmethod
    def get(db, key, default):
        row = db.execute("SELECT value FROM kv WHERE key=?", (key,)).fetchone()
        return json.loads(row[0]) if row else default

    @staticmethod
    def put(db, key, value):
        db.execute("INSERT INTO kv VALUES(?,?) ON CONFLICT(key) DO UPDATE SET value=excluded.value",
                   (key, json.dumps(value)))

    @staticmethod
    def records(db, query, args=()):
        return [json.loads(row[0]) for row in db.execute(query, args)]

    def products(self, db):
        return self.records(db, "SELECT body FROM products ORDER BY isin")

    def settings(self, db):
        return self.get(db, "settings", DEFAULTS)

    def watch(self, db):
        return self.get(db, "watch", ["AAPL"])

    @staticmethod
    def matching_quote(product, quote):
        return (quote.get("currency") == product["currency"]
                and quote.get("contract", [product[k] for k in CONTRACT_FIELDS])
                == [product[k] for k in CONTRACT_FIELDS])

    def quote_map(self, db, at, products):
        result = {}
        by_isin = {p["isin"]: p for p in products}
        for q in self.records(db, "SELECT body FROM quotes WHERE observed<=? ORDER BY observed", (iso(at),)):
            p = by_isin.get(q["isin"])
            if p and (not q.get("recorded") or dt(q["recorded"]) <= at) and self.matching_quote(p, q):
                result[q["isin"]] = q
        return result

    def add_product(self, db, data, update=False):
        p = validate_product(data, datetime.now(DE).date())
        existing = db.execute("SELECT 1 FROM products WHERE isin=?", (p["isin"],)).fetchone()
        if existing and not update:
            raise ValueError(f"ISIN {p['isin']} ist bereits vorhanden.")
        if update and not existing:
            raise ValueError("ISIN ist in der Produktliste nicht vorhanden.")
        if update:
            old = json.loads(db.execute("SELECT body FROM products WHERE isin=?", (p["isin"],)).fetchone()[0])
            if any(old[k] != p[k] for k in CONTRACT_FIELDS):
                raise ValueError("Vertragsdaten dieser ISIN sind unveränderlich. Eintrag löschen und neu anlegen.")
        db.execute("INSERT OR REPLACE INTO products VALUES(?,?)", (p["isin"], json.dumps(p)))
        return p

    def mutate(self, action, data):
        today = datetime.now(DE).date().isoformat()
        with self.connect() as db:
            db.execute("BEGIN IMMEDIATE")
            if action == "replay":
                step = self.get(db, "step", 0)
                if data.get("reset"):
                    self.put(db, "step", 0)
                    db.execute("DELETE FROM journal WHERE mode='replay'")
                elif step < 24:
                    step += 1
                    self.put(db, "step", step)
                    now = session(REPLAY_DAY)[0] + step * BAR
                    settings = self.settings(db)
                    for symbol in self.watch(db):
                        for signal in rules(list(replay(symbol))[:step], settings):
                            if dt(signal["time"]) == now:
                                self.snapshot(db, "replay", signal, demo_products(),
                                              self.demo_quotes(symbol, now), now, settings)
            elif action == "watch":
                values = data["symbols"]
                if not isinstance(values, list) or not values or any(s not in SYMBOLS for s in values):
                    raise ValueError("Mindestens einen unterstützten Basiswert wählen.")
                self.put(db, "watch", list(dict.fromkeys(values)))
            elif action == "settings":
                settings = {}
                for k, (low, high, step) in LIMITS.items():
                    amount = number(data[k], low, high)
                    if step and amount % step:
                        raise ValueError(f"{k} braucht ein Vielfaches von {step}.")
                    settings[k] = int(amount) if step else amount
                self.put(db, "settings", settings)
            elif action == "product":
                return self.add_product(db, data, data.get("update") is True)
            elif action in ("confirm", "delete", "quote"):
                isin = data["isin"]
                row = db.execute("SELECT body FROM products WHERE isin=?", (isin,)).fetchone()
                if not row:
                    raise ValueError("ISIN ist in der Produktliste nicht vorhanden.")
                if action == "confirm":
                    p = json.loads(row[0])
                    return self.add_product(db, dict(p, confirmed=today), True)
                if action == "delete":
                    db.execute("DELETE FROM products WHERE isin=?", (isin,))
                if action == "quote":
                    now, observed = datetime.now(UTC), dt(data["observed"])
                    bid, ask = (number(data[k], .00000001, 1000000) for k in ("bid", "ask"))
                    if bid > ask or not now-timedelta(days=365) <= observed <= now:
                        raise ValueError("Geldkurs, Briefkurs oder Beobachtungszeit unplausibel.")
                    p = json.loads(row[0])
                    q = dict(isin=isin, bid=bid, ask=ask, observed=iso(observed),
                             recorded=iso(now), currency=p["currency"], source="Manueller Quote",
                             contract=[p[k] for k in CONTRACT_FIELDS])
                    inserted = db.execute("INSERT OR IGNORE INTO quotes VALUES(?,?,?)",
                                          (isin, q["observed"], json.dumps(q)))
                    if not inserted.rowcount:
                        old = json.loads(db.execute("SELECT body FROM quotes WHERE isin=? AND observed=?",
                                                    (isin, q["observed"])).fetchone()[0])
                        if (old["bid"], old["ask"]) != (bid, ask) or not self.matching_quote(p, old):
                            raise ValueError("Für diese ISIN und Beobachtungszeit wurde bereits ein anderer Quote gespeichert.")
                        return old
                    return q
            elif action == "import":
                reader = csv.DictReader(io.StringIO(data["csv"].lstrip("\ufeff")))
                if not reader.fieldnames or not set(FIELDS) - {"settlement", "wkn", "last_trade", "url"} <= set(reader.fieldnames):
                    raise ValueError("CSV-Spalten stimmen nicht mit der Exportvorlage überein.")
                return {"count": len([self.add_product(db, row) for row in reader])}
            else:
                raise ValueError("Unbekannte Aktion.")
        return {}

    def export(self):
        with self.connect() as db:
            rows = self.products(db)
        buffer = io.StringIO()
        writer = csv.DictWriter(buffer, FIELDS)
        writer.writeheader()
        writer.writerows(rows)
        return buffer.getvalue()

    def refresh(self, symbols, now):
        key = os.environ.get("TWELVE_DATA_API_KEY")
        if not key:
            return
        bounds = session(now.astimezone(NY).date())
        is_open = bounds and bounds[0] <= now <= bounds[1]+POLL
        interval = POLL if is_open else POLL_CLOSED
        for symbol in symbols:
            with self.connect() as db:
                db.execute("BEGIN IMMEDIATE")
                previous = self.get(db, f"poll:{symbol}", {})
                if previous and now - dt(previous["at"]) < interval:
                    continue
                self.put(db, f"poll:{symbol}", dict(at=iso(now), error=previous.get("error", "")))
            try:
                received = provider(symbol, key)
                if not received:
                    raise ValueError("Keine abgeschlossenen regulären Kerzen.")
                error = ""
            except (OSError, ValueError, KeyError, TypeError):
                received, error = [], "Twelve Data nicht verfügbar oder Antwort ungültig."
            with self.connect() as db:
                db.execute("BEGIN IMMEDIATE")
                db.executemany("INSERT OR REPLACE INTO bars VALUES(?,?,?)",
                               [(symbol, b["end"], json.dumps(b)) for b in received])
                self.put(db, f"poll:{symbol}", dict(at=iso(now), error=error))

    @staticmethod
    def demo_quotes(symbol, stamp):
        return {p["isin"]: dict(isin=p["isin"], bid=.95-(i%3)*.01, ask=1,
                                observed=iso(stamp), source="Replay · synthetischer Quote", currency="EUR")
                for i, p in enumerate(demo_products()) if p["symbol"] == symbol}

    def state(self, mode, clock=None):
        real = clock or datetime.now(UTC)
        if mode == "live":
            with self.connect() as read:
                watch = self.watch(read)
            self.refresh(watch, real)
            real = clock or datetime.now(UTC)
        with self.connect() as db:
            db.execute("BEGIN IMMEDIATE")
            watch, settings, products = self.watch(db), self.settings(db), self.products(db)
            step = self.get(db, "step", 0)
            now = session(REPLAY_DAY)[0] + step * BAR if mode == "replay" else real
            bounds = session(now.astimezone(NY).date())
            market_open = bounds and bounds[0] <= now < bounds[1]
            quotes = self.quote_map(db, now, products)
            active, feeds, series = [], {}, {}
            for symbol in watch:
                if mode == "replay":
                    bars = list(replay(symbol))[:step]
                    status, watermark = "Replay", None
                else:
                    series_all = self.records(db, "SELECT body FROM bars WHERE symbol=? AND end<=? ORDER BY end",
                                              (symbol, iso(now)))
                    bars = [b for b in series_all if dt(b["end"]).astimezone(NY).date() == now.astimezone(NY).date()]
                    pool = products
                    watermark = self.get(db, f"watermark:{symbol}", None)
                    status = self.feed_status(db, symbol, now, market_open, bars)
                last = bars[-1] if bars else None
                display = last or (series_all[-1] if mode == "live" and series_all else None)
                feeds[symbol] = dict(status=status, last=display,
                                     historical=bool(display and (not market_open or not last)),
                                     age=round((now-dt(display["end"])).total_seconds()/60, 1) if display else None)
                series[symbol] = bars
                if mode == "live" and status in ("Live", "Verzögert") and watermark is not None:
                    for signal in rules(bars, settings):
                        at = dt(signal["time"])
                        if (at > dt(watermark) and (self.started_at is None or at >= self.started_at)
                                and now-at <= timedelta(minutes=7)
                                and outcome(signal, bars, now) == "Ausgelöst"):
                            self.snapshot(db, mode, signal, pool, quotes, now, settings)
                if mode == "live" and last and status in ("Live", "Verzögert"):
                    self.put(db, f"watermark:{symbol}", max(watermark or last["end"], last["end"]))
                elif mode == "live" and watermark is None and bounds and (
                        now < bounds[0] + BAR or (not market_open and display)):
                    self.put(db, f"watermark:{symbol}", iso(now))
            history = self.records(db, "SELECT body FROM journal WHERE mode=? ORDER BY time DESC,id",
                                   (mode,))
            for entry in history:
                signal = entry["signal"]
                symbol = signal["symbol"]
                if mode == "replay":
                    relevant = list(replay(symbol))[:step]
                else:
                    relevant = self.records(db, "SELECT body FROM bars WHERE symbol=? AND end>? AND end<=? ORDER BY end",
                                            (symbol, signal["time"], iso(min(now, dt(signal["horizon"])))))
                entry["status"] = outcome(signal, relevant, now)
                entry["performance"] = self.product_performance(db, mode, entry, now)
                if (symbol in series and entry["status"] == "Ausgelöst"
                        and feeds[symbol]["status"] in ("Replay", "Live", "Verzögert")):
                    current = self.demo_quotes(symbol, now) if mode == "replay" else quotes
                    chosen = candidates(signal, demo_products() if mode == "replay" else products,
                                        current, now, settings)
                    active.append(dict(signal=signal, status=entry["status"], products=chosen, priority=priority(signal, now),
                                       costs=self.observed_costs(chosen, settings),
                                       age=round((now-dt(signal["time"])).total_seconds()/60, 1)))
            return dict(mode=mode, now=iso(now), real=iso(real), step=step, watch=watch, symbols=SYMBOLS,
                        settings=settings, products=products, quotes=self.quote_map(db, real, products),
                        active=sorted(active, key=lambda row: priority_key(row["signal"], now), reverse=True), journal=history, feeds=feeds, series=series,
                        key=bool(os.environ.get("TWELVE_DATA_API_KEY")))

    @staticmethod
    def snapshot(db, mode, signal, products, quotes, at, settings):
        chosen, selection = product_selection(signal, products, quotes, at, settings)
        snapshot = dict(signal=signal, products=chosen, settings=settings, decision_time=iso(at),
                        priority=priority(signal, at), selection=selection,
                        costs=Board.observed_costs(chosen, settings))
        db.execute("INSERT OR IGNORE INTO journal VALUES(?,?,?,?)",
                   (mode, signal["id"], signal["time"], json.dumps(snapshot)))

    @staticmethod
    def observed_costs(products, settings):
        return {p["isin"]: costs(p["quote"], settings["budget"], settings["buy_fee"], settings["sell_fee"])
                for p in products if p["fresh"] and p["currency"] == "EUR"}

    def feed_status(self, db, symbol, now, market_open, bars):
        if now.astimezone(NY).year not in HOLIDAYS:
            return "Börsenkalender fehlt"
        if not market_open:
            return "Markt geschlossen"
        if not os.environ.get("TWELVE_DATA_API_KEY"):
            return "Feed nicht konfiguriert"
        poll = self.get(db, f"poll:{symbol}", {})
        if not bars:
            return "Feed nicht verfügbar" if poll.get("error") else "Historie fehlt"
        age = now-dt(bars[-1]["end"])
        if age > timedelta(minutes=7) or poll.get("error"):
            return "Veraltet"
        return "Live" if age <= timedelta(minutes=5, seconds=30) else "Verzögert"

    def ranking_report(self):
        with self.connect() as db:
            watch, settings = self.watch(db), self.settings(db)
            cutoff = (datetime.now(UTC) - timedelta(days=90)).date().isoformat()
            history = self.records(db, "SELECT body FROM bars WHERE end>=? ORDER BY end", (cutoff,))
        return dict(version=RANK_VERSION, symbols=watch, settings=settings,
                    demo=compare_rankings(demo_history(SYMBOLS), settings),
                    market=compare_rankings([bar for bar in history if bar["symbol"] in watch], settings))

    def product_performance(self, db, mode, entry, now):
        if mode == "replay":
            return []
        result = []
        settings, signal = entry["settings"], entry["signal"]
        decision = dt(entry.get("decision_time", signal["time"]))
        horizon = dt(signal["horizon"])
        window = timedelta(minutes=settings["quote_age"])
        for p in entry["products"]:
            if p["currency"] != "EUR":
                continue
            rows = self.records(
                db, "SELECT body FROM quotes WHERE isin=? AND observed>=? AND observed<=? ORDER BY observed",
                (p["isin"], iso(decision), iso(min(now, horizon+window))))
            matching = [q for q in rows if self.matching_quote(p, q)
                        and (not q.get("recorded") or dt(q["recorded"]) <= now)]
            ask = next((q for q in matching if dt(q["observed"]) <= decision+window
                        and dt(q["observed"]) < horizon), None)
            bid = next((q for q in matching if dt(q["observed"]) >= horizon), None)
            if ask is None or bid is None:
                continue
            purchase = costs(ask, settings["budget"], settings["buy_fee"], settings["sell_fee"])
            if not purchase["units"]:
                continue
            proceeds = purchase["units"] * Decimal(str(bid["bid"])) - Decimal(str(settings["sell_fee"]))
            result.append(dict(isin=p["isin"], entry=ask, exit=bid, units=purchase["units"],
                               invested=purchase["invested"], proceeds=float(proceeds),
                               difference=float(proceeds - Decimal(str(purchase["invested"])))))
        return result


def env_file():
    path = Path(".env")
    if path.is_file():
        for line in path.read_text().splitlines():
            key, sep, value = line.partition("=")
            if sep and key.strip() in {"TWELVE_DATA_API_KEY", "TRADING_BOARD_DB", "TRADING_BOARD_PORT",
                                      "TRADING_BOARD_HTTPS_HOST", "TRADING_BOARD_TLS_CERT",
                                      "TRADING_BOARD_TLS_KEY", "TRADING_BOARD_LAN_PASSWORD",
                                      "SCANNER_SEC_CONTACT", "SCANNER_REQUESTS_PER_MINUTE", "SCANNER_DAILY_CREDITS",
                                      "SCANNER_NEWS_MODEL", "SCANNER_NEWS_REVIEW_MODEL", "SCANNER_OLLAMA_URL",
                                      "SWING_TWELVE_EARNINGS", "SWING_LLAMA_SERVER", "SWING_QWEN_GGUF"}:
                os.environ.setdefault(key.strip(), value.strip().strip('\"\''))
