import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from board import Board, demo_products, parse_feed, validate_product
from ranking import compare_rankings, demo_history, forward_return, priority, priority_key, recency_key
from engine import (BAR, DEFAULTS, NY, REPLAY_DAY, UTC, candidates, costs, date, datetime,
                    dt, fresh, iso, outcome, product_selection, replay, rules, session, timedelta)


def test_isin():
    # Test-only identifier in a non-issued country namespace.
    stem = "ZZTEST00001"
    for digit in range(10):
        s = stem + str(digit)
        digits = "".join(str(int(c, 36)) for c in s)
        if sum(sum(map(int, str(int(c)*(1+i%2)))) for i,c in enumerate(reversed(digits))) % 10 == 0:
            return s


def product(**changes):
    values = dict(isin=test_isin(), kind="classic", issuer="Testprodukt", symbol="AAPL",
                  side="Call", strike=190, strike_currency="USD", ratio=.1,
                  expiry="2027-12-31", currency="EUR", confirmed="2026-11-20")
    return dict(values, **changes)


class EngineTests(unittest.TestCase):
    def setUp(self):
        self.bars = list(replay("AAPL"))
        self.start = dt(self.bars[0]["start"])
        self.signal = rules(self.bars, DEFAULTS)[0]
        self.now = dt(self.signal["time"])

    def test_no_lookahead_and_both_directions(self):
        self.assertFalse(rules(self.bars[:6], DEFAULTS))
        self.assertEqual([self.signal], rules(self.bars[:7], DEFAULTS))
        self.assertEqual(self.start+7*BAR, self.now)
        for i in range(len(self.bars)+1):
            self.assertEqual(rules(self.bars[:i], DEFAULTS),
                             [s for s in rules(self.bars, DEFAULTS) if dt(s["time"]) <= self.start+i*BAR])
        self.assertEqual({"Eröffnungsausbruch", "Trendrücksetzer"},
                         {s["rule"] for s in rules(self.bars, DEFAULTS)})
        self.assertEqual({"Put"}, {s["side"] for s in rules(list(replay("NVDA")), DEFAULTS)})
        self.assertFalse(rules(self.bars[1:7], DEFAULTS))

    def test_candidate_only_matches_contract_and_horizon(self):
        base = validate_product(product(), REPLAY_DAY)
        for changed in [dict(symbol="MSFT"), dict(side="Put"), dict(confirmed=""),
                        dict(expiry="2026-11-22"), dict(last_trade="2026-11-23"),
                        dict(expiry="2026-11-27"), dict(confirmed="2026-11-24")]:
            self.assertEqual([], candidates(self.signal, [dict(base, **changed)], {}, self.now, DEFAULTS))
        self.assertEqual(base["isin"], candidates(self.signal,[base],{},self.now,DEFAULTS)[0]["isin"])
        with self.assertRaises(ValueError):
            validate_product(product(kind="knockout"), REPLAY_DAY)

    def test_quote_age_and_comparability(self):
        products = [p for p in demo_products() if p["symbol"]=="AAPL" and p["side"]=="Call"]
        quotes = {p["isin"]:dict(bid=.95-i*.01,ask=1,observed=iso(self.now))
                  for i,p in enumerate(products)}
        self.assertEqual(products[0]["isin"], candidates(self.signal,products,quotes,self.now,DEFAULTS)[0]["isin"])
        quotes[products[0]["isin"]]["observed"]=iso(self.now-timedelta(minutes=3))
        self.assertEqual(products[-1]["isin"], candidates(self.signal,products,quotes,self.now,DEFAULTS)[0]["isin"])
        q = quotes[products[0]["isin"]]
        self.assertTrue(fresh(q, self.now, DEFAULTS))
        self.assertFalse(fresh(q, self.now+timedelta(minutes=3), DEFAULTS))
        self.assertFalse(fresh(q, self.now-timedelta(minutes=4), DEFAULTS))

    def test_costs(self):
        q = dict(bid=.95, ask=1)
        self.assertEqual(dict(units=500, invested=500, remainder=0, proceeds=475,
                              difference=-25, difference_percent=-5, spread=5), costs(q,500,0,0))
        paid = costs(q,500,2,1)
        self.assertEqual((498,472.1,-27.9),(paid["units"],paid["proceeds"],paid["difference"]))
        self.assertEqual(0, costs(q,1,2,1)["units"])

    def test_outcome_ambiguous_and_missing(self):
        next_bar = dict(self.bars[7], high=self.signal["target"]+1, low=self.signal["invalid"]-1)
        self.assertEqual("Uneindeutig",outcome(self.signal,[next_bar],self.now+BAR))
        self.assertEqual("Unbekannt · Datenlücke",outcome(self.signal,[],dt(self.signal["horizon"])))

    def test_ranking_factors_and_chronological_evaluation(self):
        older = dict(self.signal, id="strong", trigger=self.signal["price"]*.995,
                     invalid=self.signal["price"]*.995)
        newer = dict(self.signal, id="weak", time=iso(self.now+BAR),
                     trigger=self.signal["price"]*.9999, invalid=self.signal["price"]*.9999)
        at = self.now+BAR
        self.assertEqual(newer, max((older, newer), key=recency_key))
        self.assertEqual(older, max((older, newer), key=lambda s: priority_key(s, at)))
        self.assertEqual(5, priority(older, at)["age"])
        self.assertLess(priority(older, at)["score"], priority(older, self.now)["score"])
        demo = demo_history(("AAPL","MSFT","NVDA"))
        report = compare_rankings(demo, DEFAULTS)
        early, late = report["windows"]
        self.assertLess(early["end"], late["start"])
        self.assertGreater(late["different"], 0)
        self.assertEqual(early, compare_rankings(
            [dict(b, close=b["close"] * 1.1) if b["end"][:10] >= late["start"] else b for b in demo],
            DEFAULTS)["windows"][0])
        bars = {dt(b["end"]): b for b in self.bars}
        del bars[self.now+BAR]
        self.assertIsNone(forward_return(self.signal, bars, self.now, DEFAULTS))

    def test_product_selection_trace_lists_exclusions_and_cutoff(self):
        products = [dict(p) for p in demo_products() if p["symbol"]=="AAPL"]
        products.append(dict(products[0], isin="FOURTH", expiry="2027-01-20"))
        products.append(dict(products[0], isin="UNVERIFIED", confirmed=""))
        products.append(dict(products[0], isin="EXPENSIVE"))
        q = {"EXPENSIVE": dict(bid=.80,ask=1,observed=iso(self.now))}
        selected, trace = product_selection(self.signal, products, q, self.now, DEFAULTS)
        self.assertEqual(3, len(selected))
        decisions = {p["isin"]:p for p in trace["decisions"]}
        self.assertIn("Außerhalb", decisions["FOURTH"]["reason"])
        self.assertEqual("TR-Bestätigung fehlt", decisions["UNVERIFIED"]["reason"])
        self.assertEqual("Frischer Spread über dem Limit", decisions["EXPENSIVE"]["reason"])
        self.assertEqual(0, decisions["EXPENSIVE"]["quote_age"])

    def test_calendar_and_provider(self):
        early = session(date(2026,11,27))
        self.assertEqual(13, early[1].astimezone(NY).hour)
        self.assertIsNone(session(date(2027,12,24)))
        self.assertEqual(13,session(date(2027,11,26))[1].astimezone(NY).hour)
        self.assertEqual(13,session(date(2026,7,8))[0].hour)
        self.assertEqual(14,early[0].hour)
        row = dict(datetime="2026-11-27 17:55:00",open="358.57001",high="358.76001",
                   low="357.45999",close="358.70001")
        raw = dict(meta=dict(symbol="AAPL",interval="5min",currency="USD",exchange="NASDAQ",
                             mic_code="XNGS",type="Common Stock"),status="ok",values=[
            row,dict(row,datetime="2026-11-27 18:00:00"),dict(row,datetime="2026-11-27 14:25:00")])
        self.assertEqual([],parse_feed("AAPL",raw,early[1]-timedelta(seconds=1)))
        received = parse_feed("AAPL",raw,early[1])
        self.assertEqual([(358.70001,iso(early[1]))],[(b["close"],b["end"]) for b in received])
        with self.assertRaises(ValueError):
            parse_feed("MSFT",raw,early[1])


class StorageTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.path = Path(self.tmp.name) / "board.sqlite3"
        self.board = Board(self.path)

    def test_replay_uses_snapshot_and_survives_restart(self):
        self.board.mutate("product",product())
        for i in range(7):
            self.board.mutate("replay",{})
            state = self.board.state("replay")
        self.assertEqual(1,len(state["active"]))
        self.assertEqual(1,len(state["journal"]))
        old = state["journal"][0]
        self.assertEqual(500,next(iter(old["costs"].values()))["units"])
        self.assertEqual(0, old["priority"]["age"])
        self.assertEqual(6, len(old["selection"]["decisions"]))
        self.board.mutate("settings",dict(DEFAULTS,budget=250,spread=0))
        reopened = Board(self.path)
        again = reopened.state("replay")
        self.assertEqual(old,again["journal"][0])
        self.assertEqual(1,len(again["products"]))
        self.assertEqual([],again["active"][0]["products"])

    def test_manual_quotes_and_atomic_csv(self):
        record = self.board.mutate("product",product())
        observed = datetime.now(UTC)-timedelta(seconds=5)
        q = self.board.mutate("quote",dict(isin=record["isin"],bid=.95,ask=1,observed=iso(observed)))
        self.assertEqual("Manueller Quote",q["source"])
        self.assertEqual(q,self.board.mutate("quote",q))
        with self.assertRaises(ValueError):
            self.board.mutate("quote", dict(q,bid=.90))
        self.assertEqual(q,Board(self.path).state("replay")["quotes"][q["isin"]])
        for bad in [dict(q,bid=1.1),dict(q,observed=iso(observed+timedelta(hours=1)))]:
            with self.assertRaises(ValueError):
                self.board.mutate("quote",bad)
        exported = self.board.export()
        other = Board(Path(self.tmp.name)/"import.sqlite3")
        first = exported.splitlines()[1]
        with self.assertRaises(ValueError):
            other.mutate("import",{"csv":exported+first+"\n"})
        self.assertEqual([],other.state("replay")["products"])
        self.assertEqual({"count":1},other.mutate("import",{"csv":exported}))

    def test_live_new_trigger_and_observed_exit(self):
        self.board.mutate("settings", dict(DEFAULTS, buy_fee=2, sell_fee=1))
        bars = list(replay("AAPL"))
        start = dt(bars[0]["start"])
        self.board.mutate("product", product())
        record = product()
        isin = record["isin"]

        def save_bars(values):
            with self.board.connect() as db:
                db.executemany("INSERT INTO bars VALUES(?,?,?)",
                               [(b["symbol"], b["end"], json.dumps(b)) for b in values])

        def save_quote(stamp, bid):
            q = dict(isin=isin, bid=bid, ask=1, observed=iso(stamp), currency="EUR")
            with self.board.connect() as db:
                db.execute("INSERT INTO quotes VALUES(?,?,?)", (isin, q["observed"], json.dumps(q)))

        with patch.dict(os.environ, {"TWELVE_DATA_API_KEY": "test"}), patch.object(self.board, "refresh"):
            save_bars(bars[:6])
            self.assertEqual([], self.board.state("live", start+6*BAR)["journal"])
            save_quote(start+6*BAR, .95)
            save_bars(bars[6:7])
            triggered = self.board.state("live", start+7*BAR)
            self.assertEqual(isin, triggered["active"][0]["products"][0]["isin"])
            self.assertEqual([], triggered["journal"][0]["performance"])
            snapshot = triggered["journal"][0]["products"]
            save_bars(bars[7:13])
            save_quote(start+13*BAR, .98)
            self.assertEqual([], self.board.state("live", start+13*BAR)["journal"][0]["performance"])
            save_quote(start+7*BAR+timedelta(minutes=1), .94)
            result = self.board.state("live", start+13*BAR)["journal"]
            self.assertEqual(1, len(result))
            self.assertEqual(snapshot, result[0]["products"])
            self.assertEqual(-12.96, result[0]["performance"][0]["difference"])
            self.assertEqual(498, result[0]["performance"][0]["units"])
            self.assertEqual("Ziel erreicht", result[0]["status"])
            self.assertEqual(iso(start+7*BAR+timedelta(minutes=1)), result[0]["performance"][0]["entry"]["observed"])
            self.board.mutate("delete", {"isin":isin})
            self.assertEqual(result, self.board.state("live", start+13*BAR)["journal"])

    def test_live_no_historical_alert_and_stale_status(self):
        bars = list(replay("AAPL"))
        now = dt(bars[6]["end"])+timedelta(seconds=12)
        with patch.dict(os.environ,{"TWELVE_DATA_API_KEY":"test"}), patch.object(self.board,"refresh"):
            with self.board.connect() as db:
                db.executemany("INSERT INTO bars VALUES(?,?,?)",
                               [(b["symbol"],b["end"],json.dumps(b)) for b in bars[:7]])
            as_new = self.board.state("live",now)
            self.assertEqual([],as_new["active"])
            restarted = Board(self.path)
            with patch.object(restarted,"refresh"):
                self.assertEqual([],restarted.state("live",now)["journal"])
                stale = restarted.state("live",now+timedelta(minutes=9))
                self.assertEqual("Veraltet",stale["feeds"]["AAPL"]["status"])


if __name__ == "__main__":
    unittest.main()
