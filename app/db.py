"""Tiny SQLite store: users, sessions, sprite mapping, daily usage."""
import secrets
import sqlite3
import threading
import time

_lock = threading.Lock()


class DB:
    def __init__(self, path):
        self.conn = sqlite3.connect(path, check_same_thread=False)
        self.conn.row_factory = sqlite3.Row
        self.conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS users (
                id INTEGER PRIMARY KEY,
                name TEXT UNIQUE NOT NULL,
                sprite TEXT,
                created_at INTEGER NOT NULL
            );
            CREATE TABLE IF NOT EXISTS sessions (
                token TEXT PRIMARY KEY,
                user_id INTEGER NOT NULL
            );
            CREATE TABLE IF NOT EXISTS usage (
                user_id INTEGER NOT NULL,
                day TEXT NOT NULL,
                runs INTEGER NOT NULL DEFAULT 0,
                PRIMARY KEY (user_id, day)
            );
            """
        )
        self.conn.commit()

    def login(self, name):
        """Get or create the user, return a fresh session token."""
        with _lock:
            self.conn.execute(
                "INSERT OR IGNORE INTO users (name, created_at) VALUES (?, ?)",
                (name, int(time.time())),
            )
            user = self.conn.execute(
                "SELECT * FROM users WHERE name = ?", (name,)
            ).fetchone()
            token = secrets.token_urlsafe(24)
            self.conn.execute(
                "INSERT INTO sessions (token, user_id) VALUES (?, ?)",
                (token, user["id"]),
            )
            self.conn.commit()
            return token, dict(user)

    def user_for_token(self, token):
        if not token:
            return None
        row = self.conn.execute(
            "SELECT u.* FROM sessions s JOIN users u ON u.id = s.user_id "
            "WHERE s.token = ?",
            (token,),
        ).fetchone()
        return dict(row) if row else None

    def set_sprite(self, user_id, sprite_name):
        with _lock:
            self.conn.execute(
                "UPDATE users SET sprite = ? WHERE id = ?", (sprite_name, user_id)
            )
            self.conn.commit()

    def sprite_count(self):
        return self.conn.execute(
            "SELECT COUNT(*) c FROM users WHERE sprite IS NOT NULL"
        ).fetchone()["c"]

    def use_run(self, user_id, limit):
        """Count one agent run today. False when the daily limit is hit."""
        day = time.strftime("%Y-%m-%d")
        with _lock:
            self.conn.execute(
                "INSERT INTO usage (user_id, day, runs) VALUES (?, ?, 0) "
                "ON CONFLICT(user_id, day) DO NOTHING",
                (user_id, day),
            )
            row = self.conn.execute(
                "SELECT runs FROM usage WHERE user_id = ? AND day = ?",
                (user_id, day),
            ).fetchone()
            if row["runs"] >= limit:
                return False
            self.conn.execute(
                "UPDATE usage SET runs = runs + 1 WHERE user_id = ? AND day = ?",
                (user_id, day),
            )
            self.conn.commit()
            return True
