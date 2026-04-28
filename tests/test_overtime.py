import pytest
from work_timer.overtime import (
    OvertimeResult,
    calculate_overtime,
    weekly_overtime,
    monthly_overtime,
)


def test_overtime_positive():
    result = calculate_overtime(8 * 3600, 7.0)
    assert result.is_overtime is True
    assert result.overtime_seconds == pytest.approx(3600.0)


def test_overtime_zero():
    result = calculate_overtime(7 * 3600, 7.0)
    assert result.is_overtime is False
    assert result.overtime_seconds == pytest.approx(0.0)


def test_overtime_negative():
    result = calculate_overtime(5 * 3600, 7.0)
    assert result.is_overtime is False
    assert result.overtime_seconds == pytest.approx(-2 * 3600.0)


@pytest.mark.parametrize("week_secs,weekly_hours,expected_sign", [
    (36 * 3600, 35.0, 1),   # overtime
    (35 * 3600, 35.0, 0),   # exact
    (30 * 3600, 35.0, -1),  # undertime
])
def test_weekly_overtime(week_secs, weekly_hours, expected_sign):
    result = weekly_overtime(week_secs, weekly_hours)
    if expected_sign > 0:
        assert result > 0
    elif expected_sign == 0:
        assert result == pytest.approx(0.0)
    else:
        assert result < 0


def test_monthly_overtime_positive():
    result = monthly_overtime(8 * 3600 * 20, 20, 7.0)
    assert result > 0


def test_monthly_overtime_exact():
    result = monthly_overtime(7 * 3600 * 20, 20, 7.0)
    assert result == pytest.approx(0.0)


def test_monthly_overtime_negative():
    result = monthly_overtime(6 * 3600 * 20, 20, 7.0)
    assert result < 0
