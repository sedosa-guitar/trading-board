import tempfile
import unittest
from pathlib import Path

from board import Board
from engine import BAR, UTC, candle, date, datetime, dt, iso, session, timedelta
from scan_service import ScanStore, report_window
from scanner import DEFAULTS, ENTRY, EXIT, EXPIRED, OBSERVE, scan_session


def build(moves, symbol="AAPL"):
    start,_=session(date(2026,11,23))
    bars=[]
    previous=100
    for i,price in enumerate(moves):
        bar=candle(start+i*BAR,previous,max(previous,price)+.05,min(previous,price)-.05,price,"Test",symbol,start+(i+1)*BAR)
        bar.update(volume=100, venue="XNGS")
        bars.append(bar)
        previous=price
    return bars


OPEN = [100,100.08,99.98,100.1,100,100.08,100.14]
BULL = OPEN+[100.4,100.6,100.8,101,101.2,101.3,101.4]


def selected(bars, side="Call", cfg=None, clock=None):
    return next(p for p in scan_session(bars[0]["symbol"],bars,clock or dt(bars[-1]["end"]),cfg) if p["side"]==side)


class ScannerTests(unittest.TestCase):
    def test_point_in_time_and_both_directions(self):
        for side,values in [("Call",BULL),("Put",[200-v for v in BULL])]:
            bars=build(values)
            before=selected(bars[:7],side)
            self.assertEqual(OBSERVE,before["status"])
            self.assertIsNone(before["entry"])
            self.assertEqual(before,selected(bars,side,clock=dt(bars[6]["end"])))
            entry=selected(bars[:8],side)
            self.assertEqual(ENTRY,entry["status"])
            terminal=selected(bars,side)
            self.assertEqual(before["id"],terminal["id"])
            self.assertEqual(EXIT,terminal["status"])
            self.assertEqual("Ziel im Basiswert",terminal["exit"]["reason"])
            self.assertEqual("steigend" if side=="Call" else "fallend",terminal["expectation"])

    def test_false_breakout_and_same_candle_ambiguity(self):
        bars=build(BULL[:8]+[99.6])
        self.assertEqual("Stop im Basiswert",selected(bars)["exit"]["reason"])
        bars[-1]["high"]=102
        ambiguous=selected(bars)
        self.assertIn("Mehrdeutig",ambiguous["exit"]["reason"])
        self.assertIsNone(ambiguous["exit"]["price"])

    def test_expired_and_no_signal(self):
        bars=build(OPEN+[100.14]*15)
        self.assertEqual(EXPIRED,selected(bars)["status"])
        before=build([100]*16)
        self.assertEqual([],scan_session("AAPL",before,dt(before[-1]["end"]),
                                        dict(DEFAULTS,proximity_atr=.1)))
        before=build(BULL)
        for bar in before:
            bar["volume"]=None
        self.assertIsNone(selected(before,cfg=dict(DEFAULTS,require_volume=True))["entry"])

    def test_missing_bar_cannot_confirm_later_trigger(self):
        bars=build(BULL)
        del bars[7]
        self.assertIsNone(selected(bars)["entry"])
        self.assertEqual(EXPIRED,selected(bars)["status"])

    def test_report_separates_measured_and_unobserved_returns(self):
        bars=build(BULL[:8]+[99.6])
        day=dt(bars[0]["end"]).date()
        report=report_window({(day,"AAPL"):bars},[day],DEFAULTS)
        self.assertEqual(1,report["losses"])
        self.assertGreater(report["drawdown"],0)


class PriceSource:
    name="Test"
    key="test"
    description="Test"
    per_minute=1
    per_day=10

    def acquire(self,symbol):
        return build(BULL[:8],symbol)


class ScanStoreTests(unittest.TestCase):
    def setUp(self):
        folder=tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.board=Board(Path(folder.name)/"scanner.sqlite3")
        self.scanner=ScanStore(self.board,quotes=PriceSource())
        self.now=dt(build(BULL[:8])[-1]["end"])

    def set_config(self,symbols):
        self.scanner.configure(dict(DEFAULTS,symbols=symbols))

    def test_confirmed_nebius_warrant_and_manual_quote_reach_swing_review(self):
        now=datetime.now(UTC)
        isin="DE000HM6Z994"
        expiry=(now.date()+timedelta(days=180)).isoformat()
        self.board.mutate("product",dict(isin=isin,wkn="HM6Z99",symbol="nbis",kind="classic",side="Call",
            issuer="HSBC",currency="EUR",strike_currency="USD",strike=380,ratio=.1,expiry=expiry,last_trade=expiry))
        self.board.mutate("confirm",{"isin":isin})
        self.board.mutate("quote",dict(isin=isin,bid=1.5,ask=1.6,observed=iso(now)))
        self.assertIn("NBIS",{card["symbol"] for card in self.scanner.swing_state(load=False)["cards"]})
        self.scanner.catalogs=[lambda _:dict(issuer="Fixture",status="unsupported",results=[])]
        plan=dict(id="fixture",symbol="NBIS",sign=1,current={"price":150},end=(now.date()+timedelta(days=8)).isoformat())
        self.scanner.swing_state=lambda **_:dict(cards=[plan])
        result=self.scanner.swing_products({"id":"fixture"})["results"][0]
        self.assertEqual((result["isin"],result["quote"]["ask"],result["selection_reason"]),
                         (isin,1.6,"Frischer Kurs und persönlich in TR bestätigt"))
        self.assertGreater(result["swing_model"]["immediate_cost"],0)
        self.assertEqual(self.scanner.swing_journal()["entries"][0]["data"]["results"][0]["isin"],isin)

    def test_watched_isin_adds_underlying_to_scan_until_removed(self):
        self.set_config(["AAPL"])
        self.scanner.watch_instrument(dict(isin="us0378331005",symbol="intu",kind="knockout",side="Put"))
        store=ScanStore(self.board,quotes=PriceSource())
        state=store.scanner_state(load=False,clock=self.now)
        self.assertEqual(state["symbols"],["AAPL","INTU"])
        self.assertEqual(state["instruments"],[dict(isin="US0378331005",symbol="INTU",kind="knockout",side="Put")])
        swing_state=store.swing_state(load=False,clock=self.now)
        self.assertIn("INTU",{card["symbol"] for card in swing_state["cards"]})
        self.assertEqual(swing_state["instruments"][0]["isin"],state["instruments"][0]["isin"])
        self.assertIn("Schwelle",swing_state["instruments"][0]["assessment"]["status"])
        with self.assertRaisesRegex(ValueError,"Prüfziffer"):
            store.watch_instrument(dict(isin="US0378331006",symbol="INTU",kind="factor",side="Call"))
        store.watch_instrument(dict(isin="US0378331005",remove=True))
        state=store.scanner_state(load=False,clock=self.now)
        self.assertEqual(state["symbols"],["AAPL"])
        self.assertEqual(state["instruments"],[])

    def test_wkn_lookup_distinguishes_known_product_from_calculated_isin(self):
        known=self.scanner.lookup_wkn({"wkn":"hm6z8v"})
        self.assertEqual(known,dict(isin="DE000HM6Z8V8",symbol="NBIS",side="Call",kind="warrant",verified=True))
        self.assertEqual(self.scanner.lookup_wkn({"wkn":"HM6Z99"}),dict(isin="DE000HM6Z994",symbol="NBIS",side="Call",kind="warrant",verified=True))
        self.assertEqual(self.scanner.lookup_wkn({"wkn":"716460"}),dict(isin="DE0007164600",verified=False))

    def test_universe_partial_limit_and_full_pass(self):
        self.set_config(["AAPL","AMZN"])
        first=self.scanner.scanner_state(clock=self.now)
        self.assertEqual((2,1,["AMZN"]), (first["planned"],first["evaluated"],first["circuit"]))
        same=self.scanner.scanner_state(clock=self.now)
        self.assertEqual(first["circuit"],same["circuit"])
        second=self.scanner.scanner_state(clock=self.now+timedelta(minutes=1))
        self.assertEqual((2,2,[]), (second["planned"],second["evaluated"],second["circuit"]))
        self.assertIsNotNone(second["completed"])
        self.assertEqual({"AAPL","AMZN"},{p["symbol"] for p in second["plans"]})

    def test_opening_progress_separates_first_bar_from_signal_data(self):
        self.set_config(["AAPL"])
        opening=self.now-timedelta(minutes=40)
        before=self.scanner.scanner_state(clock=opening+timedelta(minutes=4))
        self.assertEqual(before["status"]["AAPL"]["session_bars"],0)
        self.assertEqual(dt(before["session"]["first_bar"]),opening+timedelta(minutes=5))
        self.assertEqual(dt(before["session"]["minimum_data_at"]),opening+timedelta(minutes=35))
        with self.board.connect() as db:
            self.assertEqual(self.board.get(db,"scanner-credits",{}),{})
        first=self.scanner.scanner_state(clock=opening+timedelta(minutes=5))
        self.assertEqual(first["status"]["AAPL"]["session_bars"],1)
        self.assertEqual(first["plans"],[])

    def test_staleness_and_restart_do_not_unlock_catalog(self):
        self.set_config(["AAPL"])
        active=self.scanner.scanner_state(clock=self.now)
        self.assertTrue(any(p["fresh_entry"] for p in active["plans"]))
        old=self.scanner.scanner_state(load=False,clock=self.now+timedelta(minutes=10))["plans"]
        self.assertTrue(old[0]["closed_entry"])
        self.assertFalse(old[0]["fresh_entry"])
        restarted=Board(self.board.path,self.now+timedelta(minutes=1))
        state=ScanStore(restarted,quotes=PriceSource()).scanner_state(load=False,clock=self.now+timedelta(minutes=1))
        self.assertFalse(any(p["fresh_entry"] for p in state["plans"]))

    def test_bundled_real_example_without_market_data(self):
        start=self.scanner.playback({})
        self.assertTrue(start["choice"]["example"])
        self.assertEqual(("AAPL",1,[]),(start["choice"]["symbol"],start["step"],start["plans"]))
        observed=self.scanner.playback(dict(session=start["choice"]["id"],step=7))
        self.assertTrue(any(p["status"]==OBSERVE for p in observed["plans"]))
        exit=self.scanner.playback(dict(session=start["choice"]["id"],step=8,next_exit=True))
        self.assertTrue(any(p["exit"] and p["entry"] and p["exit"]["reason"]=="Zeitlimit" for p in exit["plans"]))
        full=self.scanner.playback(dict(session=start["choice"]["id"],full=True))
        self.assertEqual((78,78,True),(full["step"],full["total"],full["complete"]))
        self.assertEqual(full["scheduled_close"],full["now"])
        self.assertLess(exit["step"],full["step"])

    def test_manual_mark_does_not_change_observed_execution_and_follows_exit(self):
        from unittest.mock import patch
        self.set_config(["AAPL"])
        state=self.scanner.scanner_state(clock=self.now)
        plan=next(p for p in state["plans"] if p["status"]==ENTRY)
        with patch.object(self.scanner,"scanner_state",return_value=state):
            self.scanner.save_mark(dict(id=plan["id"],price=.98,instrument="TEST00000001",currency="EUR"))
            with self.assertRaises(ValueError):
                self.scanner.save_mark(dict(id=plan["id"],price=1,instrument="TEST00000001",currency="EUR"))
        candle_list=build(BULL)
        with self.board.connect() as db:
            import json
            db.executemany("INSERT OR REPLACE INTO bars VALUES(?,?,?)",
                [(bar["symbol"],bar["end"],json.dumps(bar)) for bar in candle_list])
        self.scanner.watch(dict(symbols=[]))
        self.scanner.configure(dict(DEFAULTS,symbols=["AAPL"],watch_only=True))
        result=self.scanner.scanner_state(load=False,clock=dt(candle_list[-1]["end"]))
        p=next(p for p in result["plans"] if p["id"]==plan["id"])
        self.assertEqual(EXIT,p["status"])
        self.assertEqual(.98,p["manual"]["price"])
        self.assertEqual(plan["entry"]["price"],p["entry"]["price"])

    def test_catalog_direction_guard_and_isin_deduplication(self):
        from unittest.mock import patch
        self.set_config(["AAPL"])
        state=self.scanner.scanner_state(clock=self.now)
        put=dict(id="short",fresh_entry=True,symbol="AAPL",side="Put",currency="USD")
        def catalog(data):
            self.assertEqual("Put",data["side"])
            product=dict(isin="ONE",side="Put",symbol="AAPL",distance_pct=2,days=30,quote=None)
            return dict(issuer="Fixture",status="ok",results=[product,dict(product,isin="WRONG",side="Call")])
        self.scanner.catalogs=[catalog,catalog]
        with patch.object(self.scanner,"scanner_state",return_value=dict(state,plans=[put])):
            result=self.scanner.products(dict(id="short",min_days=14,max_days=120,distance=10))
            self.assertEqual(["ONE"],[p["isin"] for p in result["results"]])
            self.assertEqual("not_active",self.scanner.products(dict(id="missing"))["status"])
