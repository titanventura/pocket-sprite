"""Orchestrator: the front door.

Accounts, cookie sessions, file upload and download, rate limits,
Sprite creation, and routing requests to the agent on each user's
Sprite. The thinking happens there, not here.
"""
import hmac
import json
import mimetypes
import os
import threading
import time
import urllib.parse
from http.cookies import SimpleCookie
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from app.config import config
from app.db import DB, AuthError
from app.sprites import SpritesClient, TooLargeError, sprite_name_for
from app.web import PAGE

db = DB(config.db_path, session_days=config.session_days)
sprites = SpritesClient(config)

MAX_JSON_BYTES = 1024 * 1024

# Failed invite-code attempts per client address, to slow guessing.
_invite_failures = {}
_invite_lock = threading.Lock()
INVITE_MAX_FAILURES = 10
INVITE_WINDOW_SECONDS = 3600


def _public_user(user):
    return {"username": user["name"], "sprite": user["sprite"]}


class Handler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    # -- sending ---------------------------------------------------------

    def _send(self, code, body, content_type, extra_headers=None):
        self.send_response(code)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        for name, value in (extra_headers or {}).items():
            self.send_header(name, value)
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(body)

    def _send_json(self, code, payload, extra_headers=None):
        self._send(
            code,
            json.dumps(payload).encode(),
            "application/json",
            extra_headers,
        )

    def _error(self, code, message):
        self._send_json(code, {"error": message})

    # -- request helpers ---------------------------------------------------

    def _body_bytes(self, limit):
        length = int(self.headers.get("Content-Length") or 0)
        if length < 0:
            raise ValueError("bad Content-Length")
        if length > limit:
            # Do not read an oversized body into a keep-alive connection.
            self.close_connection = True
            raise TooLargeError("request body too large")
        return self.rfile.read(length) if length else b""

    def _body_json(self):
        raw = self._body_bytes(MAX_JSON_BYTES)
        if not raw:
            return {}
        try:
            data = json.loads(raw)
        except json.JSONDecodeError:
            raise ValueError("request body must be JSON")
        if not isinstance(data, dict):
            raise ValueError("request body must be a JSON object")
        return data

    def _session_token(self):
        cookie = SimpleCookie()
        try:
            cookie.load(self.headers.get("Cookie", ""))
        except Exception:
            return None
        morsel = cookie.get("session")
        return morsel.value if morsel else None

    def _user(self):
        return db.user_for_token(self._session_token())

    def _require_user(self):
        user = self._user()
        if not user:
            self._error(401, "login first")
        return user

    def _cookie_header(self, token, max_age):
        parts = [
            f"session={token}",
            "HttpOnly",
            "Path=/",
            f"Max-Age={max_age}",
            "SameSite=Lax",
        ]
        proto = (self.headers.get("X-Forwarded-Proto") or "").split(",")[0].strip()
        if proto == "https":
            parts.append("Secure")
        return {"Set-Cookie": "; ".join(parts)}

    def _auth_reply(self, token, user):
        max_age = config.session_days * 86400
        self._send_json(
            200, {"user": _public_user(user)}, self._cookie_header(token, max_age)
        )

    def _ensure_sprite(self, user):
        """Create the user's Sprite if needed and bring its agent to v2."""
        name = user["sprite"]
        if not name:
            if db.sprite_count() >= config.max_sprites:
                raise RuntimeError("Demo is full right now, please try later.")
            name = sprite_name_for(user["name"], config.sprite_prefix)
        sprites.ensure(name)
        db.set_sprite(user["id"], name, "ready")
        return name

    # -- routing -----------------------------------------------------------

    def do_GET(self):
        try:
            parsed = urllib.parse.urlparse(self.path)
            query = urllib.parse.parse_qs(parsed.query)
            if parsed.path == "/":
                self._send(200, PAGE.encode(), "text/html; charset=utf-8")
            elif parsed.path == "/api/me":
                self.me()
            elif parsed.path == "/api/files":
                self.list_files()
            elif parsed.path == "/api/files/download":
                self.download(query)
            else:
                self._error(404, "not found")
        except Exception as exc:
            self._handle_error(exc)

    def do_POST(self):
        try:
            parsed = urllib.parse.urlparse(self.path)
            query = urllib.parse.parse_qs(parsed.query)
            routes = {
                "/api/register": lambda: self.register(),
                "/api/login": lambda: self.login(),
                "/api/logout": lambda: self.logout(),
                "/api/sprite/ensure": lambda: self.ensure_sprite(),
                "/api/files/upload": lambda: self.upload(query),
                "/api/files/delete": lambda: self.delete_file(),
                "/api/ask": lambda: self.ask(),
            }
            handler = routes.get(parsed.path)
            if handler:
                handler()
            else:
                self._error(404, "not found")
        except Exception as exc:
            self._handle_error(exc)

    def _handle_error(self, exc):
        try:
            if isinstance(exc, AuthError):
                self._error(exc.status, str(exc))
            elif isinstance(exc, TooLargeError):
                self._error(413, str(exc))
            elif isinstance(exc, FileNotFoundError):
                self._error(404, str(exc) or "not found")
            elif isinstance(exc, ValueError):
                self._error(400, str(exc))
            elif isinstance(exc, (BrokenPipeError, ConnectionResetError)):
                pass
            else:
                self._error(500, str(exc))
        except (BrokenPipeError, ConnectionResetError):
            pass

    # -- accounts ----------------------------------------------------------

    def _client_address(self):
        forwarded = self.headers.get("X-Forwarded-For", "")
        if forwarded:
            return forwarded.split(",")[0].strip()
        return self.client_address[0]

    def _check_invite(self, supplied):
        """Registration, including claiming a legacy account, needs the
        invite code from the INVITE_CODE secret. Login never does.
        Returns an error message, or None when registration may proceed."""
        expected = os.environ.get("INVITE_CODE", "")
        if not expected:
            # Local mock mode may run without a code; a real deployment
            # without the secret fails closed instead of opening up.
            return None if sprites.mock else "Registration is closed right now."
        address = self._client_address()
        now = time.time()
        with _invite_lock:
            recent = [t for t in _invite_failures.get(address, [])
                      if now - t < INVITE_WINDOW_SECONDS]
            _invite_failures[address] = recent
            if len(recent) >= INVITE_MAX_FAILURES:
                return "Too many wrong invite codes. Try again later."
        if hmac.compare_digest(str(supplied or ""), expected):
            return None
        with _invite_lock:
            _invite_failures.setdefault(address, []).append(now)
        return "That invite code is not right."

    def register(self):
        data = self._body_json()
        problem = self._check_invite(data.get("invite_code"))
        if problem:
            code = 429 if problem.startswith("Too many") else 403
            return self._error(code, problem)
        token, user = db.register(data.get("username"), data.get("password"))
        self._auth_reply(token, user)

    def login(self):
        data = self._body_json()
        token, user = db.login(data.get("username"), data.get("password"))
        self._auth_reply(token, user)

    def logout(self):
        self._body_bytes(MAX_JSON_BYTES)  # drain any body, usually empty
        db.delete_session(self._session_token())
        self._send_json(200, {"ok": True}, self._cookie_header("", 0))

    def me(self):
        user = self._require_user()
        if user:
            self._send_json(200, {"user": _public_user(user)})

    # -- sprite and files ----------------------------------------------------

    def ensure_sprite(self):
        user = self._require_user()
        if not user:
            return
        self._body_bytes(MAX_JSON_BYTES)
        name = self._ensure_sprite(user)
        self._send_json(200, {"sprite": name, "status": "ready"})

    def list_files(self):
        user = self._require_user()
        if not user:
            return
        if not user["sprite"]:
            return self._send_json(200, {"sprite": None, "files": []})
        files = sprites.list_files(user["sprite"])
        self._send_json(200, {"sprite": user["sprite"], "files": files})

    def upload(self, query):
        user = self._require_user()
        if not user:
            return
        name = (query.get("name") or [""])[0]
        if not name:
            return self._error(400, "name query parameter required")
        extract = (query.get("extract") or ["0"])[0].lower() in ("1", "true", "yes")
        limit = config.max_upload_mb * 1024 * 1024
        try:
            data = self._body_bytes(limit)
        except TooLargeError:
            return self._error(
                413, f"file too large, limit is {config.max_upload_mb} MB"
            )
        if not data:
            return self._error(400, "empty upload")
        sprite = self._ensure_sprite(user)
        result = sprites.upload_file(sprite, name, data, extract=extract)
        self._send_json(
            200,
            {"sprite": sprite, "result": result, "files": sprites.list_files(sprite)},
        )

    def download(self, query):
        user = self._require_user()
        if not user:
            return
        if not user["sprite"]:
            return self._error(404, "no sprite yet, upload a file first")
        path = (query.get("path") or [""])[0]
        if not path:
            return self._error(400, "path query parameter required")
        data = sprites.download_file(user["sprite"], path)
        filename = os.path.basename(path.replace("\\", "/")) or "download"
        content_type = mimetypes.guess_type(filename)[0] or "application/octet-stream"
        ascii_name = filename.encode("ascii", "replace").decode().replace('"', "_")
        disposition = (
            f'attachment; filename="{ascii_name}"; '
            f"filename*=UTF-8''{urllib.parse.quote(filename)}"
        )
        self._send(
            200, data, content_type, {"Content-Disposition": disposition}
        )

    def delete_file(self):
        user = self._require_user()
        if not user:
            return
        if not user["sprite"]:
            return self._error(404, "no sprite yet, upload a file first")
        path = self._body_json().get("path")
        if not path:
            return self._error(400, "path required")
        sprites.delete_file(user["sprite"], path)
        self._send_json(
            200, {"ok": True, "files": sprites.list_files(user["sprite"])}
        )

    # -- agent ---------------------------------------------------------------

    def ask(self):
        user = self._require_user()
        if not user:
            return
        prompt = self._body_json().get("prompt")
        if not isinstance(prompt, str) or not prompt.strip():
            return self._error(400, "prompt required")
        sprite = self._ensure_sprite(user)
        if not db.use_run(user["id"], config.max_runs_per_day):
            return self._error(
                429,
                f"Daily limit reached: {config.max_runs_per_day} asks per "
                "day. Please try again tomorrow.",
            )
        try:
            result = sprites.ask(sprite, prompt)
        except Exception:
            db.refund_run(user["id"])
            raise
        self._send_json(200, result)

    def log_message(self, *args):
        pass


class Server(ThreadingHTTPServer):
    daemon_threads = True


if __name__ == "__main__":
    print(
        f"Pocket Sprite on http://localhost:{config.port} "
        f"({'mock' if sprites.mock else 'real'} sprites)"
    )
    Server(("0.0.0.0", config.port), Handler).serve_forever()
