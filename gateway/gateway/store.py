"""SQLite persistence for readings and commands (full implementation).

Schema required by the plan:

    readings(ts, temperature, humidity, soil_moisture, fan, pump,
             node_online, anomaly, anomaly_score)
    commands(ts, source, device, on, result)

`ts` is Unix time in milliseconds, matching the CoreIOT telemetry payload.
"""

from __future__ import annotations

import json
import sqlite3
import time
from pathlib import Path
from typing import Any

DEFAULT_DB_PATH = Path(__file__).resolve().parent.parent / "data" / "gateway.db"
_DB_PATH: Path = DEFAULT_DB_PATH

_READING_BOOL_FIELDS = ("fan", "pump", "node_online", "anomaly")


def now_ms() -> int:
    return int(time.time() * 1000)


def get_db_path() -> Path:
    return _DB_PATH


def set_db_path(path: str | Path) -> None:
    """Point the module at another database file (used by tests/scripts)."""
    global _DB_PATH
    _DB_PATH = Path(path).resolve()
    _DB_PATH.parent.mkdir(parents=True, exist_ok=True)


def _connect() -> sqlite3.Connection:
    _DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(_DB_PATH, timeout=5)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL")
    return conn


def init_db(db_path: str | Path | None = None) -> Path:
    """Create the database and tables if needed. Returns the active path."""
    if db_path is not None:
        set_db_path(db_path)
    with _connect() as conn:
        conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS readings (
                id            INTEGER PRIMARY KEY AUTOINCREMENT,
                ts            INTEGER NOT NULL,
                temperature   REAL,
                humidity      REAL,
                soil_moisture INTEGER,
                fan           INTEGER NOT NULL DEFAULT 0,
                pump          INTEGER NOT NULL DEFAULT 0,
                node_online   INTEGER NOT NULL DEFAULT 0,
                anomaly       INTEGER NOT NULL DEFAULT 0,
                anomaly_score REAL
            );
            CREATE INDEX IF NOT EXISTS idx_readings_ts ON readings(ts);

            CREATE TABLE IF NOT EXISTS commands (
                id     INTEGER PRIMARY KEY AUTOINCREMENT,
                ts     INTEGER NOT NULL,
                source TEXT NOT NULL,
                device TEXT NOT NULL,
                "on"   INTEGER NOT NULL,
                result TEXT
            );
            CREATE INDEX IF NOT EXISTS idx_commands_ts ON commands(ts);
            """
        )
    return _DB_PATH


def _as_bool(value: Any) -> bool:
    if isinstance(value, str):
        return value.strip().lower() in ("1", "true", "yes", "on")
    return bool(value)


def _reading_row(row: sqlite3.Row) -> dict[str, Any]:
    item = dict(row)
    for key in _READING_BOOL_FIELDS:
        if key in item:
            item[key] = _as_bool(item[key])
    return item


def insert_reading(
    ts: int,
    temperature: float | None,
    humidity: float | None,
    soil_moisture: int | None,
    fan: bool,
    pump: bool,
    node_online: bool,
    anomaly: bool = False,
    anomaly_score: float | None = None,
) -> int:
    """Insert one reading and return its row id."""
    with _connect() as conn:
        cursor = conn.execute(
            """
            INSERT INTO readings
                (ts, temperature, humidity, soil_moisture, fan, pump,
                 node_online, anomaly, anomaly_score)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                int(ts),
                temperature,
                humidity,
                soil_moisture,
                int(bool(fan)),
                int(bool(pump)),
                int(bool(node_online)),
                int(bool(anomaly)),
                None if anomaly_score is None else float(anomaly_score),
            ),
        )
        return int(cursor.lastrowid or 0)


def insert_command(
    source: str,
    device: str,
    on: bool,
    result: Any,
    ts: int | None = None,
) -> int:
    """Log a command coming from "ui", "rpc" or "api"."""
    if not isinstance(result, str):
        result = json.dumps(result, ensure_ascii=False)
    with _connect() as conn:
        cursor = conn.execute(
            """
            INSERT INTO commands (ts, source, device, "on", result)
            VALUES (?, ?, ?, ?, ?)
            """,
            (int(ts if ts is not None else now_ms()), source, device, int(bool(on)), result),
        )
        return int(cursor.lastrowid or 0)


def latest(n: int = 1) -> list[dict[str, Any]]:
    """Return the n newest readings, newest first."""
    limit = max(1, int(n))
    with _connect() as conn:
        rows = conn.execute(
            "SELECT * FROM readings ORDER BY ts DESC, id DESC LIMIT ?", (limit,)
        ).fetchall()
    return [_reading_row(row) for row in rows]


def history(minutes: int = 30) -> list[dict[str, Any]]:
    """Readings from the last `minutes` minutes, oldest first (for charts)."""
    cutoff = now_ms() - max(1, int(minutes)) * 60_000
    with _connect() as conn:
        rows = conn.execute(
            "SELECT * FROM readings WHERE ts >= ? ORDER BY ts ASC, id ASC",
            (cutoff,),
        ).fetchall()
    return [_reading_row(row) for row in rows]


def recent_commands(limit: int = 50) -> list[dict[str, Any]]:
    """Newest commands first, for the UI command history."""
    with _connect() as conn:
        rows = conn.execute(
            "SELECT * FROM commands ORDER BY ts DESC, id DESC LIMIT ?",
            (max(1, int(limit)),),
        ).fetchall()
    result = []
    for row in rows:
        item = dict(row)
        item["on"] = _as_bool(item.get("on"))
        result.append(item)
    return result


def last_successful_auto_pump_start_ms() -> int | None:
    """Persisted cooldown survives a gateway process restart."""
    with _connect() as conn:
        row = conn.execute(
            'SELECT ts FROM commands WHERE source = ? AND device = ? AND "on" = 1 '
            'AND result = ? ORDER BY ts DESC, id DESC LIMIT 1',
            ("auto", "pump", "ok"),
        ).fetchone()
    return int(row["ts"]) if row else None
