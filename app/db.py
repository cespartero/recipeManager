"""SQLite storage. One small file in /data, no ORM."""
import json
import os
import sqlite3
from contextlib import contextmanager
from datetime import datetime

DB_PATH = os.environ.get("DB_PATH", "/data/mealplanner.db")

JSON_COLS = {"ingredients", "instructions", "tags", "sources", "value"}

SCHEMA = """
CREATE TABLE IF NOT EXISTS recipes (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    title TEXT NOT NULL,
    source_url TEXT,
    image_url TEXT,
    description TEXT,
    servings INTEGER,
    prep_mins INTEGER,
    cook_mins INTEGER,
    total_mins INTEGER,
    ingredients TEXT NOT NULL DEFAULT '[]',
    instructions TEXT NOT NULL DEFAULT '[]',
    tags TEXT NOT NULL DEFAULT '[]',
    notes TEXT,
    rating INTEGER,
    favourite INTEGER NOT NULL DEFAULT 0,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS plan_entries (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    date TEXT NOT NULL,
    meal TEXT NOT NULL DEFAULT 'dinner',
    position INTEGER NOT NULL DEFAULT 0,
    recipe_id INTEGER REFERENCES recipes(id) ON DELETE SET NULL,
    title TEXT NOT NULL,
    servings INTEGER,
    notes TEXT,
    status TEXT NOT NULL DEFAULT 'planned',
    rating INTEGER,
    created_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_plan_date ON plan_entries(date);

CREATE TABLE IF NOT EXISTS shopping_items (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL,
    key TEXT NOT NULL,
    qty REAL,
    unit TEXT,
    category TEXT NOT NULL DEFAULT 'Other',
    checked INTEGER NOT NULL DEFAULT 0,
    sources TEXT NOT NULL DEFAULT '[]',
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS settings (
    key TEXT PRIMARY KEY,
    value TEXT NOT NULL
);
"""


def now() -> str:
    return datetime.now().isoformat(timespec="seconds")


def _row(row: sqlite3.Row | None) -> dict | None:
    if row is None:
        return None
    d = dict(row)
    for k in JSON_COLS & d.keys():
        if isinstance(d[k], str):
            try:
                d[k] = json.loads(d[k])
            except json.JSONDecodeError:
                pass
    if "favourite" in d:
        d["favourite"] = bool(d["favourite"])
    if "checked" in d:
        d["checked"] = bool(d["checked"])
    return d


def init():
    os.makedirs(os.path.dirname(DB_PATH) or ".", exist_ok=True)
    with connect() as c:
        c.executescript(SCHEMA)


@contextmanager
def connect():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    conn.execute("PRAGMA journal_mode = WAL")
    try:
        yield conn
        conn.commit()
    finally:
        conn.close()


def all_rows(sql: str, params=()) -> list[dict]:
    with connect() as c:
        return [_row(r) for r in c.execute(sql, params).fetchall()]


def one(sql: str, params=()) -> dict | None:
    with connect() as c:
        return _row(c.execute(sql, params).fetchone())


def execute(sql: str, params=()) -> int:
    """Run a write; returns lastrowid."""
    with connect() as c:
        cur = c.execute(sql, params)
        return cur.lastrowid


def enc(v):
    return json.dumps(v) if isinstance(v, (list, dict)) else v


def get_setting(key: str, default=None):
    r = one("SELECT value FROM settings WHERE key = ?", (key,))
    return r["value"] if r else default


def set_setting(key: str, value):
    execute(
        "INSERT INTO settings(key, value) VALUES(?, ?) "
        "ON CONFLICT(key) DO UPDATE SET value = excluded.value",
        (key, json.dumps(value)),
    )
