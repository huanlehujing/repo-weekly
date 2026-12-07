from datetime import date

from repo_weekly.weeks import parse_week_key, prev_week, week_key, window_bounds


def test_prev_week_is_full_monday_to_sunday():
    for day in (date(2026, 1, 1), date(2026, 12, 7), date(2026, 6, 15), date(2027, 2, 28)):
        start, end = prev_week(day)
        assert start.weekday() == 0
        assert end.weekday() == 6
        assert (end - start).days == 6
        assert end < day


def test_week_key_roundtrip():
    for monday in (date(2026, 1, 5), date(2026, 11, 30), date(2026, 12, 28)):
        key = week_key(monday)
        parsed_start, parsed_end = parse_week_key(key)
        assert parsed_start == monday
        assert (parsed_end - parsed_start).days == 6


def test_parse_week_key_rejects_bad_format():
    for bad in ("2026-49", "2026-Wxx", "49"):
        try:
            parse_week_key(bad)
        except ValueError:
            continue
        raise AssertionError(f"应拒绝: {bad}")


def test_window_bounds_covers_full_days():
    start, end = date(2026, 12, 1), date(2026, 12, 7)
    since, until = window_bounds(start, end)
    assert since.date() == start
    assert (until - since).days == 7
    assert since.tzinfo is not None
    assert until.tzinfo is not None
