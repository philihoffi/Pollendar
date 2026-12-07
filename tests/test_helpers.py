from datetime import date, datetime, time, timedelta

import pytest

from src.utils.helpers import (
    TZ,
    calc_runoff_hours,
    format_date,
    parse_date,
    parse_option_start,
    parse_time,
)

NOW = datetime(2026, 12, 6, 12, 0, tzinfo=TZ)


class TestCalcRunoffHours:
    def test_half_of_time_until_first_date(self):
        assert calc_runoff_hours(NOW, NOW + timedelta(hours=25)) == 12

    def test_capped_at_48_hours(self):
        assert calc_runoff_hours(NOW, NOW + timedelta(days=30)) == 48

    def test_minimum_one_hour(self):
        assert calc_runoff_hours(NOW, NOW + timedelta(hours=2, minutes=30)) == 1

    def test_too_close_returns_none(self):
        assert calc_runoff_hours(NOW, NOW + timedelta(minutes=119)) is None

    def test_past_returns_none(self):
        assert calc_runoff_hours(NOW, NOW - timedelta(hours=1)) is None

    def test_runoff_ends_before_first_date(self):
        start = NOW + timedelta(hours=7)
        hours = calc_runoff_hours(NOW, start)
        assert NOW + timedelta(hours=hours) <= start - timedelta(hours=1)


class TestParseOptionStart:
    def test_with_timezone_suffix(self):
        assert parse_option_start("24.12.2026 18:30 CET") == datetime(2026, 12, 24, 18, 30, tzinfo=TZ)

    def test_without_timezone_suffix(self):
        assert parse_option_start("24.12.2026 18:30") == datetime(2026, 12, 24, 18, 30, tzinfo=TZ)

    def test_invalid(self):
        with pytest.raises(ValueError):
            parse_option_start("Samstag")


class TestParseDate:
    def test_valid_date(self):
        assert parse_date("24.12.2024") == date(2024, 12, 24)

    def test_invalid_date_format(self):
        with pytest.raises(ValueError, match="TT.MM.JJJJ"):
            parse_date("2024-12-24")

    def test_invalid_date_value(self):
        with pytest.raises(ValueError):
            parse_date("32.13.2024")


class TestParseTime:
    def test_valid_time(self):
        assert parse_time("14:30") == time(14, 30)

    def test_invalid_time_format(self):
        with pytest.raises(ValueError, match="HH:MM"):
            parse_time("2:30 PM")

    def test_invalid_time_value(self):
        with pytest.raises(ValueError):
            parse_time("25:00")


class TestFormatDate:
    def test_format_date(self):
        assert format_date(date(2024, 12, 24)) == "24.12.2024"
