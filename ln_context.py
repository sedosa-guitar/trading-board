"""Public Bitcoin headlines and official US macro calendars for LN Markets."""

from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
from email.utils import parsedate_to_datetime
import json
from pathlib import Path
import re
from urllib.parse import urlsplit
from urllib.request import Request, urlopen
from xml.etree import ElementTree

from engine import NY, dt, iso
from swing_calendar import bls_calendar, fed_calendar

NEWS = "https://www.coindesk.com/arc/outboundfeeds/rss/"
ARCHIVE = Path(__file__).with_name("data") / "ln_bls_calendar_2026-12.json"


def bitcoin_news(now):
    request = Request(NEWS, headers={"User-Agent": "TradingBoard/1.0"})
    with urlopen(request, timeout=6) as response:
        root = ElementTree.fromstring(response.read(2_000_000))
    if root.find("channel") is None:
        raise ValueError("Bitcoin-Nachrichtenfeed ist nicht lesbar.")
    items = {}
    for item in root.findall("channel/item"):
        title = " ".join((item.findtext("title") or "").split())
        link = urlsplit(item.findtext("link") or "")
        if (not re.search(r"\b(?:bitcoin|btc)\b", title, re.I) or link.scheme != "https"
                or link.hostname not in ("coindesk.com", "www.coindesk.com") or link.username):
            continue
        try:
            published = parsedate_to_datetime(item.findtext("pubDate"))
        except (ValueError, TypeError):
            continue
        if not published.tzinfo or not timedelta(0) <= now-published <= timedelta(days=3):
            continue
        url = link._replace(query="", fragment="").geturl()
        items[url] = dict(title=title[:200], url=url, source="CoinDesk", published=iso(published))
    return sorted(items.values(),key=lambda item:dt(item["published"]),reverse=True)[:5]


def market_context(now, deadline):
    today = now.astimezone(NY).date()
    display_until = max(deadline, now+timedelta(days=7))
    horizon = display_until.astimezone(NY).date()
    with ThreadPoolExecutor(max_workers=3) as pool:
        requests = {"Bitcoin-Nachrichten":pool.submit(bitcoin_news,now),
                    "BLS-Kalender":pool.submit(bls_calendar),
                    "Fed-Kalender":pool.submit(fed_calendar,today)}
        sources, news, events = {}, [], []
        for source, job in requests.items():
            try:
                rows = job.result()
                sources[source] = True
            except (OSError, ValueError, TypeError, KeyError, ElementTree.ParseError):
                sources[source] = False
                continue
            if source == "Bitcoin-Nachrichten":
                news = rows
            else:
                events.extend(item for item in rows if today.isoformat()<=item["day"]<=horizon.isoformat()
                              and (not item.get("scheduled_at") or now<=dt(item["scheduled_at"])<=display_until))
    archive_checked=None
    if not sources["BLS-Kalender"] and ARCHIVE.is_file():
        archive=json.loads(ARCHIVE.read_text())
        if today.isoformat()>=archive["checked"]:
            archive_events=[dict(row,url=archive["source"],source="Bureau of Labor Statistics · gespeicherter Stand",
                                 day=dt(row["scheduled_at"]).astimezone(NY).date().isoformat(),
                                 archive_checked=archive["checked"]) for row in archive["events"]
                            if now<=dt(row["scheduled_at"])<=display_until]
            if archive_events:
                events.extend(archive_events)
                archive_checked=archive["checked"]
    events.sort(key=lambda item:item.get("scheduled_at") or item["day"])
    in_window=[event for event in events if (dt(event["scheduled_at"])<=deadline if event.get("scheduled_at")
               else event["day"]<=deadline.astimezone(NY).date().isoformat())]
    outside=[event for event in events if event not in in_window]
    return dict(news=news,events=in_window[:6],upcoming=outside[:4],sources=sources,bls_archive_checked=archive_checked)
