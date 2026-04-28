import os
import pytest
from datetime import date, timedelta


@pytest.fixture(autouse=True)
def isolated_db(tmp_path, monkeypatch):
    db_file = tmp_path / "test_worktime.db"
    monkeypatch.setenv("WORKTIME_DB", str(db_file))
    # Re-import to pick up new DB_PATH
    import importlib
    import work_timer.database as dbmod
    importlib.reload(dbmod)
    dbmod.init_db()
    yield dbmod
    # cleanup handled by tmp_path


def test_init_db_creates_tables(isolated_db):
    db = isolated_db
    with db.get_conn() as conn:
        tables = {r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()}
    assert "work_sessions" in tables
    assert "config" in tables


def test_default_config_values(isolated_db):
    db = isolated_db
    cfg = db.get_config()
    assert cfg["daily_hours"] == "7"
    assert cfg["weekly_hours"] == "35"
    assert cfg["alert_minutes"] == "30"


def test_state_machine_transitions(isolated_db):
    db = isolated_db
    assert db.get_current_state() == "idle"

    db.start_session("work")
    assert db.get_current_state() == "working"

    db.close_active_session()
    db.start_session("break")
    assert db.get_current_state() == "break"

    db.close_active_session()
    db.start_session("work")
    assert db.get_current_state() == "working"

    db.close_active_session()
    assert db.get_current_state() == "idle"


def test_day_seconds_accumulation(isolated_db):
    db = isolated_db
    import time
    db.start_session("work")
    time.sleep(0.1)
    db.close_active_session()

    db.start_session("work")
    time.sleep(0.1)
    db.close_active_session()

    # One open session still running
    db.start_session("work")
    time.sleep(0.05)

    total = db.get_day_seconds()
    assert total >= 0.25


def test_reset_deletes_today_only(isolated_db):
    db = isolated_db
    today = date.today().isoformat()
    yesterday = (date.today() - timedelta(days=1)).isoformat()

    # Insert a session for today
    with db.get_conn() as conn:
        conn.execute(
            "INSERT INTO work_sessions (date, start_time, end_time, session_type) VALUES (?, ?, ?, ?)",
            (today, "2026-04-28T09:00:00+00:00", "2026-04-28T10:00:00+00:00", "work"),
        )
        conn.execute(
            "INSERT INTO work_sessions (date, start_time, end_time, session_type) VALUES (?, ?, ?, ?)",
            (yesterday, "2026-04-27T09:00:00+00:00", "2026-04-27T10:00:00+00:00", "work"),
        )
        conn.commit()

    deleted = db.delete_day_sessions(today)
    assert deleted == 1

    with db.get_conn() as conn:
        remaining = conn.execute(
            "SELECT COUNT(*) FROM work_sessions WHERE date = ?", (today,)
        ).fetchone()[0]
        yesterday_count = conn.execute(
            "SELECT COUNT(*) FROM work_sessions WHERE date = ?", (yesterday,)
        ).fetchone()[0]

    assert remaining == 0
    assert yesterday_count == 1


def test_set_config(isolated_db):
    db = isolated_db
    db.set_config({"daily_hours": "8", "weekly_hours": "40"})
    cfg = db.get_config()
    assert cfg["daily_hours"] == "8"
    assert cfg["weekly_hours"] == "40"


def test_get_sessions_since(isolated_db):
    db = isolated_db
    today = date.today().isoformat()
    yesterday = (date.today() - timedelta(days=1)).isoformat()
    two_days_ago = (date.today() - timedelta(days=2)).isoformat()

    with db.get_conn() as conn:
        for d in [today, yesterday, two_days_ago]:
            conn.execute(
                "INSERT INTO work_sessions (date, start_time, end_time, session_type) VALUES (?, ?, ?, ?)",
                (d, f"{d}T09:00:00+00:00", f"{d}T10:00:00+00:00", "work"),
            )
        conn.commit()

    sessions = db.get_sessions_since(yesterday)
    dates = {s["date"] for s in sessions}
    assert today in dates
    assert yesterday in dates
    assert two_days_ago not in dates
