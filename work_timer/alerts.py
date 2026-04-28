import subprocess
import sys
from rich.console import Console


def _macos_notify(title: str, message: str) -> None:
    if sys.platform != "darwin":
        return
    try:
        subprocess.run(
            ["osascript", "-e", f'display notification "{message}" with title "{title}"'],
            capture_output=True,
            check=False,
        )
    except Exception:
        pass


def check_and_notify(
    worked_seconds: float,
    daily_hours: float,
    alert_minutes: float,
    alert_flags: dict,
    console: Console,
) -> None:
    """Check alert thresholds and print/notify as needed. Mutates alert_flags in-place."""
    target = daily_hours * 3600
    remaining = target - worked_seconds

    if not alert_flags.get("done") and remaining <= 0:
        alert_flags["done"] = True
        alert_flags["ten_min"] = True
        alert_flags["alert"] = True
        console.print("[bold green]Daily goal reached! Great work today.[/bold green]")
        _macos_notify("Work Timer", "Daily goal reached! Great work today.")
        return

    if not alert_flags.get("ten_min") and remaining <= 600:
        alert_flags["ten_min"] = True
        alert_flags["alert"] = True
        mins = int(remaining / 60)
        console.print(f"[bold red]Only {mins} minutes remaining to reach your daily goal![/bold red]")
        return

    if not alert_flags.get("alert") and remaining <= alert_minutes * 60:
        alert_flags["alert"] = True
        mins = int(remaining / 60)
        console.print(f"[bold yellow]{mins} minutes remaining to reach your daily goal.[/bold yellow]")
        _macos_notify("Work Timer", f"{mins} minutes remaining to reach your daily goal.")
