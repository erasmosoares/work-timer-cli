from dataclasses import dataclass


@dataclass
class OvertimeResult:
    daily_target_seconds: float
    worked_seconds: float
    overtime_seconds: float  # positive = overtime, negative = undertime
    is_overtime: bool


def calculate_overtime(worked_seconds: float, daily_hours: float) -> OvertimeResult:
    target = daily_hours * 3600
    diff = worked_seconds - target
    return OvertimeResult(
        daily_target_seconds=target,
        worked_seconds=worked_seconds,
        overtime_seconds=diff,
        is_overtime=diff > 0,
    )


def weekly_overtime(week_seconds: float, weekly_hours: float) -> float:
    """Signed seconds: positive = overtime, negative = undertime."""
    return week_seconds - (weekly_hours * 3600)


def monthly_overtime(month_seconds: float, elapsed_working_days: int, daily_hours: float) -> float:
    """Signed seconds based on working days elapsed so far this month."""
    target = elapsed_working_days * daily_hours * 3600
    return month_seconds - target
