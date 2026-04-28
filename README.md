# Work Timer CLI

A terminal-based work time tracker. Log your sessions, take breaks, track overtime, and view daily/weekly/monthly progress — all from the command line.

## Installation

```bash
pip install -e .
```

This installs the `wt` command globally.

## Quick Start

```bash
wt start       # begin your work day
wt pause       # take a break
wt resume      # back to work
wt stop        # end your day
wt help        # show all commands at a glance
```

---

## Commands

### `wt help`
Prints a formatted reference table of all available commands with descriptions and usage examples directly in the terminal.

```
$ wt help
╭────────────────────── Work Timer — Command Reference ──────────────────────╮
│ Command        │ Description                                  │ Example     │
│ wt             │ Show current status (same as wt status)      │ wt          │
│ wt start       │ Start a new work session                     │ wt start    │
│ wt pause       │ Pause work and start a break                 │ wt pause    │
│ wt resume      │ End break and resume working                 │ wt resume   │
│ wt stop        │ Stop the timer for end of day                │ wt stop     │
│ ...            │ ...                                          │ ...         │
╰────────────────────────────────────────────────────────────────────────────╯
Run any command with --help for full option details, e.g. wt config --help
```

---

### `wt start`
Starts a new work session. The timer must be idle.

```
$ wt start
╭───────────────────────────────╮
│ Work session started at 09:00 │
╰───────────────────────────────╯
```

---

### `wt pause`
Pauses the timer and starts a break. Logs how long the current work session lasted.

```
$ wt pause
╭──────────────────────────────────────────────╮
│ Break started. Session logged: 01:32:10      │
╰──────────────────────────────────────────────╯
```

---

### `wt resume`
Ends the break and resumes working. Shows how long the break lasted.

```
$ wt resume
╭──────────────────────────────────────╮
│ Work resumed. Break lasted: 00:12:45 │
╰──────────────────────────────────────╯
```

---

### `wt stop`
Stops the timer and prints a summary of the day including total work time, break time, and whether you hit your daily target.

```
$ wt stop
╭─────── Day Summary ────────╮
│ Total Worked │ 7h 32m      │
│ Break Time   │ 0h 45m      │
│ Daily Target │ 7h 00m      │
│ Overtime     │ +0h 32m     │
╰─────────────────────────────╯
```

---

### `wt status`
Prints the current state and today's progress in a single panel. Useful for a quick check without opening the dashboard.

```
$ wt status
╭──────────────────── Work Timer ────────────────────╮
│ State:        WORKING  (since 09:00)               │
│ Today:        ████████████░░░░░░░░░░░░░░░░  42.8%  │
│ Worked:       3h 00m                               │
│ Target:       7h 00m                               │
│ Remaining:    4h 00m                               │
╰────────────────────────────────────────────────────╯
```

Running `wt` with no subcommand also shows this panel.

---

### `wt dashboard`
Opens a live-refreshing terminal dashboard showing day, week, and month progress bars. Displays overtime once you exceed your daily target. Exit with `Ctrl-C`.

```
$ wt dashboard
$ wt dashboard --refresh 10   # poll week/month data every 10s instead of 5s
```

The dashboard also fires alerts (terminal output + macOS desktop notification) as you approach your daily goal.

---

### `wt config`
View or update your configuration.

```bash
wt config                        # show current settings
wt config --show                 # same as above
wt config --daily-hours 8        # set daily target to 8 hours
wt config --weekly-hours 40      # set weekly target to 40 hours
wt config --alert 20             # alert 20 minutes before daily goal
wt config -d 8 -w 40 -a 20      # update all three at once
```

**Defaults:**

| Setting | Default |
|---|---|
| Daily hours | 7 |
| Weekly hours | 35 |
| Alert (minutes before goal) | 30 |

---

### `wt log`
Shows a table of recent work sessions with overtime/undertime highlighted per day.

```bash
wt log                  # last 7 days (default)
wt log --days 30        # last 30 days
wt log --csv            # output as CSV for piping or spreadsheet import
```

```
$ wt log
╭──────── Work Log — last 7 day(s) ─────────╮
│ Date       │ Work   │ Break  │ Target │ Diff    │
│ 2026-04-28 │ 7h 32m │ 0h 45m │ 7h 00m │ +0h 32m │
│ 2026-04-27 │ 6h 45m │ 1h 00m │ 7h 00m │ -0h 15m │
╰────────────────────────────────────────────╯
```

Overtime is highlighted in yellow, undertime in red.

---

### `wt reset`
Deletes all sessions for the current day and resets the timer to idle. Useful if you accidentally started the timer or want a clean slate.

```bash
wt reset          # prompts for confirmation
wt reset --force  # skips the confirmation prompt
```

```
$ wt reset
This will delete all 3 session(s) for today (3h 12m logged). Continue?
 [N]: y
╭──────────────────────────────────────────╮
│ Cleared 3 session(s). Timer is now idle. │
╰──────────────────────────────────────────╯
```

---

## Overtime Tracking

Overtime is calculated automatically against your configured daily and weekly targets.

- **Positive** (e.g. `+0h 32m`) — you worked more than your target. Shown in yellow.
- **Negative** (e.g. `-1h 15m`) — you haven't reached your target yet. Shown in red.

Monthly overtime is based on the number of working days (Mon–Fri) that have elapsed so far in the current month, so it stays accurate throughout the month rather than projecting the full-month target.

---

## Alerts

While `wt dashboard` is open, you'll receive alerts as you approach your daily goal:

| Trigger | Output |
|---|---|
| `alert_minutes` remaining (default: 30 min) | Yellow warning line + macOS notification |
| 10 minutes remaining | Red warning line |
| Goal reached | Green confirmation + macOS notification |

Each alert fires only once per dashboard session.

---

## Data Storage

Sessions are stored in SQLite. The database location is resolved in this order:

1. `$WORKTIME_DB` environment variable (useful for testing)
2. `../daily-work/worktime.db` — shared with the sibling web app if present
3. `~/.local/share/work-timer/worktime.db` — default standalone location

If you're running both the CLI and the [daily-work](../daily-work/) Flask web app, they share the same database automatically.
