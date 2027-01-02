"""Tiny SQLite store: users, sessions, sprite mapping, daily usage.

Passwords are stored as scrypt hashes, never in plain text. Usernames
are stored lowercased so uniqueness is case-insensitive.

Legacy rows from the old name-only login have a NULL password_hash.
Registering with that same username claims the row: the password is
set and the existing sprite mapping is kept.
"""
import hashlib
import hmac
import re
import secrets
import sqlite3
import threading
import time

_lock = threading.Lock()
_USERNAME_RE = re.compile(r"^[A-Za-z0-9_.\-]{3,32}$")

# scrypt work factors. n=16384, r=8, p=1 is the usual interactive login
# setting and takes well under a tenth of a second here.
_SCRYPT_N = 16384
_SCRYPT_R = 8
_SCRYPT_P = 1


class AuthError(Exception):
    """Login or registration problem with an HTTP status for the server."""

    def __init__(self, message, status=400):
        super().__init__(message)
        self.status = status


def hash_password(password):
    salt = secrets.token_bytes(16)
    digest = hashlib.scrypt(
        password.encode("utf-8"),
        salt=salt,
        n=_SCRYPT_N,
        r=_SCRYPT_R,
        p=_SCRYPT_P,
        dklen=32,
        maxmem=64 * 1024 * 1024,
    )
    return "scrypt${}${}${}${}${}".format(
        _SCRYPT_N, _SCRYPT_R, _SCRYPT_P, salt.hex(), digest.hex()
    )


def verify_password(password, stored):
    try:
        scheme, n, r, p, salt_hex, hash_hex = stored.split("$")
        if scheme != "scrypt":
            return False
        expected = bytes.fromhex(hash_hex)
        digest = hashlib.scrypt(
            password.encode("utf-8"),
            salt=bytes.fromhex(salt_hex),
            n=int(n),
            r=int(r),
            p=int(p),
            dklen=len(expected),
            maxmem=64 * 1024 * 1024,
        )
    except (ValueError, AttributeError):
        return False
    return hmac.compare_digest(digest, expected)


def _validate(username, password):
    username = (username or "").strip()
    if not _USERNAME_RE.match(username):
        raise AuthError(
            "Username must be 3 to 32 characters: letters, numbers, "
            "underscore, dot or hyphen."
        )
    if not password or len(password) < 6:
        raise AuthError("Password must be at least 6 characters.")
    return username.lower()


def _public(row):
    user = dict(row)
    user.pop("password_hash", None)
    user["username"] = user["name"]
    return user


class DB:
    def __init__(self, path, session_days=30):
        self.session_days = session_days
        self.conn = sqlite3.connect(path, check_same_thread=False)
        self.conn.row_factory = sqlite3.Row
        self.conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS users (
                id INTEGER PRIMARY KEY,
                name TEXT UNIQUE NOT NULL,
                sprite TEXT,
                created_at INTEGER NOT NULL,
                password_hash TEXT,
                sprite_status TEXT,
                sprite_error TEXT,
                sprite_updated_at INTEGER
            );
            CREATE TABLE IF NOT EXISTS sessions (
                token TEXT PRIMARY KEY,
                user_id INTEGER NOT NULL,
                expires_at INTEGER
            );
            CREATE TABLE IF NOT EXISTS usage (
                user_id INTEGER NOT NULL,
                day TEXT NOT NULL,
                runs INTEGER NOT NULL DEFAULT 0,
                PRIMARY KEY (user_id, day)
            );
            """
        )
        self._migrate()
        self.conn.commit()

    def _migrate(self):
        """Add columns that older databases on the volume may not have."""
        wanted = {
            "users": {"password_hash": "TEXT", "sprite_status": "TEXT",
                      "sprite_error": "TEXT", "sprite_updated_at": "INTEGER"},
            "sessions": {"expires_at": "INTEGER"},
        }
        for table, columns in wanted.items():
            existing = {
                row["name"]
                for row in self.conn.execute(f"PRAGMA table_info({table})")
            }
            for column, kind in columns.items():
                if column not in existing:
                    self.conn.execute(
                        f"ALTER TABLE {table} ADD COLUMN {column} {kind}"
                    )

    def _user_by_name(self, username):
        return self.conn.execute(
            "SELECT * FROM users WHERE name = ?", (username,)
        ).fetchone()

    def _new_session(self, user_id):
        token = secrets.token_urlsafe(32)
        expires_at = int(time.time()) + self.session_days * 86400
        self.conn.execute(
            "INSERT INTO sessions (token, user_id, expires_at) VALUES (?, ?, ?)",
            (token, user_id, expires_at),
        )
        self.conn.commit()
        return token

    def register(self, username, password, *, allow_claim=True):
        """Create an account, or claim a legacy name-only row.

        Returns (session_token, user). The sprite mapping of a claimed
        legacy row is kept as is.
        """
        username = _validate(username, password)
        with _lock:
            user = self._user_by_name(username)
            if user is not None and (user["password_hash"] or not allow_claim):
                raise AuthError("username taken", status=409)
            if user is None:
                self.conn.execute(
                    "INSERT INTO users (name, created_at, password_hash) "
                    "VALUES (?, ?, ?)",
                    (username, int(time.time()), hash_password(password)),
                )
            else:
                # Legacy name-only account: set the password, keep sprite.
                self.conn.execute(
                    "UPDATE users SET password_hash = ? WHERE id = ?",
                    (hash_password(password), user["id"]),
                )
            self.conn.commit()
            user = self._user_by_name(username)
            return self._new_session(user["id"]), _public(user)

    def login(self, username, password):
        """Check the password and return (session_token, user)."""
        username = (username or "").strip().lower()
        with _lock:
            user = self._user_by_name(username)
            if user is not None and not user["password_hash"]:
                raise AuthError(
                    "This username was created before passwords. Register "
                    "with the same username to set a password and keep "
                    "your Sprite.",
                    status=401,
                )
            if user is None or not verify_password(password or "", user["password_hash"]):
                raise AuthError("Wrong username or password.", status=401)
            return self._new_session(user["id"]), _public(user)

    def user_for_token(self, token):
        if not token:
            return None
        with _lock:
            row = self.conn.execute(
                "SELECT u.*, s.expires_at AS session_expires_at "
                "FROM sessions s JOIN users u ON u.id = s.user_id "
                "WHERE s.token = ?",
                (token,),
            ).fetchone()
            if row is None:
                return None
            expires_at = row["session_expires_at"]
            # Legacy sessions have no expiry. Treat them as expired so
            # everyone logs in again with a password.
            if not expires_at or expires_at <= int(time.time()):
                self.conn.execute("DELETE FROM sessions WHERE token = ?", (token,))
                self.conn.commit()
                return None
            user = _public(row)
            user.pop("session_expires_at", None)
            return user

    def delete_session(self, token):
        if not token:
            return
        with _lock:
            self.conn.execute("DELETE FROM sessions WHERE token = ?", (token,))
            self.conn.commit()

    def set_sprite(self, user_id, sprite_name, status="ready", error=None):
        with _lock:
            self.conn.execute(
                "UPDATE users SET sprite = ?, sprite_status = ?, "
                "sprite_error = ?, sprite_updated_at = ? WHERE id = ?",
                (sprite_name, status, error, int(time.time()), user_id),
            )
            self.conn.commit()

    def get_user(self, user_id):
        with _lock:
            row = self.conn.execute(
                "SELECT * FROM users WHERE id = ?", (user_id,)
            ).fetchone()
            return _public(row) if row else None

    def sprite_count(self):
        with _lock:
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
                self.conn.commit()
                return False
            self.conn.execute(
                "UPDATE usage SET runs = runs + 1 WHERE user_id = ? AND day = ?",
                (user_id, day),
            )
            self.conn.commit()
            return True

    def refund_run(self, user_id):
        """Give back one run from today, for example after an agent error."""
        day = time.strftime("%Y-%m-%d")
        with _lock:
            self.conn.execute(
                "UPDATE usage SET runs = MAX(runs - 1, 0) "
                "WHERE user_id = ? AND day = ?",
                (user_id, day),
            )
            self.conn.commit()
