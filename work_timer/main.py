import time
from datetime import datetime, timezone, date, timedelta
from typing import Optional

import typer
from rich.console import Console
from rich.live import Live
from rich.panel import Panel
from rich.table import Table
from rich.text import Text
from rich import box

from . import database as db
from .display import (
    show_quick_status,
    show_day_summary,
    render_dashboard_layout,
    fmt_hm,
    fmt_hms,
    fmt_signed_hm,
)
from .alerts import check_and_notify

app = typer.Typer(
    name="wt",
    help="Work Timer — track your work day from the terminal.",
    add_completion=False,
)

console = Console()


def _require_state(expected: str) -> None:
    current = db.get_current_state()
    if current != expected:
        console.print(Panel(
            f"[red]Cannot proceed: expected [bold]{expected}[/bold] but current state is [bold]{current}[/bold].[/red]",
            title="State Error",
            border_style="red",
            expand=False,
        ))
        raise typer.Exit(code=1)


def _require_not_idle() -> None:
    current = db.get_current_state()
    if current == "idle":
        console.print(Panel(
            "[red]Timer is not running. Use [bold]wt start[/bold] to begin.[/red]",
            title="State Error",
            border_style="red",
            expand=False,
        ))
        raise typer.Exit(code=1)


@app.callback(invoke_without_command=True)
def _init(ctx: typer.Context):
    db.init_db()
    if ctx.invoked_subcommand is None:
        show_quick_status(console)


@app.command()
def start():
    """Start a new work session."""
    _require_state("idle")
    db.start_session("work")
    now_str = datetime.now().strftime("%H:%M")
    console.print(Panel(
        f"[green]Work session started at [bold]{now_str}[/bold][/green]",
        border_style="green",
        expand=False,
    ))
    show_quick_status(console)


@app.command()
def pause():
    """Pause work and start a break."""
    _require_state("working")
    closed = db.close_active_session()
    elapsed = 0.0
    if closed:
        start_dt = datetime.fromisoformat(closed["start_time"])
        end_dt = datetime.fromisoformat(closed["end_time"])
        elapsed = max(0.0, (end_dt - start_dt).total_seconds())
    db.start_session("break")
    console.print(Panel(
        f"[yellow]Break started. Session logged: [bold]{fmt_hms(elapsed)}[/bold][/yellow]",
        border_style="yellow",
        expand=False,
    ))


@app.command()
def resume():
    """End break and resume working."""
    _require_state("break")
    closed = db.close_active_session()
    break_elapsed = 0.0
    if closed:
        start_dt = datetime.fromisoformat(closed["start_time"])
        end_dt = datetime.fromisoformat(closed["end_time"])
        break_elapsed = max(0.0, (end_dt - start_dt).total_seconds())
    db.start_session("work")
    console.print(Panel(
        f"[green]Work resumed. Break lasted: [bold]{fmt_hms(break_elapsed)}[/bold][/green]",
        border_style="green",
        expand=False,
    ))
    show_quick_status(console)


@app.command()
def stop():
    """Stop the timer for end of day."""
    _require_not_idle()
    db.close_active_session()
    console.print(Panel(
        "[blue]Timer stopped.[/blue]",
        border_style="blue",
        expand=False,
    ))
    show_day_summary(console)


@app.command()
def status():
    """Show current timer state and today's progress."""
    show_quick_status(console)


@app.command()
def dashboard(
    refresh: int = typer.Option(5, "--refresh", "-r", help="DB poll interval for week/month (seconds)."),
):
    """Live-updating dashboard with day/week/month progress."""
    cfg = db.get_config()
    daily_hours = float(cfg["daily_hours"])
    alert_minutes = float(cfg["alert_minutes"])
    alert_flags: dict = {"done": False, "ten_min": False, "alert": False}

    status = db.get_status()
    active_start = status["active_session_start"]
    week_seconds = db.get_week_seconds()
    month_seconds = db.get_month_seconds()
    elapsed_wd = db.get_month_elapsed_working_days()

    last_poll = time.monotonic()

    def _day_seconds_live() -> float:
        s = db.get_status()
        return s["elapsed_seconds_today"]

    try:
        with Live(console=console, refresh_per_second=4, screen=False) as live:
            while True:
                now_mono = time.monotonic()
                if now_mono - last_poll >= refresh:
                    cfg = db.get_config()
                    daily_hours = float(cfg["daily_hours"])
                    alert_minutes = float(cfg["alert_minutes"])
                    status = db.get_status()
                    active_start = status["active_session_start"]
                    week_seconds = db.get_week_seconds()
                    month_seconds = db.get_month_seconds()
                    elapsed_wd = db.get_month_elapsed_working_days()
                    last_poll = now_mono

                day_seconds = _day_seconds_live()
                layout = render_dashboard_layout(
                    state=db.get_current_state(),
                    day_seconds=day_seconds,
                    week_seconds=week_seconds,
                    month_seconds=month_seconds,
                    active_session_start=active_start,
                    cfg=cfg,
                    elapsed_working_days=elapsed_wd,
                )
                live.update(layout)
                check_and_notify(day_seconds, daily_hours, alert_minutes, alert_flags, console)
                time.sleep(0.25)
    except KeyboardInterrupt:
        console.print("\n[dim]Dashboard closed.[/dim]")


@app.command()
def config(
    daily_hours: Optional[float] = typer.Option(None, "--daily-hours", "-d", help="Daily work target in hours."),
    weekly_hours: Optional[float] = typer.Option(None, "--weekly-hours", "-w", help="Weekly work target in hours."),
    alert: Optional[float] = typer.Option(None, "--alert", "-a", help="Alert N minutes before daily goal."),
    show: bool = typer.Option(False, "--show", "-s", help="Print current config and exit."),
):
    """View or update configuration."""
    updates: dict = {}
    if daily_hours is not None:
        if daily_hours <= 0:
            raise typer.BadParameter("daily-hours must be greater than 0.")
        updates["daily_hours"] = daily_hours
    if weekly_hours is not None:
        if weekly_hours <= 0:
            raise typer.BadParameter("weekly-hours must be greater than 0.")
        updates["weekly_hours"] = weekly_hours
    if alert is not None:
        if alert < 0:
            raise typer.BadParameter("alert must be >= 0.")
        updates["alert_minutes"] = alert

    if updates:
        db.set_config(updates)

    cfg = db.get_config()
    t = Table(box=box.ROUNDED, show_header=True, header_style="bold dim")
    t.add_column("Setting", style="dim")
    t.add_column("Value")
    t.add_row("Daily Hours", cfg["daily_hours"])
    t.add_row("Weekly Hours", cfg["weekly_hours"])
    t.add_row("Alert (minutes before goal)", cfg["alert_minutes"])
    console.print(Panel(t, title="[bold]Configuration[/bold]", border_style="blue", expand=False))


@app.command()
def log(
    days: int = typer.Option(7, "--days", "-n", help="Number of past days to show."),
    csv: bool = typer.Option(False, "--csv", help="Output as CSV instead of a table."),
):
    """Show a log of recent work sessions."""
    cfg = db.get_config()
    daily_hours = float(cfg["daily_hours"])
    target_secs = daily_hours * 3600

    since = (date.today() - timedelta(days=days - 1)).isoformat()
    sessions = db.get_sessions_since(since)

    now_dt = datetime.now(timezone.utc)

    by_date: dict[str, dict] = {}
    for s in sessions:
        d = s["date"]
        if d not in by_date:
            by_date[d] = {"work": 0.0, "break": 0.0}
        start = datetime.fromisoformat(s["start_time"])
        end = datetime.fromisoformat(s["end_time"]) if s["end_time"] else now_dt
        elapsed = max(0.0, (end - start).total_seconds())
        by_date[d][s["session_type"]] += elapsed

    if csv:
        print("date,work_seconds,break_seconds,target_seconds,diff_seconds")
        for d in sorted(by_date):
            w = by_date[d]["work"]
            b = by_date[d]["break"]
            diff = w - target_secs
            print(f"{d},{w:.0f},{b:.0f},{target_secs:.0f},{diff:.0f}")
        return

    t = Table(box=box.ROUNDED, show_header=True, header_style="bold dim")
    t.add_column("Date", style="dim")
    t.add_column("Work")
    t.add_column("Break")
    t.add_column("Target")
    t.add_column("Diff")

    for d in sorted(by_date):
        w = by_date[d]["work"]
        b = by_date[d]["break"]
        diff = w - target_secs
        diff_text = Text(fmt_signed_hm(diff))
        diff_text.stylize("bold yellow" if diff > 0 else "dim red")
        t.add_row(d, fmt_hm(w), fmt_hm(b), fmt_hm(target_secs), diff_text)

    if not by_date:
        console.print("[dim]No sessions found for the selected period.[/dim]")
    else:
        console.print(Panel(t, title=f"[bold]Work Log — last {days} day(s)[/bold]", border_style="blue", expand=False))


@app.command(name="help")
def help_cmd():
    """Show all available commands with descriptions and examples."""
    commands = [
        ("wt", "Show current status (same as wt status)", "wt"),
        ("wt start", "Start a new work session", "wt start"),
        ("wt pause", "Pause work and start a break", "wt pause"),
        ("wt resume", "End break and resume working", "wt resume"),
        ("wt stop", "Stop the timer for end of day", "wt stop"),
        ("wt status", "Show current timer state and today's progress", "wt status"),
        ("wt dashboard", "Live-updating dashboard (day/week/month); exit with Ctrl-C", "wt dashboard --refresh 10"),
        ("wt config", "View or update configuration (daily hours, weekly hours, alert)", "wt config --daily-hours 8 --weekly-hours 40 --alert 20"),
        ("wt log", "Show a log of recent work sessions", "wt log --days 30 --csv"),
        ("wt reset", "Delete all sessions for today and reset timer to idle", "wt reset --force"),
        ("wt help", "Show this help overview", "wt help"),
    ]

    t = Table(box=box.ROUNDED, show_header=True, header_style="bold dim", expand=False)
    t.add_column("Command", style="bold cyan", no_wrap=True)
    t.add_column("Description")
    t.add_column("Example", style="dim")

    for cmd, desc, example in commands:
        t.add_row(cmd, desc, example)

    console.print()
    console.print(Panel(
        t,
        title="[bold]Work Timer — Command Reference[/bold]",
        border_style="blue",
        expand=False,
    ))
    console.print(
        "[dim]Run any command with [bold]--help[/bold] for full option details, e.g. [bold]wt config --help[/bold][/dim]\n"
    )


@app.command()
def reset(
    force: bool = typer.Option(False, "--force", "-f", help="Skip confirmation prompt."),
):
    """Delete all sessions for today and reset the timer to idle."""
    today = date.today().isoformat()
    worked = db.get_day_seconds(today)
    sessions = [s for s in db.get_sessions_since(today) if s["date"] == today]
    count = len(sessions)

    if not force:
        console.print(
            f"[yellow]This will delete all [bold]{count}[/bold] session(s) for today "
            f"([bold]{fmt_hm(worked)}[/bold] logged). Continue?[/yellow]"
        )
        confirm = typer.prompt("", default="N")
        if confirm.strip().lower() != "y":
            console.print("[dim]Aborted.[/dim]")
            raise typer.Exit()

    # Close active session first so delete_day_sessions catches it
    db.close_active_session()
    deleted = db.delete_day_sessions(today)
    console.print(Panel(
        f"[green]Cleared [bold]{deleted}[/bold] session(s). Timer is now idle.[/green]",
        border_style="green",
        expand=False,
    ))
