from datetime import date, datetime, time, timedelta

from app.config import get_settings


def now() -> datetime:
    return datetime.now(get_settings().tz)


def today() -> date:
    return now().date()


def seconds_until_next_day() -> float:
    current = now()
    midnight = datetime.combine(current.date() + timedelta(days=1), time.min, tzinfo=current.tzinfo)
    return (midnight - current).total_seconds()
