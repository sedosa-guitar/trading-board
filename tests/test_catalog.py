import unittest
from datetime import date, datetime, timedelta, timezone
from urllib.parse import parse_qs, urlsplit

from catalog import ASSETS, last_trading_day, search_catalog
from test_board import test_isin

NOW = datetime(2026, 11, 30, 10, tzinfo=timezone.utc)
ISIN = test_isin()
PAYLOAD = dict(symbol="AAPL", side="Call", currency="USD", price=360,
               min_days=14, max_days=120, distance=10)


class CatalogTests(unittest.TestCase):
    def lookup(self, *, changes=None, fields=None, payload=None):
        product = dict(AssetId=405, AssetIsin=ASSETS["AAPL"][1], ProductClassificationId=3,
                       Isin=ISIN, Code="TEST01", Id=42, AssetName="Apple", Type="Call",
                       Status=1, AssetCurrency="USD", Currency="EUR", Strike=360,
                       CalcDate="2026-12-18T00:00:00")
        product.update(changes or {})
        data = dict(Isin=ISIN, Code="TEST01", Type="Call", ClassificationName="Standard-Optionsscheine (Call)",
                    AssetName="Apple", Strike=360, Ratio=10, CalcDate="2026-12-18T00:00:00",
                    SettlementDate="2026-12-28T00:00:00", Bid=1.00, Offer=1.05,
                    TimeStamp=(NOW-timedelta(minutes=1)).isoformat())
        data.update(fields or {})

        def request(path, bucket):
            if path.startswith("ProductSearch"):
                query = parse_qs(urlsplit(path).query)
                self.assertEqual(["405"], query["AssetId"])
                self.assertEqual(["3"], query["ProductClassificationId"])
                self.assertNotIn("Isin", query)
                # Repeat the same record to exercise deduplication.
                return dict(Products=[product, product], TotalCount=2), NOW
            self.assertEqual("Products/AllProperties/42", path)
            suffix = dict(Strike=" USD", Ratio=":1")
            return [dict(Name=k, Value=v, Suffix=suffix.get(k, "")) for k,v in data.items()], NOW

        return search_catalog(dict(PAYLOAD, **(payload or {})), NOW, request)

    def test_classic_warrant_discovered_without_isin(self):
        result = self.lookup()
        self.assertEqual("ok", result["status"])
        self.assertEqual(1, len(result["results"]))
        hit = result["results"][0]
        self.assertEqual((ISIN,360,0.1), (hit["isin"],hit["strike"],hit["ratio"]))
        self.assertEqual(("2026-12-17","2026-12-18","2026-12-28"),
                         (hit["last_trade"],hit["exercise"],hit["payout_date"]))
        self.assertEqual(dict(bid=1.0,ask=1.05,spread=.05,spread_pct=100/21,
                              observed=(NOW-timedelta(minutes=1)).isoformat(),source="Société Générale"),
                         hit["quote"])

    def test_stale_or_missing_quote_still_returns_a_product(self):
        for fields in [dict(TimeStamp=None), dict(TimeStamp=(NOW-timedelta(minutes=6)).isoformat()),
                       dict(Bid=0),dict(Offer=.5),dict(TimeStamp=(NOW+timedelta(minutes=1)).isoformat())]:
            result = self.lookup(fields=fields)
            self.assertEqual("ok", result["status"])
            self.assertIsNone(result["results"][0]["quote"])

    def test_rejects_wrong_identity_class_status_currency_strike_and_last_trade(self):
        for changes in [dict(AssetIsin="WRONG"),dict(ProductClassificationId=12),dict(Type="Put"),
                        dict(Status=5),dict(AssetCurrency="EUR"),dict(Strike=430)]:
            self.assertEqual("empty", self.lookup(changes=changes)["status"])
        self.assertEqual("empty", self.lookup(fields=dict(LastTradingDate="2026-11-30"))["status"])
        self.assertEqual("empty", self.lookup(fields=dict(ClassificationName="Turbo"))["status"])
        self.assertEqual(date(2026,12,23), last_trading_day(date(2026,12,28)))

    def test_unsupported_currency_and_source_failure_distinct_from_empty(self):
        def fail(*_):
            raise TimeoutError
        self.assertEqual("unsupported", search_catalog(dict(PAYLOAD,symbol="QQQ"), NOW, fail)["status"])
        self.assertEqual("currency", search_catalog(dict(PAYLOAD,currency="EUR"), NOW, fail)["status"])
        self.assertEqual("unavailable", search_catalog(PAYLOAD, NOW, fail)["status"])
        self.assertEqual("empty", search_catalog(PAYLOAD, NOW,
                         lambda *_: (dict(Products=[],TotalCount=0), NOW))["status"])


if __name__ == "__main__":
    unittest.main()
