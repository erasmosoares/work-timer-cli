from datetime import datetime, timezone
from rich.console import Console
from rich.panel import Panel
from rich.table import Table
from rich.text import Text
from rich import box

from . import database as db
from .overtime import calculate_overtime, weekly_overtime, monthly_overtime


def fmt_hms(seconds: float) -> str:
    seconds = max(0, int(seconds))
    h, rem = divmod(seconds, 3600)
    m, s = divmod(rem, 60)
    return f"{h:02d}:{m:02d}:{s:02d}"


def fmt_hm(seconds: float) -> str:
    seconds = max(0, int(seconds))
    h, rem = divmod(seconds, 3600)
    m = rem // 60
    return f"{h}h {m:02d}m"


def fmt_signed_hm(seconds: float) -> str:
    sign = "+" if seconds >= 0 else "-"
    return f"{sign}{fmt_hm(abs(seconds))}"


def _state_style(state: str) -> str:
    return {"working": "bold green", "break": "bold yellow", "idle": "dim"}.get(state, "dim")


def _progress_bar(worked: float, target: float, width: int = 30) -> Text:
    pct = min(1.0, worked / target) if target > 0 else 0.0
    filled = int(pct * width)
    bar = "█" * filled + "░" * (width - filled)
    style = "bold yellow" if worked > target else "green"
    t = Text()
    t.append(bar, style=style)
    t.append(f"  {pct * 100:.1f}%", style="dim")
    return t


def show_quick_status(console: Console | None = None) -> None:
    console = console or Console()
    cfg = db.get_config()
    daily_hours = float(cfg["daily_hours"])
    status = db.get_status()
    state = status["state"]
    worked = status["elapsed_seconds_today"]
    target = daily_hours * 3600
    remaining = max(0.0, target - worked)

    ot = calculate_overtime(worked, daily_hours)

    grid = Table.grid(padding=(0, 1))
    grid.add_column(style="dim", width=12)
    grid.add_column()

    state_text = Text(state.upper(), style=_state_style(state))
    if status["active_session_start"]:
        start_dt = datetime.fromisoformat(status["active_session_start"])
        local_start = start_dt.astimezone().strftime("%H:%M")
        state_text.append(f"  (since {local_start})", style="dim")

    grid.add_row("State:", state_text)
    grid.add_row("Today:", _progress_bar(worked, target))
    grid.add_row("Worked:", Text(fmt_hm(worked)))
    grid.add_row("Target:", Text(fmt_hm(target)))

    if ot.is_overtime:
        grid.add_row("Overtime:", Text(fmt_signed_hm(ot.overtime_seconds), style="bold yellow"))
    else:
        grid.add_row("Remaining:", Text(fmt_hm(remaining)))

    console.print(Panel(grid, title="[bold]Work Timer[/bold]", border_style="blue", expand=False))


def show_day_summary(console: Console | None = None) -> None:
    console = console or Console()
    cfg = db.get_config()
    daily_hours = float(cfg["daily_hours"])
    worked = db.get_day_seconds()
    ot = calculate_overtime(worked, daily_hours)

    now_dt = datetime.now(timezone.utc)
    today = now_dt.date().isoformat()
    sessions = [
        s for s in db.get_sessions_since(today)
        if s["date"] == today
    ]
    break_secs = sum(
        max(0.0, (
            datetime.fromisoformat(s["end_time"] or now_dt.isoformat()) -
            datetime.fromisoformat(s["start_time"])
        ).total_seconds())
        for s in sessions
        if s["session_type"] == "break"
    )

    t = Table(box=box.ROUNDED, show_header=True, header_style="bold dim")
    t.add_column("Metric", style="dim")
    t.add_column("Value")

    t.add_row("Total Worked", fmt_hm(worked))
    t.add_row("Break Time", fmt_hm(break_secs))
    t.add_row("Daily Target", fmt_hm(daily_hours * 3600))

    if ot.is_overtime:
        t.add_row("Overtime", Text(fmt_signed_hm(ot.overtime_seconds), style="bold yellow"))
    else:
        t.add_row("Undertime", Text(fmt_signed_hm(ot.overtime_seconds), style="dim red"))

    console.print(Panel(t, title="[bold]Day Summary[/bold]", border_style="blue", expand=False))


def render_dashboard_layout(
    state: str,
    day_seconds: float,
    week_seconds: float,
    month_seconds: float,
    active_session_start: str | None,
    cfg: dict,
    elapsed_working_days: int,
) -> Table:
    daily_hours = float(cfg["daily_hours"])
    weekly_hours = float(cfg["weekly_hours"])
    day_target = daily_hours * 3600
    week_target = weekly_hours * 3600
    month_target = elapsed_working_days * daily_hours * 3600

    day_ot = calculate_overtime(day_seconds, daily_hours)
    week_ot = weekly_overtime(week_seconds, weekly_hours)
    month_ot = monthly_overtime(month_seconds, elapsed_working_days, daily_hours)

    root = Table.grid(padding=(0, 0))
    root.add_column()

    # — State row —
    state_text = Text()
    state_text.append("  State: ", style="dim")
    state_text.append(state.upper(), style=_state_style(state))
    if active_session_start and state == "working":
        start_dt = datetime.fromisoformat(active_session_start)
        now_dt = datetime.now(timezone.utc)
        session_elapsed = max(0.0, (now_dt - start_dt).total_seconds())
        state_text.append(f"   {fmt_hms(session_elapsed)}", style="bold")
    root.add_row(state_text)

    # — Progress rows —
    prog = Table.grid(padding=(0, 2))
    prog.add_column(width=10, style="dim")
    prog.add_column(width=35)
    prog.add_column(width=14)

    prog.add_row("Day", _progress_bar(day_seconds, day_target), fmt_hm(day_seconds) + " / " + fmt_hm(day_target))
    prog.add_row("Week", _progress_bar(week_seconds, week_target), fmt_hm(week_seconds) + " / " + fmt_hm(week_target))
    prog.add_row("Month", _progress_bar(month_seconds, month_target), fmt_hm(month_seconds) + " / " + fmt_hm(month_target))

    root.add_row(Panel(prog, box=box.ROUNDED, border_style="dim"))

    # — Overtime row —
    ot_text = Text()
    if day_ot.is_overtime:
        ot_text.append("  Overtime: ", style="dim")
        ot_text.append(fmt_signed_hm(day_ot.overtime_seconds), style="bold yellow")
        ot_text.append("   Week: ", style="dim")
        ot_text.append(fmt_signed_hm(week_ot), style="bold yellow" if week_ot > 0 else "dim red")
    else:
        remaining = day_target - day_seconds
        ot_text.append("  Remaining today: ", style="dim")
        ot_text.append(fmt_hm(remaining), style="cyan")
    root.add_row(ot_text)

    return root
