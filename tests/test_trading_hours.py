from unittest import TestCase

from engine import BAR, DE, candle, dt, session
from extended_quotes import parse_yahoo_sessions
from swing_premarket import candidate_entry, complete_bars
from trading_hours import tr_derivative_status, us_session_status


class TradingHoursTests(TestCase):
    def test_supplemental_chart_labels_the_three_sessions(self):
        times=[int(dt("2026-12-02T"+value+"Z").timestamp()) for value in ("13:00:00","14:30:00","21:00:00")]
        raw={"chart":{"result":[{"meta":{"symbol":"AAPL","currency":"USD","dataGranularity":"5m",
             "exchangeTimezoneName":"America/New_York","exchangeName":"NMS"},"timestamp":times,
             "indicators":{"quote":[{"open":[100]*3,"high":[101]*3,"low":[99]*3,"close":[100]*3}]}}]}}
        bars=parse_yahoo_sessions("AAPL",raw,dt("2026-12-02T21:05:00Z"))
        self.assertEqual([bar["session"] for bar in bars],["premarket","regular","postmarket"])

    def test_premarket_replay_waits_for_close_and_uses_next_open(self):
        start=dt("2026-12-02T12:00:00Z")
        end=session(start.date())[0]
        bars=[candle(start+i*BAR,100,103,99,101,"fixture","AAPL",start+i*BAR)
              for i in range((end-start)//BAR)]
        bars[1]["open"]=100.5
        plan=dict(day="2026-12-01",sign=1,atr=2,stop=98,trigger=100,late=102)
        self.assertTrue(complete_bars(bars,(start,end)))
        self.assertFalse(complete_bars(bars[1:],(start,end)))
        self.assertEqual(candidate_entry(plan,bars,(start,end)),dict(time=start+BAR,price=100.5))

    def test_premarket_is_not_the_tr_execution_window(self):
        now=dt("2026-12-02T13:00:00+01:00")
        self.assertEqual(tr_derivative_status(now)["status"],"scheduled")
        self.assertEqual(us_session_status(now)["status"],"premarket")
        self.assertEqual(dt(us_session_status(now)["next_open"]).astimezone(DE).strftime("%H:%M"),"15:30")

    def test_berlin_us_clock_difference_during_dst_transition(self):
        for day in ("2026-03-16","2026-10-28"):
            with self.subTest(day=day):
                hours=us_session_status(dt(day+"T12:00:00Z"))
                self.assertEqual(dt(hours["opens"]).astimezone(DE).strftime("%H:%M"),"14:30")

    def test_us_and_frankfurt_holidays_can_differ(self):
        christmas_eve=dt("2026-12-24T16:00:00+01:00")
        us=us_session_status(christmas_eve)
        tr=tr_derivative_status(christmas_eve)
        self.assertTrue(us["shortened"])
        self.assertEqual(dt(us["closes"]).astimezone(DE).strftime("%H:%M"),"19:00")
        self.assertEqual(tr["hsbc_status"],"closed")
        thanksgiving=dt("2026-11-26T16:00:00+01:00")
        self.assertEqual(us_session_status(thanksgiving)["status"],"closed")
        self.assertEqual(tr_derivative_status(thanksgiving)["status"],"scheduled")
