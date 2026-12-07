import json
from io import BytesIO
import os
import tempfile
import unittest
from datetime import timedelta
from pathlib import Path
from unittest.mock import patch

from board import Board
from decision import comparisons, compare_variants
from engine import BAR, dt, iso
from news_context import annotate_news
from scan_service import ScanStore, market_day
from scanner import DEFAULTS, scan_session, update_exit
from test_board import test_isin
from test_scanner import BULL, build


def apple_bars():
    return [b for b in json.loads(Path("data/replay_examples.json").read_text()) if b["symbol"]=="AAPL"]


class DecisionTests(unittest.TestCase):
    def test_apple_prices_and_first_exit(self):
        bars=apple_bars()
        full=scan_session("AAPL",bars,dt(bars[-1]["end"]))[0]
        timing=dt(full["entry"]["time"])
        first=scan_session("AAPL",bars,timing)[0]
        self.assertAlmostEqual(2.99,full["at_trigger"]["ratio"],places=2)
        self.assertAlmostEqual(3.739,full["at_boundary"]["ratio"],places=3)
        self.assertAlmostEqual(1.5,full["at_signal"]["ratio"])
        self.assertEqual(first["entry"],full["entry"])
        self.assertIsNone(first.get("closed_entry"))
        self.assertEqual("2026-11-23T15:30:00+00:00",full["closed_entry"]["time"])
        self.assertIn("Chance/Risiko",full["closed_entry"]["reason"])
        self.assertEqual("Zeitlimit",full["exit"]["reason"])
        self.assertEqual("2026-11-23T16:10:00+00:00",full["exit"]["time"])
        self.assertEqual(348.82001,full["exit"]["evidence"]["close"])
        while_open=[c for c in bars if timing<dt(c["end"])<=dt(full["exit"]["time"])]
        self.assertTrue(all(c["low"]>full["stop"] and c["high"]<full["target"] for c in while_open))

    def test_intrabar_stop_survives_rebound_and_both_hits_unknown(self):
        bars=build(BULL[:8]+[100.5])
        plan=scan_session("AAPL",bars[:8],dt(bars[7]["end"]))[0]
        bars[8]["low"]=plan["stop"]-.1
        result=scan_session("AAPL",bars,dt(bars[8]["end"]))[0]
        self.assertEqual("Stop im Basiswert",result["exit"]["reason"])
        self.assertGreater(result["exit"]["evidence"]["close"],result["stop"])
        bars[8]["high"]=plan["target"]+.1
        ambiguous=scan_session("AAPL",bars,dt(bars[8]["end"]))[0]
        self.assertIsNone(ambiguous["exit"]["price"])
        self.assertIn("Mehrdeutig",ambiguous["exit"]["reason"])
        bars[8]["open"]=plan["stop"]-.05
        gap=scan_session("AAPL",bars,dt(bars[8]["end"]))[0]
        self.assertEqual(bars[8]["open"],gap["exit"]["price"])

    def test_comparisons_use_matching_bar_and_prior_volume(self):
        bars=build(BULL)
        day=market_day(bars[0])
        related={(day,"QQQ"):build(BULL[:7],"QQQ"),(day,"MSFT"):build(BULL,"MSFT")}
        for offset in (1,2,3):
            past=day-timedelta(days=offset)
            related[past,"AAPL"]=[dict(b,end=iso(dt(b["end"])-timedelta(days=offset)),volume=50) for b in bars]
        context=comparisons(related,day,"AAPL",bars)
        self.assertIsNotNone(context[bars[6]["end"]]["market"])
        self.assertIsNone(context[bars[7]["end"]]["market"])
        self.assertEqual(["MSFT"],context[bars[7]["end"]]["sector_members"])
        self.assertEqual(2,context[bars[7]["end"]]["volume_ratio"])

    def test_execution_delay_and_news_cannot_look_ahead(self):
        bars=build(BULL)
        day=market_day(bars[0])
        t=dt(bars[7]["end"])
        grouped={(day,"AAPL"):bars}
        def report(seen):
            return compare_variants(grouped,[day],DEFAULTS,scan_session,update_exit,
                {"AAPL":[dict(first_seen=iso(seen),published=iso(t-BAR))]})
        late=report(t+2*BAR)
        now=report(t)
        self.assertEqual(1,late[0]["measured"])
        self.assertEqual(1,late[1]["entries"])
        self.assertEqual(1,late[2]["entries"])
        self.assertEqual(0,now[2]["entries"])
        self.assertEqual(1,now[2]["omitted"])
        self.assertLess(late[3]["expectancy"],late[0]["expectancy"])
        self.assertEqual(0,late[4]["entries"])

    def test_model_failure_keeps_source_clocks(self):
        with patch.dict(os.environ,{"SCANNER_NEWS_MODEL":"qwen-test"}):
            def timeout(*args,**kwargs):
                raise TimeoutError()
            item=annotate_news("AAPL","Apple",dict(title="Apple earnings",time="2026-11-30T10:00:00+00:00",
                source="Anbieter",first_seen="2026-11-30T10:05:00+00:00"),timeout)
        self.assertEqual("2026-11-30T10:05:00+00:00",item["first_seen"])
        self.assertTrue(item["important"])
        self.assertIn("nicht erreichbar",item["model_status"])

    def test_independent_review_uses_original_headline(self):
        requests=[]
        def local_model(request, **kwargs):
            data=json.loads(request.data)
            requests.append(data)
            result=(dict(event="Zahlen veröffentlicht",contribution="Zeitpunkt prüfen") if data["model"]=="qwen-test"
                    else dict(positive="Offen",risk="Kurssprung",missing="Markterwartung"))
            return BytesIO(json.dumps({"response":json.dumps(result)}).encode())
        with patch.dict(os.environ,{"SCANNER_NEWS_MODEL":"qwen-test","SCANNER_NEWS_REVIEW_MODEL":"llama-test"}):
            item=annotate_news("AAPL","Apple",dict(title="Apple earnings",time="2026-11-30T10:00:00+00:00",
                source="Anbieter",first_seen="2026-11-30T10:05:00+00:00"),local_model)
        self.assertEqual([r["model"] for r in requests],["qwen-test","llama-test"])
        self.assertEqual(requests[0]["prompt"],requests[1]["prompt"])
        self.assertEqual(item["model_review"]["missing"],"Markterwartung")
        self.assertEqual(item["source"],"Anbieter")


class PaperTests(unittest.TestCase):
    def test_observed_quotes_and_fees(self):
        with tempfile.TemporaryDirectory() as path:
            service=ScanStore(Board(Path(path)/"paper.sqlite3"))
            clock="2026-11-23T15:25:10+00:00"
            fake=dict(now=clock,plans=[dict(id="apple",fresh_entry=True,
                                          entry={"time":"2026-11-23T15:25:00+00:00"})])
            data=dict(setup="apple",phase="entry",isin=test_isin(),units=100,fee=1,
                      bid=.6,ask=.65,observed=clock,source="TR beobachtet")
            with patch.object(service,"scanner_state",return_value=fake):
                service.paper_trade(data)
                with self.assertRaises(ValueError):
                    service.paper_trade(data)
                with service.board.connect() as db:
                    self.assertIsNone(service.paper_ledger(db)["apple"][0]["pnl"])
                fake["now"]="2026-11-23T16:10:17+00:00"
                service.paper_trade(dict(data,phase="exit",bid=.5,ask=.55,observed=fake["now"]))
            with service.board.connect() as db:
                result=service.paper_ledger(db)["apple"][0]
            self.assertEqual(-17,result["pnl"])
            self.assertEqual("TR beobachtet",result["exit"]["source"])
