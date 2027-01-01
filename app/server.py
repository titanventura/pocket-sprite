"""Orchestrator: the front door.

Login, upload, rate limits, Sprite creation, and routing requests
to the agent on each user's Sprite. The thinking happens there,
not here.
"""
import base64
import json
import os
from http.server import BaseHTTPRequestHandler, HTTPServer

from app.config import config
from app.db import DB
from app.sprites import SpritesClient, sprite_name_for
from app.web import PAGE

db = DB(config.db_path)
sprites = SpritesClient(config)


class Handler(BaseHTTPRequestHandler):
    def _send(self, code, payload, content_type="application/json"):
        body = payload if isinstance(payload, bytes) else json.dumps(payload).encode()
        self.send_response(code)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _body(self):
        return json.loads(self.rfile.read(int(self.headers.get("Content-Length", 0))))

    def _user(self):
        token = self.headers.get("Authorization", "").removeprefix("Bearer ")
        return db.user_for_token(token)

    def do_GET(self):
        if self.path == "/":
            self._send(200, PAGE.encode(), "text/html; charset=utf-8")
        else:
            self._send(404, {"error": "not found"})

    def do_POST(self):
        try:
            handler = {
                "/login": self.login,
                "/upload": self.upload,
                "/ask": self.ask,
            }.get(self.path)
            if handler:
                handler()
            else:
                self._send(404, {"error": "not found"})
        except Exception as exc:
            self._send(500, {"error": str(exc)})

    def login(self):
        name = self._body().get("name", "").strip()
        if not name:
            return self._send(400, {"error": "name required"})
        token, user = db.login(name)
        self._send(200, {"token": token, "sprite": user["sprite"]})

    def _ensure_sprite(self, user):
        if user["sprite"]:
            return user["sprite"]
        if db.sprite_count() >= config.max_sprites:
            raise RuntimeError("Demo is full right now, please try later.")
        name = sprites.create(sprite_name_for(user["name"]))
        db.set_sprite(user["id"], name)
        return name

    def upload(self):
        user = self._user()
        if not user:
            return self._send(401, {"error": "login first"})
        data = base64.b64decode(self._body()["zip_base64"])
        if len(data) > config.max_upload_mb * 1024 * 1024:
            return self._send(413, {"error": "zip too large"})
        sprite = self._ensure_sprite(user)
        if sprites.mock:  # real mode uploads through the agent service
            path = os.path.join(sprites.workspace(sprite), "upload.zip")
            with open(path, "wb") as fh:
                fh.write(data)
            from agent.tools import unzip

            result = unzip(sprites.workspace(sprite), "upload.zip")
        else:
            result = "Uploaded."
        self._send(200, {"sprite": sprite, "result": result})

    def ask(self):
        user = self._user()
        if not user:
            return self._send(401, {"error": "login first"})
        if not user["sprite"]:
            return self._send(400, {"error": "upload a zip first"})
        if not db.use_run(user["id"], config.max_runs_per_day):
            return self._send(429, {"error": "daily run limit reached"})
        self._send(200, sprites.ask(user["sprite"], self._body()["prompt"]))

    def log_message(self, *args):
        pass


if __name__ == "__main__":
    print(f"Pocket Sprite on http://localhost:{config.port} "
          f"({'mock' if sprites.mock else 'real'} sprites)")
    HTTPServer(("0.0.0.0", config.port), Handler).serve_forever()
