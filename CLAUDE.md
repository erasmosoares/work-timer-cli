# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Commands

```bash
# Install (editable, from project root)
pip install -e .

# Run all tests
pytest tests/ -v

# Run a single test file
pytest tests/test_database.py -v

# Run a single test
pytest tests/test_overtime.py::test_overtime_positive -v

# Use the CLI (uses the shared sibling database by default)
wt --help

# Override the database path (useful for manual testing without touching real data)
WORKTIME_DB=/tmp/test.db wt start
```

## Architecture

The `wt` CLI is a single-process, stateless app backed by SQLite. Every command opens the DB, reads/writes, prints output, and exits — except `wt dashboard`, which runs a `rich.live.Live` loop until Ctrl-C.

### Database sharing

`database.py` resolves `DB_PATH` at import time via `_resolve_db_path()`. Priority order:
1. `$WORKTIME_DB` env var (used by tests and manual overrides)
2. `../daily-work/worktime.db` — the sibling Flask web app's database, so both apps share live data
3. `~/.local/share/work-timer/worktime.db` — XDG fallback when the sibling directory doesn't exist

### Timer state machine

State is derived on every read from the `work_sessions` table — there is no persisted "state" field:
- **idle** — no row with `end_time IS NULL`
- **working** — open row with `session_type = 'work'`
- **break** — open row with `session_type = 'break'`

Transitions always close the active session before opening the next one. `_require_state()` / `_require_not_idle()` in `main.py` enforce valid transitions and exit with code 1 on violations.

### Module responsibilities

| Module | Responsibility |
|---|---|
| `database.py` | All SQLite reads/writes; schema init; state derivation; the three aggregate queries (day/week/month seconds) |
| `overtime.py` | Pure calculations: `OvertimeResult` dataclass, daily/weekly/monthly overtime as signed seconds |
| `alerts.py` | Three-tier alert logic (alert threshold → 10 min → goal reached); macOS `osascript` notifications; `alert_flags` dict prevents repeated firing |
| `display.py` | All Rich rendering: `fmt_hms`/`fmt_hm`/`fmt_signed_hm` formatters, `show_quick_status`, `show_day_summary`, `render_dashboard_layout` |
| `main.py` | Typer app; all nine commands; `db.init_db()` is called on every invocation via the `@app.callback` |

### Dashboard performance pattern

`wt dashboard` avoids high-frequency DB reads by splitting data into two tiers:
- **Day seconds**: re-fetched from the DB on every 0.25s tick (one lightweight query)
- **Week/month seconds + config**: re-fetched every `--refresh` seconds (default 5), since these queries scan more rows

### Tests

Tests use `monkeypatch.setenv("WORKTIME_DB", ...)` + `importlib.reload(dbmod)` to point the module at a fresh `tmp_path` database per test. The `isolated_db` fixture is `autouse=True` in `test_database.py`, so every test there gets a clean slate automatically.
