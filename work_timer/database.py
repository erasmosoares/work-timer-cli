import os
import sqlite3
import calendar
from datetime import datetime, timezone, date
from pathlib import Path


def _resolve_db_path() -> Path:
    env = os.environ.get("WORKTIME_DB")
    if env:
        return Path(env)
    sibling = Path(__file__).parent.parent.parent / "daily-work" / "worktime.db"
    if sibling.parent.exists():
        return sibling
    xdg = Path.home() / ".local" / "share" / "work-timer"
    xdg.mkdir(parents=True, exist_ok=True)
    return xdg / "worktime.db"


DB_PATH = _resolve_db_path()

DEFAULT_CONFIG = {
    "daily_hours": "7",
    "weekly_hours": "35",
    "alert_minutes": "30",
}


def get_conn():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    with get_conn() as conn:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS work_sessions (
                id           INTEGER PRIMARY KEY AUTOINCREMENT,
                date         TEXT NOT NULL,
                start_time   TEXT NOT NULL,
                end_time     TEXT,
                session_type TEXT NOT NULL
            )
        """)
        conn.execute("""
            CREATE TABLE IF NOT EXISTS config (
                key   TEXT PRIMARY KEY,
                value TEXT NOT NULL
            )
        """)
        for key, value in DEFAULT_CONFIG.items():
            conn.execute(
                "INSERT OR IGNORE INTO config (key, value) VALUES (?, ?)",
                (key, value),
            )
        conn.commit()


def get_config():
    with get_conn() as conn:
        rows = conn.execute("SELECT key, value FROM config").fetchall()
    return {r["key"]: r["value"] for r in rows}


def set_config(updates: dict):
    with get_conn() as conn:
        for key, value in updates.items():
            conn.execute(
                "INSERT OR REPLACE INTO config (key, value) VALUES (?, ?)",
                (key, str(value)),
            )
        conn.commit()


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def _today() -> str:
    return date.today().isoformat()


def get_active_session():
    with get_conn() as conn:
        row = conn.execute(
            "SELECT * FROM work_sessions WHERE end_time IS NULL ORDER BY id DESC LIMIT 1"
        ).fetchone()
    return dict(row) if row else None


def start_session(session_type: str = "work") -> dict:
    now = _now_iso()
    today = _today()
    with get_conn() as conn:
        cur = conn.execute(
            "INSERT INTO work_sessions (date, start_time, session_type) VALUES (?, ?, ?)",
            (today, now, session_type),
        )
        conn.commit()
        row = conn.execute(
            "SELECT * FROM work_sessions WHERE id = ?", (cur.lastrowid,)
        ).fetchone()
    return dict(row)


def close_active_session() -> dict | None:
    active = get_active_session()
    if not active:
        return None
    now = _now_iso()
    with get_conn() as conn:
        conn.execute(
            "UPDATE work_sessions SET end_time = ? WHERE id = ?",
            (now, active["id"]),
        )
        conn.commit()
    active["end_time"] = now
    return active


def get_current_state() -> str:
    active = get_active_session()
    if not active:
        return "idle"
    return "working" if active["session_type"] == "work" else "break"


def _session_seconds(session: dict, now_dt: datetime) -> float:
    start = datetime.fromisoformat(session["start_time"])
    end = (
        datetime.fromisoformat(session["end_time"])
        if session["end_time"]
        else now_dt
    )
    return max(0.0, (end - start).total_seconds())


def get_day_seconds(target_date: str | None = None) -> float:
    target_date = target_date or _today()
    now_dt = datetime.now(timezone.utc)
    with get_conn() as conn:
        rows = conn.execute(
            "SELECT * FROM work_sessions WHERE date = ? AND session_type = 'work'",
            (target_date,),
        ).fetchall()
    return sum(_session_seconds(dict(r), now_dt) for r in rows)


def get_week_seconds() -> float:
    today = date.today()
    iso = today.isocalendar()
    year, week = iso.year, iso.week
    now_dt = datetime.now(timezone.utc)
    with get_conn() as conn:
        rows = conn.execute(
            "SELECT * FROM work_sessions WHERE session_type = 'work'"
        ).fetchall()
    total = 0.0
    for r in rows:
        d = date.fromisoformat(r["date"])
        di = d.isocalendar()
        if di.year == year and di.week == week:
            total += _session_seconds(dict(r), now_dt)
    return total


def get_month_seconds() -> float:
    today = date.today()
    year, month = today.year, today.month
    now_dt = datetime.now(timezone.utc)
    with get_conn() as conn:
        rows = conn.execute(
            "SELECT * FROM work_sessions WHERE date LIKE ? AND session_type = 'work'",
            (f"{year}-{month:02d}-%",),
        ).fetchall()
    return sum(_session_seconds(dict(r), now_dt) for r in rows)


def get_month_working_days() -> int:
    today = date.today()
    _, days_in_month = calendar.monthrange(today.year, today.month)
    return sum(
        1
        for d in range(1, days_in_month + 1)
        if date(today.year, today.month, d).weekday() < 5
    )


def get_month_elapsed_working_days() -> int:
    today = date.today()
    return sum(
        1
        for d in range(1, today.day + 1)
        if date(today.year, today.month, d).weekday() < 5
    )


def get_status() -> dict:
    active = get_active_session()
    state = get_current_state()
    day_seconds = get_day_seconds()
    return {
        "state": state,
        "elapsed_seconds_today": day_seconds,
        "active_session_start": active["start_time"] if active else None,
        "active_session_type": active["session_type"] if active else None,
    }


def get_sessions_since(since_date: str) -> list[dict]:
    with get_conn() as conn:
        rows = conn.execute(
            "SELECT * FROM work_sessions WHERE date >= ? ORDER BY date, start_time",
            (since_date,),
        ).fetchall()
    return [dict(r) for r in rows]


def delete_day_sessions(target_date: str) -> int:
    with get_conn() as conn:
        cur = conn.execute(
            "DELETE FROM work_sessions WHERE date = ?", (target_date,)
        )
        conn.commit()
    return cur.rowcount
