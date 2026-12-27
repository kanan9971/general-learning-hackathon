"""Exchange calendar: holiday rules, and which session a learner is on from any timezone."""
import asyncio
from datetime import date, datetime
from types import SimpleNamespace
from zoneinfo import ZoneInfo

import pytest

from app import trading_calendar as tc
from app.market.providers import treasury, yahoo

HK, NY = ZoneInfo("Asia/Hong_Kong"), ZoneInfo("America/New_York")


def test_us_holidays_match_the_published_nyse_calendars():
    assert tc.us_holidays(2026) == {
        date(2026, 1, 1), date(2026, 1, 19), date(2026, 2, 16), date(2026, 4, 3), date(2026, 5, 25),
        date(2026, 6, 19), date(2026, 7, 3), date(2026, 9, 7), date(2026, 11, 26), date(2026, 12, 25)}
    assert tc.us_holidays(2027) == {
        date(2027, 1, 1), date(2027, 1, 18), date(2027, 2, 15), date(2027, 3, 26), date(2027, 5, 31),
        date(2027, 6, 18), date(2027, 7, 5), date(2027, 9, 6), date(2027, 11, 25), date(2027, 12, 24)}
    # 1 January 2028 is a Saturday: the exchange stays open on Friday 31 December 2027
    assert tc.is_trading_day(date(2027, 12, 31)) and len(tc.us_holidays(2028)) == 9
    assert not tc.is_trading_day(date(2028, 4, 14))  # Good Friday


@pytest.mark.parametrize("now,expected", [
    (datetime(2026, 9, 15, 8, tzinfo=HK), date(2026, 9, 14)),   # Tue morning HK: Monday's US session
    (datetime(2026, 9, 19, 8, tzinfo=HK), date(2026, 9, 18)),   # Sat morning HK: Friday's session, not a recap
    (datetime(2026, 9, 21, 8, tzinfo=HK), date(2026, 9, 20)),   # Mon morning HK: recap
    (datetime(2026, 9, 14, 12, tzinfo=NY), date(2026, 9, 11)),  # Mon midday NY: Friday's is still the latest
    (datetime(2026, 9, 14, 17, 59, tzinfo=NY), date(2026, 9, 11)),
    (datetime(2026, 9, 14, 18, tzinfo=NY), date(2026, 9, 14)),
    (datetime(2026, 11, 26, 12, tzinfo=NY), date(2026, 11, 25)),  # Thanksgiving: Wednesday's session
    (datetime(2026, 9, 7, 12, tzinfo=NY), date(2026, 9, 7)),    # Labor Day Monday: recap
])
def test_study_day(now, expected):
    assert tc.study_day(now) == expected


def test_prices_are_pinned_to_the_session():
    stamps = [int(datetime(2026, 9, d, 9, 30, tzinfo=NY).timestamp()) for d in (9, 10, 11, 14)]
    payload = {"chart": {"result": [{"meta": {"gmtoffset": -14400}, "timestamp": stamps,
                                     "indicators": {"quote": [{"close": [100, 101, 103, 90]}]}}]}}
    q = yahoo.parse_chart("X", payload, until=date(2026, 9, 11))
    assert (q.last, q.prev) == (103, 101)  # Monday's unfinished bar is ignored
    assert yahoo.parse_chart("X", payload).last == 90


def test_curve_is_pinned_to_the_session(monkeypatch):
    csv = "Date,2 Yr,10 Yr\n09/14/2026,4.5,4.9\n09/11/2026,4.1,4.4\n09/10/2026,4.0,4.2\n"

    async def get(_self, url, **k):
        return SimpleNamespace(status_code=200 if "2026" in url else 404, text=csv)
    monkeypatch.setattr(treasury.httpx.AsyncClient, "get", get)
    q = asyncio.run(treasury.fetch_curve("ua", date(2026, 9, 11)))
    assert q["UST10Y"].last == 4.4 and q["UST10Y"].prev == 4.2
