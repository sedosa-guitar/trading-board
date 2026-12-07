import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from board import Board
from crypto_paper import HOUR, apply_snapshot, fill
from crypto_gap import FEE, KRAKEN_FX_FEE, GapMonitor, compare_venues, evaluate, follow_up, spot_conversion, triangle_conversion, triangle_step
from crypto_funding_gap import common_size, funding_difference, funding_pair
from crypto_stream import SYMBOLS, fresh_books, update_quotes
from crypto_carry import FX_FEE, PERP_FEE, carry_estimate, funding_weeks, wrapped_spot_markets


class CryptoPaperTests(unittest.TestCase):
    def test_fx_stream_rejects_stale_and_unsynchronized_books(self):
        now=datetime(2026,12,1,20,tzinfo=timezone.utc)
        def packet(symbol,time):
            return dict(channel="ticker",data=[dict(symbol=symbol,timestamp=time.isoformat(),
                        bid=1,ask=1.01,bid_qty=10,ask_qty=9)])
        quotes={}
        for symbol in SYMBOLS:
            self.assertTrue(update_quotes(quotes,packet(symbol,now),now))
        fx=("EURUSD","USDCUSD","USDCEUR")
        self.assertIsNotNone(fresh_books(quotes,now,fx))
        update_quotes(quotes,packet("EUR/USD",now+timedelta(seconds=1.5)),now+timedelta(seconds=1.5))
        self.assertIsNone(fresh_books(quotes,now+timedelta(seconds=1.5),fx))
        self.assertIsNotNone(fresh_books(quotes,now+timedelta(seconds=1.5),("XBTEUR","ETHEUR","ETHXBT")))
        self.assertFalse(update_quotes(quotes,packet("USDC/EUR",now),now+timedelta(seconds=3)))
        self.assertNotIn("USDCEUR",quotes)
    def test_spot_conversion_rounds_quantity_and_respects_both_minima(self):
        levels=[[3,100]]
        rules=dict(min_units=.1,min_cost=.4,decimals=2,status="online")
        received, unspent=spot_conversion(1,levels,True,rules)
        self.assertAlmostEqual(received,.33)
        self.assertAlmostEqual(unspent,.01)
        self.assertAlmostEqual(triangle_conversion(10,"USDCEUR",[[1,100]],False,None)[0],10*(1-KRAKEN_FX_FEE))
        with self.assertRaisesRegex(ValueError,"minimum order value"):
            spot_conversion(.12,levels,False,rules)
        with self.assertRaisesRegex(ValueError,"minimum size"):
            spot_conversion(.09,levels,False,rules)

    def test_perp_funding_difference_aligns_hours_and_checks_both_directions(self):
        end=100*HOUR
        hours=range(end-23*HOUR,end+1,HOUR)
        hl=[dict(time=t,fundingRate="0.0001") for t in hours]
        dydx=[dict(effectiveAt=datetime.fromtimestamp(t/1000,timezone.utc).isoformat(),rate="0.00002",price="100") for t in hours]
        spread=funding_difference(hl,dydx,end)
        self.assertAlmostEqual(spread,24*.00008*100)
        with self.assertRaises(KeyError):
            funding_difference(hl,dydx[:10]+dydx[11:],end)
        book=lambda price: {"asks":[[price,1000]],"bids":[[price,1000]]}
        rows=funding_pair("BTC",book(100),book(100),spread,book(1),.01,.003)
        self.assertEqual(common_size(.499,.01,.003),.48)
        self.assertEqual(rows[0]["units"],.48)
        self.assertGreater(rows[0]["funding_eur"],0)
        self.assertLess(rows[1]["funding_eur"],0)
        converging=funding_pair("BTC",book(102),book(100),0,book(1),.01,.003)[0]
        self.assertAlmostEqual(converging["basis_usdc"],2)
        self.assertGreater(converging["convergence_eur"],converging["net_eur"])

    def test_carry_requires_funding_above_roundtrip_costs(self):
        book=lambda price: {"asks":[[price,1000]],"bids":[[price,1000]]}
        estimate=carry_estimate(book(100),book(100),[.00001]*24,100,book(1))
        self.assertAlmostEqual(estimate["cost_eur"],100-(100/(1+FX_FEE)-estimate["units"]*200*(FEE+PERP_FEE))*(1-FX_FEE))
        self.assertLess(estimate["net_eur"],0)
        self.assertLess(estimate["stressed_eur"],estimate["net_eur"])

    def test_wrapped_pair_uses_market_index_not_token_index(self):
        meta=dict(tokens=[dict(index=0,name="USDC"),dict(index=12,name="UBTC")],
                  universe=[dict(index=42,tokens=[12,0]),dict(index=43,tokens=[0,12])])
        self.assertEqual(wrapped_spot_markets(meta),{"BTC":"@42"})

    def test_funding_weeks_do_not_overlap_or_impute_missing_hours(self):
        last=700*HOUR
        data={stamp:.00001 for stamp in range(last-671*HOUR,last+1,HOUR)}
        del data[last-200*HOUR]
        weeks=funding_weeks(data,last)
        self.assertEqual([len(rates) if rates else None for _,_,rates in weeks],[168,None,168,168])
        self.assertTrue(all(newer[0]-older[1]==HOUR for newer,older in zip(weeks,weeks[1:])))

    def test_round_trip_marks_both_legs_and_deducts_fees(self):
        bar = 100 * HOUR
        now = bar + 60_000
        times = list(range(bar - 49 * HOUR, bar, HOUR))
        btc = {stamp: 100 + 2 * (index % 2) for index, stamp in enumerate(times)}
        snapshot = dict(
            closes={"BTC": btc, "ETH": dict.fromkeys(times, 100.)},
            books={coin: dict(bid=[dict(px=99, sz=1)], ask=[dict(px=101, sz=1)], time=now)
                   for coin in ("BTC", "ETH")},
            fx=dict(bid=1, ask=1), funding={"BTC": [], "ETH": []})
        btc[times[-1]] = 98
        state = dict(enabled=True, cash=100., position=None, trades=[])
        apply_snapshot(state, snapshot, now)
        position = state["position"]
        self.assertEqual(position["legs"]["BTC"]["sign"], 1)
        self.assertEqual(position["legs"]["BTC"]["price"], 101)
        self.assertEqual(position["legs"]["ETH"]["sign"], -1)
        self.assertEqual(position["legs"]["ETH"]["price"], 99)

        state["enabled"] = False
        btc[times[-1]] = 101
        apply_snapshot(state, snapshot, now + 60_000)
        self.assertIsNone(state["position"])
        trade = state["trades"][0]
        self.assertEqual(trade["exit"]["BTC"]["price"], 99)
        self.assertEqual(trade["exit"]["ETH"]["price"], 101)
        fees = sum(leg["fee"] for leg in trade["legs"].values()) + sum(leg["fee"] for leg in trade["exit"].values())
        expected = -2 * sum(leg["units"] for leg in trade["legs"].values()) - fees
        self.assertAlmostEqual(trade["pnl_eur"], expected)
        self.assertFalse(state["enabled"])

    def test_visible_depth_must_cover_the_full_leg(self):
        with self.assertRaisesRegex(ValueError, "liquidity"):
            fill([dict(px=100, sz=.01)], amount=40)

    def test_gap_counts_three_fees_and_uses_both_sides_of_books(self):
        books = {pair: {"asks": [[ask,1000]], "bids": [[bid,1000]]}
                 for pair,ask,bid in (("XBTEUR",100,99),("ETHXBT",.5,.49),("ETHEUR",51,50.2))}
        forward, reverse, *usdc = evaluate(books)
        self.assertEqual(len(usdc),6)
        self.assertTrue(all(row["net_eur"] is None for row in usdc))
        self.assertAlmostEqual(forward["gross_eur"],100.4)
        self.assertAlmostEqual(forward["net_eur"],100.4*(1-FEE)/(1+FEE)**2)
        self.assertLess(forward["delta_eur"],0)
        self.assertLess(reverse["delta_eur"],0)

    def test_fx_triangle_applies_lower_rate_to_all_three_conversions(self):
        books={pair:{"asks":[[1,1000]],"bids":[[1,1000]]} for pair in ("EURUSD","USDCUSD","USDCEUR")}
        forward,reverse=evaluate(books)[-2:]
        self.assertAlmostEqual(forward["net_eur"],100*(1-KRAKEN_FX_FEE)**2/(1+KRAKEN_FX_FEE))
        self.assertAlmostEqual(reverse["net_eur"],100*(1-KRAKEN_FX_FEE)/(1+KRAKEN_FX_FEE)**2)

    def test_cross_venue_values_same_coin_quantity_and_two_fees(self):
        kraken={"XBTEUR":{"asks":[[100,1]],"bids":[[99,1]]}}
        coinbase={"BTC":{"asks":[[103,1]],"bids":[[102,1]]}}
        buy_kraken,buy_coinbase,*_=compare_venues(kraken,coinbase)
        self.assertAlmostEqual(buy_kraken["delta_eur"],50*.994-50/102*100*(1+FEE))
        self.assertLessEqual(buy_kraken["budget_eur"],50)
        self.assertLessEqual(buy_kraken["inventory_eur"],50)
        self.assertAlmostEqual(buy_kraken["delta_eur"],buy_kraken["gross_gap_eur"]-buy_kraken["fees_eur"])
        self.assertGreater(buy_kraken["delta_eur"],0)
        self.assertLess(buy_coinbase["delta_eur"],0)
        now=datetime(2026,12,1,20,tzinfo=timezone.utc)
        candidate=dict(buy_kraken,as_of=now.isoformat())
        worse={"BTC":{"bids":[[99,1]]}}
        checked=follow_up(candidate,kraken,worse,now+timedelta(seconds=10))
        self.assertAlmostEqual(checked["follow_up_eur"],candidate["units"]*99*.994-candidate["budget_eur"])
        self.assertLess(checked["follow_up_eur"],0)
        self.assertIsNone(follow_up(candidate,kraken,worse,now+timedelta(seconds=31))["follow_up_eur"])

    def test_triangle_reprices_each_step_and_reports_unfilled_inventory(self):
        books = {pair: {"asks": [[ask,1000]], "bids": [[bid,1000]]}
                 for pair,ask,bid in (("XBTEUR",100,99),("ETHXBT",.5,.49),("ETHEUR",53,52))}
        now=datetime(2026,12,1,20,tzinfo=timezone.utc)
        rows=evaluate(books)
        first=triangle_step(None,rows,books,now)
        self.assertEqual((first["currency"],first["status"]),("BTC","Zwischenbestand"))
        self.assertGreater(first["estimate_eur"],0)
        missing=triangle_step(first,rows,{},now+timedelta(seconds=10))
        self.assertEqual(missing["currency"],"BTC")
        self.assertIsNone(missing["delta_eur"])
        recovered=triangle_step(missing,rows,{"XBTEUR":books["XBTEUR"]},now+timedelta(seconds=20))
        self.assertEqual((recovered["currency"],recovered["status"]),("EUR","Abbruch mit Rücktausch"))
        self.assertAlmostEqual(recovered["delta_eur"],first["amount"]*99*(1-FEE)-100)
        second=triangle_step(first,rows,books,now+timedelta(seconds=10))
        self.assertEqual(second["currency"],"ETH")
        worse=dict(books, ETHEUR={"bids":[[49,1000]]})
        final=triangle_step(second,rows,worse,now+timedelta(seconds=20))
        self.assertEqual((final["currency"],len(final["steps"])),("EUR",3))
        self.assertLess(final["delta_eur"],0)

    def test_gap_monitor_records_route_results_and_closed_trial_separately(self):
        now=datetime(2026,12,1,20,tzinfo=timezone.utc)
        route=dict(route="EUR → BTC → ETH → EUR",delta_eur=.15)
        with TemporaryDirectory() as folder:
            path=Path(folder)/"monitor.db"
            monitor=GapMonitor(Board(path))
            monitor.control({"enabled":True})
            for index, outcome in enumerate((None,-.12)):
                stamp=(now+timedelta(seconds=index*10)).isoformat()
                status="Orderbuch für den nächsten Tausch reicht nicht aus" if outcome is None else "Runde abgeschlossen"
                with patch("crypto_gap.scan_gap",return_value=dict(as_of=stamp,routes=[route],cross_routes=[],
                        triangle_step=dict(route=route["route"],status=status,delta_eur=outcome))):
                    monitor.tick()
            state=GapMonitor(Board(path)).state()
            self.assertEqual(state["route_stats"][route["route"]]["positive"],2)
            self.assertEqual(state["triangle_incomplete"],1)
            self.assertEqual(state["triangle_completed"],1)
            self.assertEqual(state["triangle_net_eur"],-.12)
            self.assertLess(state["first_sample_at"],state["last_sample_at"])
