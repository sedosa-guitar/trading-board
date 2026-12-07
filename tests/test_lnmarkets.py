from datetime import datetime, timedelta, timezone
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from board import Board
from ln_replay import simulation
from lnmarkets import LnPaper, execution_quote, funding_btc, inverse_pnl


class LnMarketsTests(TestCase):
    def setUp(self):
        self.now=datetime(2026,12,2,12,tzinfo=timezone.utc)

    def test_quantity_bucket_and_staleness(self):
        raw=dict(time=self.now.isoformat(),mark=60000,fundingRate=.0001,
                 fundingTime=(self.now+timedelta(hours=4)).isoformat(),prices=[
                     dict(minSize=0,maxSize=1000,bidPrice=59999,askPrice=60001),
                     dict(minSize=1000,maxSize=10000,bidPrice=59998,askPrice=60002)])
        self.assertEqual(execution_quote(raw,1000,self.now)["ask"],60002)
        with self.assertRaisesRegex(ValueError,"veraltet"):
            execution_quote(raw,54,self.now+timedelta(seconds=31))

    def test_paper_round_trip_and_duplicate_signal(self):
        signal=dict(action="Einstieg prüfen",sign=1,trigger=60000,target=62000,stop=59000,
                    signal_at=self.now.isoformat())
        quote=dict(bid=60000,ask=60001,quantity=50,
                   funding_at=(self.now+timedelta(hours=4)).isoformat())
        fx=dict(bid=55000,ask=55001)
        opened=dict(signal=signal,quote=quote,as_of=self.now.isoformat(),btc_eur=fx)
        exited=dict(opened,as_of=(self.now+timedelta(hours=8)).isoformat(),
                    quote=dict(quote,bid=62000,ask=62001))
        with TemporaryDirectory() as temp:
            path=Path(temp)/"paper.sqlite3"
            paper=LnPaper(Board(path))
            entry=dict(action="entry",signal_at=signal["signal_at"])
            with patch("lnmarkets.market_snapshot",return_value=dict(opened)):
                position=paper.change(entry)["account"]["position"]
                with self.assertRaises(ValueError):
                    paper.change(entry)
            funding=funding_btc(50,1,.0001,61000)
            with patch("lnmarkets.market_snapshot",return_value=dict(exited)), patch(
                    "lnmarkets.settlement_rows",return_value=[dict(btc=funding)]):
                result=paper.change(dict(action="exit",position_id=position["opened"]))
            trade=result["account"]["trades"][0]
            self.assertEqual(trade["reason"],"Ziel erreicht")
            self.assertAlmostEqual(trade["net_btc"],
                                   inverse_pnl(50,1,60001,62000)+funding-50*.001*(1/60001+1/62000))
            self.assertAlmostEqual(trade["net_eur"],result["equity_eur"]-100)
            reopened=LnPaper(Board(path))
            with patch("lnmarkets.market_snapshot",return_value=dict(opened)):
                with self.assertRaisesRegex(ValueError,"bereits"):
                    reopened.change(entry)

    def test_replay_checks_funding_in_first_held_hour(self):
        start=self.now.replace(hour=7)
        end=start+timedelta(hours=1)
        bars=[dict(start=start.isoformat(),open=60000,close=62000)]
        fx={start:dict(open=56000,close=58000)}
        signal=dict(action="Einstieg prüfen",sign=1,trigger=60000,stop=59000,target=61000,direction="Long")
        with patch("ln_replay.swing_signal",return_value=signal):
            missing=simulation(bars,fx,{},start,end,2)
            covered=simulation(bars,fx,{end:dict(fundingRate=.0001,fixingPrice=61000)},start,end,2)
        self.assertIsNone(missing["net_eur"])
        self.assertEqual(missing["gaps"]["funding"],1)
        self.assertEqual(len(covered["trades"]),1)
        self.assertLess(covered["trades"][0]["funding_btc"],0)
