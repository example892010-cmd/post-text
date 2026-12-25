import os
import sqlite3
from pathlib import Path

DB_PATH = os.getenv("DB_PATH", "data/post_maker.sqlite3")

def connect():
    Path(DB_PATH).parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn

def init_db():
    with connect() as conn:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS templates (
                name TEXT PRIMARY KEY COLLATE NOCASE,
                html TEXT NOT NULL,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)
        conn.execute("""
            CREATE TABLE IF NOT EXISTS settings (
                key TEXT PRIMARY KEY,
                value TEXT NOT NULL
            )
        """)

def save_template(name: str, html: str):
    with connect() as conn:
        conn.execute("""
            INSERT INTO templates(name, html) VALUES(?, ?)
            ON CONFLICT(name) DO UPDATE SET
                html=excluded.html,
                updated_at=CURRENT_TIMESTAMP
        """, (name.strip(), html))

def get_template(name: str):
    with connect() as conn:
        row = conn.execute("SELECT html FROM templates WHERE name = ?", (name.strip(),)).fetchone()
        return row["html"] if row else None

def list_templates():
    with connect() as conn:
        rows = conn.execute("SELECT name FROM templates ORDER BY name COLLATE NOCASE").fetchall()
        return [row["name"] for row in rows]

def set_channel(channel: str):
    with connect() as conn:
        conn.execute("""
            INSERT INTO settings(key, value) VALUES('channel_id', ?)
            ON CONFLICT(key) DO UPDATE SET value=excluded.value
        """, (channel,))

def get_channel():
    with connect() as conn:
        row = conn.execute("SELECT value FROM settings WHERE key='channel_id'").fetchone()
        return row["value"] if row else None
