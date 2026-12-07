from datetime import date, datetime, time, timedelta


def prev_week(today: date) -> tuple[date, date]:
    monday_this = today - timedelta(days=today.weekday())
    start = monday_this - timedelta(days=7)
    return start, start + timedelta(days=6)


def week_key(start: date) -> str:
    iso = start.isocalendar()
    return f"{iso.year}-W{iso.week:02d}"


def parse_week_key(key: str) -> tuple[date, date]:
    parts = key.upper().split("-W")
    if len(parts) != 2 or not parts[1].isdigit():
        raise ValueError(f"周编号格式应为 2026-W49: {key}")
    monday = date.fromisocalendar(int(parts[0]), int(parts[1]), 1)
    return monday, monday + timedelta(days=6)


def parse_date(value: str) -> date:
    return date.fromisoformat(value)


def window_bounds(start: date, end: date) -> tuple[datetime, datetime]:
    since = datetime.combine(start, time.min).astimezone()
    until = datetime.combine(end + timedelta(days=1), time.min).astimezone()
    return since, until
