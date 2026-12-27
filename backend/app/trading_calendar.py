"""Exchange calendar. Pure stdlib, importable from any layer (like `errors`). Single source for holidays,
"which session just finished?" and "is this a recap day?"."""
from datetime import date, datetime, time, timedelta, timezone
from functools import lru_cache
from zoneinfo import ZoneInfo

NY = ZoneInfo("America/New_York")
# Not the 16:00 bell: Treasury.gov publishes the day's curve late afternoon, and the session needs both.
SESSION_READY = time(18, 0)


def _nth_weekday(year: int, month: int, weekday: int, n: int) -> date:
    first = date(year, month, 1)
    return first + timedelta(days=(weekday - first.weekday()) % 7 + 7 * (n - 1))


def _easter(year: int) -> date:
    """Gregorian computus (anonymous algorithm)."""
    a, b, c = year % 19, year // 100, year % 100
    d, e = b // 4, b % 4
    g = (8 * b + 13) // 25
    h = (19 * a + b - d - g + 15) % 30
    i, k = c // 4, c % 4
    m = (32 + 2 * e + 2 * i - h - k) % 7
    n = (a + 11 * h + 22 * m) // 451
    month, day = divmod(h + m - 7 * n + 114, 31)
    return date(year, month, day + 1)


def _observed(d: date) -> date:
    return d - timedelta(days=1) if d.weekday() == 5 else d + timedelta(days=1) if d.weekday() == 6 else d


@lru_cache
def us_holidays(year: int) -> frozenset[date]:
    """NYSE full-day closures by rule, so the table never runs out. Unscheduled closures are not covered."""
    memorial = date(year, 5, 31)
    memorial -= timedelta(days=memorial.weekday())
    days = {
        _nth_weekday(year, 1, 0, 3), _nth_weekday(year, 2, 0, 3), _easter(year) - timedelta(days=2), memorial,
        _observed(date(year, 6, 19)), _observed(date(year, 7, 4)), _nth_weekday(year, 9, 0, 1),
        _nth_weekday(year, 11, 3, 4), _observed(date(year, 12, 25)),
    }
    new_year = date(year, 1, 1)
    if new_year.weekday() != 5:  # NYSE does not close on the prior Friday when 1 January is a Saturday
        days.add(_observed(new_year))
    return frozenset(days)


def is_trading_day(d: date) -> bool:
    return d.weekday() < 5 and d not in us_holidays(d.year)


def next_trading_day(after: date) -> date:
    d = after + timedelta(days=1)
    while not is_trading_day(d):
        d += timedelta(days=1)
    return d


def last_trading_day(on_or_before: date) -> date:
    d = on_or_before
    while not is_trading_day(d):
        d -= timedelta(days=1)
    return d


def study_day(now: datetime) -> date:
    """The date a learner's daily session belongs to, wherever they are.

    Normally the latest completed US session, open until the next one completes (so Friday's session is there
    on Saturday morning in Hong Kong and still there on Monday before the close). From the second day of a
    market break it is that calendar day instead: a recap day."""
    local = (now if now.tzinfo else now.replace(tzinfo=timezone.utc)).astimezone(NY)
    today = local.date()
    if is_trading_day(today):
        return today if local.time() >= SESSION_READY else last_trading_day(today - timedelta(days=1))
    latest = last_trading_day(today)
    return latest if today == latest + timedelta(days=1) else today
