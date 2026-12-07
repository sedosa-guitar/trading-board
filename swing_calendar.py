"""Import public calendar observations while preserving when the board received them."""
import re
import json
from calendar import month_name
from datetime import datetime, timedelta
from html import unescape
from urllib.parse import urlencode, urlsplit
from urllib.request import Request, urlopen

from engine import NY, UTC, dt, iso

BLS = "https://www.bls.gov/schedule/news_release/bls.ics"
EARNINGS_DOC = "https://twelvedata.com/docs/fundamentals/earnings-calendar"
FED = "https://www.federalreserve.gov/monetarypolicy/fomccalendars.htm"


def fed_calendar_times(text, meetings):
    result={}
    for row in re.split(r'<div class="row">',text):
        parts=re.findall(r'<div class="col-xs-(?:2|7|3)">\s*(.*?)</div>',row,re.S)
        if len(parts)!=3:
            continue
        clock,title,day=[unescape(re.sub(r'<[^>]+>',' ',part)).strip() for part in parts]
        clock=re.fullmatch(r"(\d{1,2}:\d{2})\s*([ap])\.m\.",clock,re.I)
        names={"FOMC Meeting":"Fed-Zinsentscheid (FOMC)","FOMC Press Conference":"Fed-Pressekonferenz"}
        title=next((label for name,label in names.items() if title.splitlines()[0].strip()==name),None) if title else None
        if not (clock and title and day.isdigit() and int(day) in meetings):
            continue
        date=meetings[int(day)]
        local=datetime.strptime(clock[1]+clock[2].upper()+"M","%I:%M%p").time()
        result[date,title]=iso(datetime.combine(date,local,NY))
    return result


def fed_calendar(today):
    request=Request(FED,headers={"User-Agent":"TradingBoard/1.0"})
    with urlopen(request,timeout=6) as response:
        text=response.read(2_000_000).decode("utf-8")
    snippets=re.split(r"(\d{4}) FOMC Meetings</a>",text)
    events=[]
    meeting_days=[]
    received=iso(datetime.now(UTC))
    months={name:i for i,name in enumerate(month_name) if name}
    for year, section in zip(snippets[1::2],snippets[2::2]):
        if int(year) not in (today.year,today.year+1):
            continue
        for month, span in re.findall(r'fomc-meeting__month[^>]*>\s*<strong>([A-Za-z]+)</strong></div>\s*'
                                      r'<div class="fomc-meeting__date[^>]*>\s*([0-9]+(?:-[0-9]+)?)',section):
            day=datetime(int(year),months[month],int(span.rsplit("-",1)[-1])).date()
            if day>=today:
                meeting_days.append(day)
                events.append(dict(symbol="*",day=day.isoformat(),title="Fed-Zinsentscheid (FOMC)",
                                   kind="Makro",source="Federal Reserve",url=FED,
                                   first_seen=received,published=None))
    if not events:
        raise ValueError("Keine bevorstehenden FOMC-Termine auswertbar")
    upcoming=[day for day in meeting_days if day<=today+timedelta(days=45)]
    for year,month in sorted({(day.year,day.month) for day in upcoming}):
        url=f"https://www.federalreserve.gov/newsevents/{year}-{month_name[month].lower()}.htm"
        try:
            with urlopen(Request(url,headers={"User-Agent":"TradingBoard/1.0"}),timeout=6) as response:
                monthly=response.read(2_000_000).decode("utf-8")
        except (OSError,ValueError):
            continue
        days={day.day:day for day in upcoming if (day.year,day.month)==(year,month)}
        for (day,title),stamp in fed_calendar_times(monthly,days).items():
            if title=="Fed-Pressekonferenz":
                events.append(dict(symbol="*",day=day.isoformat(),title=title,kind="Makro",source="Federal Reserve",
                                   url=url,first_seen=received,published=None,scheduled_at=stamp))
            else:
                for event in events:
                    if event["day"]==day.isoformat() and event["title"]==title:
                        event.update(scheduled_at=stamp,url=url)
    return events


def twelve_earnings(key, today, through, symbols):
    params = urlencode(dict(exchange="NASDAQ",start_date=today,end_date=through))
    request = Request("https://api.twelvedata.com/earnings_calendar?"+params,
                      headers={"Authorization":f"apikey {key}"})
    with urlopen(request,timeout=8) as response:
        raw=json.load(response)
    received=iso(datetime.now(UTC))
    if raw.get("status")!="ok" or not isinstance(raw.get("earnings"),dict):
        raise ValueError("Twelve Data Earnings-Kalender nicht verfügbar")
    if any(not isinstance(rows,list) for rows in raw["earnings"].values()) or sum(
            len(rows) for rows in raw["earnings"].values())>=1200:
        raise ValueError("Earnings-Kalender hat keine nachweisbar vollständige Antwort")
    return [dict(symbol=row["symbol"],day=day,title=f"{row['symbol']} Quartalszahlen",
                 kind="Earnings",source="Twelve Data Earnings-Kalender",url=EARNINGS_DOC,
                 first_seen=received,published=None,scheduled_time=row.get("time"))
            for day,rows in raw["earnings"].items() for row in rows
            if row.get("symbol") in symbols and row.get("exchange")=="NASDAQ"
            and today.isoformat()<=day<=through.isoformat()]


def bls_calendar():
    request = Request(BLS, headers={"User-Agent": "TradingBoard/1.0"})
    with urlopen(request, timeout=6) as response:
        raw = response.read(2_000_000).decode("utf-8")
    received = iso(datetime.now(UTC))
    events = []
    for block in re.sub(r"\r?\n[ \t]", "", raw).split("BEGIN:VEVENT")[1:]:
        fields = {}
        timezone = None
        for line in block.splitlines():
            key, sep, value = line.partition(":")
            if sep:
                fields[key.split(";")[0]] = value
                if key.startswith("DTSTART;"):
                    timezone = re.search(r"(?:^|;)TZID=([^;]+)",key)
        title = fields.get("SUMMARY", "")
        labels={"consumer price index":"US-Verbraucherpreisindex","employment situation":"US-Arbeitsmarktbericht",
                "producer price index":"US-Erzeugerpreisindex"}
        label=next((label for phrase,label in labels.items() if phrase in title.casefold()),None)
        if not label:
            continue
        start = fields.get("DTSTART", "")
        if not re.match(r"^\d{8}", start):
            continue
        day = datetime.strptime(start[:8], "%Y%m%d").date().isoformat()
        event=dict(symbol="*",day=day,title=label,kind="Makro",source="Bureau of Labor Statistics",
                   url=BLS,first_seen=received,published=None)
        if re.fullmatch(r"\d{8}T\d{6}Z?",start):
            zone=UTC if start.endswith("Z") else NY if timezone and timezone[1] in ("America/New_York","US/Eastern") else None
            if zone:
                local=datetime.strptime(start.rstrip("Z"),"%Y%m%dT%H%M%S").replace(tzinfo=zone)
                event.update(day=local.astimezone(NY).date().isoformat(),scheduled_at=iso(local))
        events.append(event)
    if not events:
        raise ValueError("BLS-Kalender ohne auswertbare Termine")
    return events


def manual_event(data, now):
    url = urlsplit(data["url"])
    if url.scheme != "https" or not url.hostname or url.username:
        raise ValueError("Offiziellen HTTPS-Quelllink angeben.")
    day = datetime.strptime(data["day"], "%Y-%m-%d").date()
    if data["kind"] not in ("Earnings", "Branche", "Makro"):
        raise ValueError("Terminart prüfen.")
    published = dt(data["published"]) if data.get("published") else None
    if published and published > now:
        raise ValueError("Veröffentlichungszeit liegt in der Zukunft.")
    title, source = (str(data[k]).strip() for k in ("title", "source"))
    if not title or not source or len(title) > 240 or len(source) > 100:
        raise ValueError("Titel und Quelle prüfen.")
    return dict(symbol=data["symbol"], day=day.isoformat(), kind=data["kind"],
                title=title, source=source, url=url.geturl(), first_seen=iso(now),
                published=iso(published) if published else None)
