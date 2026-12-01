import sqlite3
import time

from config import DB_FILE


def init_db():
    conn = sqlite3.connect(DB_FILE)
    c = conn.cursor()
    c.execute("""
        CREATE TABLE IF NOT EXISTS members (
            uid INTEGER PRIMARY KEY,
            first_name TEXT,
            last_name TEXT,
            username TEXT,
            last_seen INTEGER,
            sources TEXT
        )
    """)
    c.execute("""
        CREATE TABLE IF NOT EXISTS channel_members (
            uid INTEGER PRIMARY KEY,
            first_name TEXT,
            last_name TEXT,
            username TEXT,
            joined_at INTEGER
        )
    """)
    c.execute("""
        CREATE TABLE IF NOT EXISTS cooldowns (
            uid INTEGER PRIMARY KEY,
            last_ship INTEGER
        )
    """)
    conn.commit()
    conn.close()


def save_member(uid, first_name=None, last_name=None, username=None, source="message"):
    if not uid:
        return
    now = int(time.time())
    conn = sqlite3.connect(DB_FILE)
    c = conn.cursor()
    c.execute("SELECT sources FROM members WHERE uid = ?", (uid,))
    row = c.fetchone()
    if row:
        old_sources = set((row[0] or "").split(","))
        old_sources.add(source)
        new_sources = ",".join(s for s in old_sources if s)
        c.execute("""
            UPDATE members
            SET first_name = COALESCE(?, first_name),
                last_name = COALESCE(?, last_name),
                username = COALESCE(?, username),
                last_seen = ?,
                sources = ?
            WHERE uid = ?
        """, (first_name, last_name, username, now, new_sources, uid))
    else:
        c.execute("""
            INSERT INTO members (uid, first_name, last_name, username, last_seen, sources)
            VALUES (?, ?, ?, ?, ?, ?)
        """, (uid, first_name, last_name, username, now, source))
    conn.commit()
    conn.close()


def get_all_members():
    conn = sqlite3.connect(DB_FILE)
    c = conn.cursor()
    c.execute("SELECT uid, first_name, last_name, username FROM members")
    rows = c.fetchall()
    conn.close()
    return rows


def clear_members():
    conn = sqlite3.connect(DB_FILE)
    c = conn.cursor()
    c.execute("DELETE FROM members")
    conn.commit()
    conn.close()


def find_uid_by_username(username):
    if not username:
        return None
    uname = username.lstrip("@").lower()
    conn = sqlite3.connect(DB_FILE)
    c = conn.cursor()
    c.execute("SELECT uid FROM members WHERE LOWER(username) = ?", (uname,))
    row = c.fetchone()
    conn.close()
    return row[0] if row else None


def add_channel_member(uid, first_name=None, last_name=None, username=None):
    if not uid:
        return
    now = int(time.time())
    conn = sqlite3.connect(DB_FILE)
    c = conn.cursor()
    c.execute("""
        INSERT INTO channel_members (uid, first_name, last_name, username, joined_at)
        VALUES (?, ?, ?, ?, ?)
        ON CONFLICT(uid) DO UPDATE SET
            first_name = COALESCE(excluded.first_name, channel_members.first_name),
            last_name = COALESCE(excluded.last_name, channel_members.last_name),
            username = COALESCE(excluded.username, channel_members.username)
    """, (uid, first_name, last_name, username, now))
    conn.commit()
    conn.close()


def get_all_channel_members():
    conn = sqlite3.connect(DB_FILE)
    c = conn.cursor()
    c.execute("SELECT uid, first_name, last_name, username FROM channel_members")
    rows = c.fetchall()
    conn.close()
    return rows


def is_channel_member_saved(uid):
    conn = sqlite3.connect(DB_FILE)
    c = conn.cursor()
    c.execute("SELECT 1 FROM channel_members WHERE uid = ?", (uid,))
    row = c.fetchone()
    conn.close()
    return row is not None


def get_last_ship(uid):
    conn = sqlite3.connect(DB_FILE)
    c = conn.cursor()
    c.execute("SELECT last_ship FROM cooldowns WHERE uid = ?", (uid,))
    row = c.fetchone()
    conn.close()
    return row[0] if row else 0


def set_last_ship(uid):
    now = int(time.time())
    conn = sqlite3.connect(DB_FILE)
    c = conn.cursor()
    c.execute("""
        INSERT INTO cooldowns (uid, last_ship) VALUES (?, ?)
        ON CONFLICT(uid) DO UPDATE SET last_ship = excluded.last_ship
    """, (uid, now))
    conn.commit()
    conn.close()
