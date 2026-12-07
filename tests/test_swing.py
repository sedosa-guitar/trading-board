import json
from datetime import date, timedelta
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from board import Board, parse_feed
from engine import candle, dt, iso, session
from scan_service import ScanStore
from swing import context_gate, earnings_coverage, exit_event, extended_exit_observations, following_sessions, holding_plan, thesis, timing
from news_context import swing_impact
from nasdaq_quotes import nasdaq_daily
from swing_product import assess_leveraged, factor_holding_estimate
from swing_product import european, scenarios
from swing_premarket import PAPER_PREFIX


class SwingTests(TestCase):
    def setUp(self):
        self.day=date(2026,11,10)
        self.open,_=session(date(2026,11,11))
        self.plan=dict(day=self.day.isoformat(),sign=1,atr=5,stop=95,target=112.5,
                       trigger=100,late=102,change=6,market=1,sector=2)

    def test_nasdaq_daily_fills_cache_without_twelve_data_key(self):
        now = self.open + timedelta(minutes=5)
        previous = "11/10/2026"
        today = "11/11/2026"
        row = dict(open="$99.50", high="$102.00", low="$99.00", close="$101.00", volume="5,400")
        raw = dict(status={"rCode":200}, data=dict(symbol="JPM", tradesTable=dict(
            rows=[dict(row,date=today),dict(row,date=previous)])))
        bars = nasdaq_daily("JPM",now,request=lambda _:raw)
        self.assertEqual([(bar["day"],bar["close"],bar["volume"]) for bar in bars],
                         [("2026-11-10",101,5400)])
        with TemporaryDirectory() as temp:
            board=Board(Path(temp)/"nasdaq.sqlite3")
            store=ScanStore(board)
            store.quotes.key=None
            with patch("scan_service.nasdaq_daily",return_value=bars):
                store.swing_refresh(["JPM"],now)
            with board.connect() as db:
                self.assertEqual([tuple(row) for row in db.execute("SELECT symbol,day FROM swing_daily")],
                                 [("JPM","2026-11-10")])
                self.assertIsNone(board.get(db,"scanner-credits",None))

    def test_live_swing_keeps_price_signal_with_missing_context_and_upcoming_event(self):
        stamp = self.open + timedelta(minutes=5)
        days = [date(2026, 10, 13), *following_sessions(date(2026, 10, 13), 20)]
        event = dict(symbol="*", kind="Makro", day="2026-11-12", title="Fed",
                     first_seen=iso(self.open-timedelta(hours=1)), source="Fixture")
        with TemporaryDirectory() as temp:
            board = Board(Path(temp)/"swing.sqlite3")
            store = ScanStore(board)
            with board.connect() as db:
                rows = []
                for i, day in enumerate(days):
                    price = 100+i
                    data = dict(day=day.isoformat(), symbol="JPM", open=price, high=price+1,
                                low=price-1, close=price, end=iso(session(day)[1]),
                                volume=100, source="Fixture")
                    rows.append(("JPM",day.isoformat(),json.dumps(data)))
                db.executemany("INSERT INTO swing_daily VALUES(?,?,?)", rows)
            store.store_swing_events([dict(event,url="https://example.com/fed")])
            bar = candle(self.open,120,121.5,120,121.1,"Fixture","JPM",stamp)
            with patch.object(store,"group_bars",return_value={(date(2026,11,11),"JPM"):[bar]}):
                state = store.swing_state(load=False,clock=stamp)
            card = next(card for card in state["cards"] if card["symbol"]=="JPM")
            self.assertEqual(card["status"],"Einstiegsbedingung erfüllt")
            self.assertIn("QQQ fehlt",card["entry_checks"]["context_warnings"])
            self.assertIn("Terminrisiko · Fed",card["entry_checks"]["context_warnings"])
            self.assertGreaterEqual(len(state["cards"]),40)

    def test_extended_thresholds_are_observations_with_per_isin_entry_cutoff(self):
        start=self.open-timedelta(hours=1)
        first=dict(candle(start,100,101,93,99,"fixture","AAPL",start+timedelta(minutes=5)),session="premarket")
        later=start+timedelta(minutes=5)
        second=dict(candle(later,100,113,99,112,"fixture","AAPL",later+timedelta(minutes=5)),session="premarket")
        observed=extended_exit_observations(self.plan,[first,second],[
            dict(isin="first",barrier=94,opened=start),
            dict(isin="later",barrier=94,opened=later),
        ])
        self.assertEqual([(row["reason"],row["isin"]) for row in observed],
                         [("Stop berührt",None),("Knockout-Preis berührt","first"),("Ziel berührt",None)])
        self.assertTrue(all(row["session"]=="premarket" and "price" not in row for row in observed))

    def test_premarket_paper_quotes_require_confirmation_and_stay_separate(self):
        now=self.open-timedelta(hours=1)
        key=PAPER_PREFIX+"AAPL|2026-11-10|1"
        card=dict(self.plan,id=key,experimental=True, status="Einstiegsbedingung erfüllt",
                  entry_until=iso(now+timedelta(minutes=5)),signal={"time":iso(now-timedelta(minutes=2))})
        with TemporaryDirectory() as temp:
            store=ScanStore(Board(Path(temp)/"premarket.sqlite3"))
            state=dict(now=iso(now),cards=[],premarket_paper=[card])
            with patch.object(store,"swing_state",return_value=state):
                quote=dict(setup=key,isin="DE000SJ6KR33",phase="entry",bid=.60,ask=.65,fee=1,units=100,
                           observed=iso(now-timedelta(minutes=1)),source="Trade Republic",contract_checked="on")
                with self.assertRaisesRegex(ValueError,"TR-Handelbarkeit"):
                    store.paper_trade(quote)
                store.paper_trade(dict(quote,tradable_checked="on"))
                store.paper_trade(dict(quote,phase="exit",bid=.70,ask=.75,observed=iso(now)))
            report=store.swing_report()
            self.assertEqual(report["paper_by_isin"],[])
            self.assertEqual(report["premarket_paper_by_isin"],[
                dict(isin="DE000SJ6KR33",total=1,measured=1,net=3.)])

    def test_thesis_uses_twenty_past_sessions_and_aligned_peers(self):
        days=following_sessions(date(2026,10,12),21)
        def history(step):
            return {day:dict(close=100+step*i,high=102+step*i,low=98+step*i,
                             end=iso(session(day)[1]),source="fixture") for i,day in enumerate(days)}
        series={"AAPL":history(.4),"MSFT":history(.2),"QQQ":history(.1)}
        plan=thesis("AAPL",days[-1],series)
        self.assertEqual(plan["sign"],1)
        self.assertAlmostEqual(plan["sector"],4)
        self.assertAlmostEqual(plan["market"],2)
        self.assertAlmostEqual(plan["indicators"]["relative_qqq"],6)
        self.assertEqual(plan["indicators"]["rsi_14"],100)
        self.assertIsNone(plan["indicators"]["sma_50"])
        del series["AAPL"][days[9]]
        self.assertIsNone(thesis("AAPL",days[-1],series))

    def test_swing_horizon_and_directional_news(self):
        days=following_sessions(self.day,5)
        plan=dict(self.plan,indicators={"momentum_5":3})
        self.assertEqual(holding_plan(plan,days,[])["hold_days"],5)
        shortened=holding_plan(plan,days,[{"day":days[-1].isoformat()}])
        self.assertEqual((shortened["hold_days"],shortened["end"]),(4,days[3].isoformat()))
        self.assertEqual(holding_plan(dict(plan,sign=-1),days,[])["hold_days"],3)
        headline={"title":"Company cuts its outlook"}
        self.assertEqual(swing_impact(headline,1)["impact"],"Negativ für die Idee")
        self.assertEqual(swing_impact(headline,-1)["impact"],"Positiv für die Idee")

    def test_leveraged_product_rules_use_barrier_and_each_daily_move(self):
        knock_out=assess_leveraged(dict(kind="knockout",side="Call",barrier=98),dict(stop=95),[100])
        self.assertEqual(knock_out["distance"],2)
        self.assertIn("vor oder auf",knock_out["status"])
        bars=[dict(low=98,high=102,close=100,end=iso(self.open+timedelta(minutes=5))),
              dict(low=99,high=101,close=101,end=iso(self.open+timedelta(minutes=10)))]
        for side,barrier in (("Call",98),("Put",102)):
            with self.subTest(side=side):
                assessment=assess_leveraged(dict(kind="knockout",side=side,barrier=barrier),None,[100],bars)
                self.assertEqual(assessment["touch_bar_end"],bars[0]["end"])
                self.assertEqual(assessment["price_at"],bars[1]["end"])
                self.assertGreater(assessment["distance"],0)
        factor=assess_leveraged(dict(kind="factor",side="Call",factor=3),None,[100,110,100,100])
        self.assertEqual(factor["sessions"],3)
        self.assertAlmostEqual(factor["modeled_return"],-5.45454545)
        contract=dict(factor=3,quote={"bid":2},break_even_bid=2.06,units=50)
        for sign,target in ((1,105),(-1,95)):
            estimate=factor_holding_estimate(contract,dict(hold_days=3,sign=sign,current={"price":100},target=target))
            self.assertEqual(estimate["days"],3)
            self.assertAlmostEqual(estimate["break_even_move_pct"],sign,delta=.03)
            self.assertGreater(estimate["target_pnl"],0)

    def test_timing_requires_fresh_confirmation_and_closes_if_overextended(self):
        bar=candle(self.open,99,101,98,100.5,"fixture","AAPL",self.open)
        end=dt(bar["end"])
        self.assertEqual(timing(self.plan,[bar],end)[0],"Einstiegsbedingung erfüllt")
        self.assertEqual(timing(self.plan,[bar],end+timedelta(minutes=9))[0],"Beobachten")
        late=dict(bar,close=102.25)
        self.assertEqual(timing(self.plan,[late],end)[0],"Trade auslassen")

    def test_calendar_cannot_look_ahead_and_archive_requires_opt_in(self):
        e=dict(day="2026-11-13",title="Testtermin",first_seen=iso(self.open+timedelta(days=1)))
        after=date(2026,11,17)
        self.assertIsNone(context_gate(self.plan,[e],[],self.open,after,True)[0])
        later=self.open+timedelta(days=1)
        self.assertIn("Terminrisiko",context_gate(self.plan,[e],[],later,after,True)[0])
        historical=dict(e,public_by=iso(self.open-timedelta(days=1)))
        self.assertIsNone(context_gate(self.plan,[historical],[],self.open,after,True)[0])
        self.assertIn("Terminrisiko",context_gate(self.plan,[historical],[],self.open,after,True,1,True)[0])

    def test_gap_prices_and_ambiguous_bar_in_both_directions(self):
        bar=candle(self.open,91,115,89,104,"fixture","AAPL",self.open)
        event=exit_event(self.plan,[bar],self.open+timedelta(hours=1))
        self.assertEqual((event["reason"],event["price"]),("Stop nach Kurslücke",91))
        self.assertIsNone(exit_event(self.plan,[dict(bar,open=100)],self.open+timedelta(hours=1))["price"])
        short=dict(self.plan,sign=-1,stop=105,target=87.5)
        self.assertEqual(exit_event(short,[dict(bar,open=110)],self.open+timedelta(hours=1))["price"],110)

    def test_public_news_stays_separate_and_is_deduplicated(self):
        event=dict(title="NVIDIA veröffentlicht Quartalszahlen",company="NVIDIA",important=True,
                   publication_date=self.open.date().isoformat(),
                   public_by=iso(self.open+timedelta(hours=1)))
        horizon=date(2026,11,17)
        after=self.open+timedelta(hours=2)
        self.assertEqual(context_gate(self.plan,[],[event],after,horizon,True)[2],[])
        self.assertEqual(context_gate(self.plan,[],[event],self.open,horizon,True,2,True)[2],[])
        reason,_,news=context_gate(self.plan,[],[event,dict(event)],after,horizon,True,2,True)
        self.assertIn("Unternehmensmeldung",reason)
        self.assertEqual(news,[event])

    def test_earnings_coverage_requires_fresh_as_of_horizon(self):
        through=date(2026,11,17)
        past=self.open-timedelta(hours=12)
        self.assertEqual(earnings_coverage([(past,through)],self.open,through),(True,past))
        for stamp,end in ((self.open+timedelta(minutes=1),through),
                          (self.open-timedelta(hours=25),through),
                          (past,through-timedelta(days=1))):
            self.assertEqual(earnings_coverage([(stamp,end)],self.open,through),(False,None))

    def test_product_scenarios_with_assumptions_and_missing_quotes(self):
        now=self.open
        expiry=(now.date()+timedelta(days=60)).isoformat()
        model_value=european(100,104,60/365,.35,True,.03)*.1/1.15
        quote=dict(bid=model_value-.01,ask=model_value+.01,observed=iso(now))
        product=dict(quote=quote,currency="EUR",strike_currency="USD",strike=104,ratio=.1,expiry=expiry,last_trade=expiry)
        plan=dict(self.plan,current={"price":100},price_at=iso(now))
        result=scenarios(plan,product,now,500,1,1,1.15)
        self.assertEqual(len(result["cases"]),12)
        self.assertAlmostEqual(result["implied_vol"],.35)
        self.assertEqual(result["immediate_cost"],round(result["units"]*.02+2,2))
        self.assertLess(result["cases"][1]["pnl"],result["cases"][0]["pnl"])
        self.assertEqual(scenarios(plan,product,now+timedelta(minutes=6),500,1,1,1.15)["cases"],[])
        end=following_sessions(date.fromisoformat(plan["day"]),3)[-1].isoformat()
        short_plan=dict(plan,hold_days=3,end=end)
        short_product=dict(product,last_trade=following_sessions(date.fromisoformat(end),1)[0].isoformat())
        cases=scenarios(short_plan,short_product,now,500,1,1,1.15)["cases"]
        self.assertEqual(len(cases),6)
        self.assertEqual({(row["days"],row["exit_day"]) for row in cases},{(3,end)})
        self.assertEqual(scenarios(short_plan,dict(short_product,last_trade=end),now,500,1,1,1.15)["cases"],[])

    def test_provider_daily_waits_for_completion(self):
        day=self.open.date()
        raw=dict(status="ok",meta=dict(symbol="AAPL",exchange="NASDAQ",currency="USD",
            interval="1day",mic_code="XNGS",type="Common Stock"),
            values=[dict(datetime=day.isoformat(),open="100",high="101",low="99",close="100")])
        end=session(day)[1]
        self.assertEqual(parse_feed("AAPL",raw,end,"1day"),[])
        self.assertEqual(parse_feed("AAPL",raw,end+timedelta(minutes=5),"1day")[0]["close"],100)

    def test_swing_paper_round_trip_preserves_quotes_and_fees(self):
        now=self.open+timedelta(minutes=10)
        key="swing-v1|AAPL|2026-11-10|1"
        idea=dict(self.plan,id=key,status="Einstiegsbedingung erfüllt",
                  signal={"time":iso(now-timedelta(minutes=3))})
        with TemporaryDirectory() as temp:
            store=ScanStore(Board(Path(temp)/"swing.sqlite3"))
            with patch.object(store,"swing_state",return_value={"now":iso(now),"cards":[idea]}):
                quote=dict(setup=key,isin="DE000SJ6KR33",phase="entry",bid=.6,ask=.65,
                           observed=iso(now-timedelta(minutes=2)),fee=1,units=100,
                           source="Test",contract_checked="on")
                store.paper_trade(quote)
                waiting=store.swing_journal()["entries"][0]
                self.assertEqual(waiting["kind"],"paper")
                self.assertIsNone(waiting["data"]["pnl"])
                quote.update(phase="exit",observed=iso(now),bid=.5,ask=.55)
                with self.assertRaisesRegex(ValueError,"nach dem Paper-Einstieg"):
                    store.paper_trade(dict(quote,isin="DE000HM6Z994"))
                store.paper_trade(quote)
            with store.board.connect() as db:
                trade=store.paper_ledger(db)[key][0]
            self.assertEqual(trade["pnl"],-17)
            self.assertEqual(store.swing_journal()["entries"][0]["data"]["pnl"],-17)
            self.assertEqual(store.swing_report()["paper_by_isin"],
                             [dict(isin="DE000SJ6KR33",total=1,measured=1,net=-17)])

    def test_issuer_history_deduplicates_and_ignores_stale_quotes(self):
        now=self.open
        with TemporaryDirectory() as temp:
            store=ScanStore(Board(Path(temp)/"swing.sqlite3"))
            quote=dict(bid=.6,ask=.65,observed=iso(now),source="Testemittent")
            product=dict(isin="DE000SJ6KR33",currency="EUR",quote=quote)
            store.record_swing_issuer_quotes("swing", [product], now)
            store.record_swing_issuer_quotes("swing", [product], now+timedelta(minutes=1))
            self.assertEqual(len(product["quote_history"]),1)
            self.assertEqual(product["quote_history"][0]["received"],iso(now))
            stale=dict(product,quote=dict(quote,observed=iso(now-timedelta(minutes=10))))
            store.record_swing_issuer_quotes("anderes-setup", [stale], now)
            self.assertEqual(stale["quote_history"],[])
