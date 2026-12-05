"""SQLite storage. One small file in /data, no ORM."""
import json
import os
import sqlite3
from contextlib import contextmanager
from datetime import datetime

DB_PATH = os.environ.get("DB_PATH", "/data/mealplanner.db")

JSON_COLS = {"ingredients", "instructions", "tags", "sources", "value", "preferences"}

SCHEMA = """
CREATE TABLE IF NOT EXISTS families (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL,
    preferences TEXT NOT NULL DEFAULT '{}',
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS users (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    username TEXT NOT NULL UNIQUE COLLATE NOCASE,
    display_name TEXT NOT NULL,
    family_id INTEGER REFERENCES families(id) ON DELETE SET NULL,
    is_admin INTEGER NOT NULL DEFAULT 0,
    active INTEGER NOT NULL DEFAULT 1,
    totp_secret TEXT NOT NULL,
    totp_enrolled INTEGER NOT NULL DEFAULT 0,
    last_step INTEGER NOT NULL DEFAULT 0,
    failed_attempts INTEGER NOT NULL DEFAULT 0,
    locked_until TEXT,
    last_login TEXT,
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS sessions (
    token_hash TEXT PRIMARY KEY,
    user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    created_at TEXT NOT NULL,
    expires_at TEXT NOT NULL,
    user_agent TEXT
);

-- Personal access tokens for AI tools connecting over MCP. Only a hash is kept.
CREATE TABLE IF NOT EXISTS api_tokens (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    name TEXT NOT NULL,
    token_hash TEXT NOT NULL UNIQUE,
    hint TEXT NOT NULL,
    created_at TEXT NOT NULL,
    last_used TEXT
);

-- Problems, ideas and questions people send to the app admin.
CREATE TABLE IF NOT EXISTS feedback (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER REFERENCES users(id) ON DELETE SET NULL,
    user_name TEXT NOT NULL,
    family_name TEXT,
    kind TEXT NOT NULL DEFAULT 'problem',
    title TEXT NOT NULL,
    details TEXT,
    page TEXT,
    app_version TEXT,
    device TEXT,
    screenshot TEXT,
    status TEXT NOT NULL DEFAULT 'new',
    reply TEXT,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);

-- One-time links that let a user add their authenticator from anywhere.
CREATE TABLE IF NOT EXISTS invites (
    token_hash TEXT PRIMARY KEY,
    user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    created_at TEXT NOT NULL,
    expires_at TEXT NOT NULL,
    used_at TEXT
);

-- The recipe library is shared by every family.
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
    shared INTEGER NOT NULL DEFAULT 1,  -- 0: only the family that added it can see it
    family_id INTEGER REFERENCES families(id) ON DELETE SET NULL,
    created_by INTEGER REFERENCES users(id) ON DELETE SET NULL,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);

-- What each family thinks of a recipe: kept private to that family.
CREATE TABLE IF NOT EXISTS recipe_family (
    recipe_id INTEGER NOT NULL REFERENCES recipes(id) ON DELETE CASCADE,
    family_id INTEGER NOT NULL REFERENCES families(id) ON DELETE CASCADE,
    rating INTEGER,
    favourite INTEGER NOT NULL DEFAULT 0,
    notes TEXT,
    PRIMARY KEY (recipe_id, family_id)
);

CREATE TABLE IF NOT EXISTS plan_entries (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    family_id INTEGER NOT NULL REFERENCES families(id) ON DELETE CASCADE,
    date TEXT NOT NULL,
    meal TEXT NOT NULL DEFAULT 'dinner',
    position INTEGER NOT NULL DEFAULT 0,
    recipe_id INTEGER REFERENCES recipes(id) ON DELETE SET NULL,
    title TEXT NOT NULL,
    servings INTEGER,
    notes TEXT,
    status TEXT NOT NULL DEFAULT 'planned',
    rating INTEGER,
    listed_at TEXT,
    created_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_plan_family_date ON plan_entries(family_id, date);

-- A family's note for a day, e.g. "Office day" or "Appointment at 5".
CREATE TABLE IF NOT EXISTS day_notes (
    family_id INTEGER NOT NULL REFERENCES families(id) ON DELETE CASCADE,
    date TEXT NOT NULL,
    note TEXT NOT NULL,
    PRIMARY KEY (family_id, date)
);

CREATE TABLE IF NOT EXISTS shopping_items (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    family_id INTEGER NOT NULL REFERENCES families(id) ON DELETE CASCADE,
    name TEXT NOT NULL,
    key TEXT NOT NULL,
    qty REAL,
    unit TEXT,
    category TEXT NOT NULL DEFAULT 'Other',
    checked INTEGER NOT NULL DEFAULT 0,
    sources TEXT NOT NULL DEFAULT '[]',
    created_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_shop_family ON shopping_items(family_id);

-- Which supermarket aisle each ingredient is in, shared by everyone. source: 'ai' or 'user' (a person's choice wins).
CREATE TABLE IF NOT EXISTS ingredient_aisles (
    key TEXT PRIMARY KEY,
    category TEXT NOT NULL,
    source TEXT NOT NULL,
    updated_at TEXT NOT NULL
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
    for k in ("favourite", "checked", "is_admin", "active", "totp_enrolled", "can_edit"):
        if k in d and d[k] is not None:
            d[k] = bool(d[k])
    return d


# Columns added after the first release: (table, column, definition). Applied on start-up if missing.
MIGRATIONS = [
    ("plan_entries", "listed_at", "TEXT"),  # when this meal's ingredients were last added to the shopping list
    ("recipes", "shared", "INTEGER NOT NULL DEFAULT 1"),  # existing recipes stay in the shared library
]


def init():
    os.makedirs(os.path.dirname(DB_PATH) or ".", exist_ok=True)
    with connect() as c:
        c.executescript(SCHEMA)
        for table, column, definition in MIGRATIONS:
            cols = {r["name"] for r in c.execute(f"PRAGMA table_info({table})")}
            if column not in cols:
                c.execute(f"ALTER TABLE {table} ADD COLUMN {column} {definition}")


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
