import http.cookiejar
import json
import os
import sqlite3
import sys
import tempfile
import threading
import urllib.request
import zipfile

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ.pop("CONNECTOR_BASE_URL", None)  # offline planner in tests

from agent.planner import run_agent
from agent.tools import list_files, run_shell, unzip
from app.db import DB, AuthError


def test_flow():
    ws = tempfile.mkdtemp()
    with zipfile.ZipFile(os.path.join(ws, "upload.zip"), "w") as z:
        z.writestr("note.txt", "hello")
        z.writestr("photo.jpg", b"not-a-real-jpeg")
    assert "Unzipped 2" in unzip(ws, "upload.zip")
    assert "note.txt" in list_files(ws)
    out = run_agent(ws, "make a gallery from the photos")
    assert "Gallery" in out["summary"]
    assert any(o["path"] == "gallery.html" for o in out["outputs"])


def test_shell_tool_and_outputs():
    ws = tempfile.mkdtemp()
    assert "exit code: 0" in run_shell(ws, "echo hi > made.txt")
    out = run_agent(ws, "run: printf done > result.txt")
    assert any(o["path"] == "result.txt" for o in out["outputs"])


def test_auth_register_login_and_legacy_claim():
    path = os.path.join(tempfile.mkdtemp(), "old.db")
    conn = sqlite3.connect(path)
    conn.executescript(
        """
        CREATE TABLE users (id INTEGER PRIMARY KEY, name TEXT UNIQUE NOT NULL,
                            sprite TEXT, created_at INTEGER NOT NULL);
        CREATE TABLE sessions (token TEXT PRIMARY KEY, user_id INTEGER NOT NULL);
        CREATE TABLE usage (user_id INTEGER NOT NULL, day TEXT NOT NULL,
                            runs INTEGER NOT NULL DEFAULT 0,
                            PRIMARY KEY (user_id, day));
        INSERT INTO users (name, sprite, created_at)
        VALUES ('aswath-s', 'my-first-sprite-pocket-aswath-s', 1);
        """
    )
    conn.commit()
    conn.close()

    db = DB(path)
    try:
        db.login("aswath-s", "whatever1")
        raise AssertionError("legacy login should ask to register")
    except AuthError as exc:
        assert "register" in str(exc).lower()
    token, user = db.register("aswath-s", "secret1")
    assert user["sprite"] == "my-first-sprite-pocket-aswath-s"  # kept
    assert db.user_for_token(token)["name"] == "aswath-s"
    db.delete_session(token)
    assert db.user_for_token(token) is None
    token, _ = db.login("aswath-s", "secret1")
    assert db.user_for_token(token)
    try:
        db.login("aswath-s", "wrong-pass")
        raise AssertionError("wrong password accepted")
    except AuthError:
        pass
    try:
        db.register("aswath-s", "secret1")
        raise AssertionError("duplicate register accepted")
    except AuthError:
        pass


def test_db_limits():
    db = DB(":memory:")
    _token, user = db.register("aswath", "secret1")
    assert db.use_run(user["id"], 1)
    assert not db.use_run(user["id"], 1)


def test_http_end_to_end_mock():
    """Register, persistent cookie, upload any file, list, download,
    agent shell task, download its output. Mock sprites, offline model."""
    tmp = tempfile.mkdtemp()
    os.environ["DB_PATH"] = os.path.join(tmp, "pocket.db")
    os.environ["MOCK_DIR"] = os.path.join(tmp, "mock")
    os.environ.pop("SPRITES_TOKEN", None)
    os.environ["INVITE_CODE"] = "test-invite"
    for mod in list(sys.modules):
        if mod.startswith("app."):
            del sys.modules[mod]
    from http.server import ThreadingHTTPServer

    from app.server import Handler

    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    base = f"http://127.0.0.1:{server.server_address[1]}"
    jar = http.cookiejar.CookieJar()
    opener = urllib.request.build_opener(
        urllib.request.HTTPCookieProcessor(jar))

    def call(path, data=None, raw=None, method=None):
        body = raw if raw is not None else (
            json.dumps(data).encode() if data is not None else None)
        req = urllib.request.Request(
            base + path, data=body, method=method or ("POST" if body else "GET"),
            headers={"Content-Type": "application/json"})
        with opener.open(req, timeout=30) as resp:
            payload = resp.read()
            ctype = resp.headers.get_content_type()
            return json.loads(payload) if ctype == "application/json" else payload

    try:
        try:
            call("/api/register", {"username": "tester", "password": "secret1",
                                   "invite_code": "wrong"})
            raise AssertionError("wrong invite code accepted")
        except urllib.error.HTTPError as exc:
            assert exc.code == 403
        out = call("/api/register", {"username": "tester", "password": "secret1",
                                     "invite_code": "test-invite"})
        assert out["user"]["username"] == "tester"
        assert call("/api/me")["user"]["username"] == "tester"  # cookie persists
        status = call("/api/onboarding/start", {})
        for _ in range(50):
            if status["status"] in ("ready", "failed"):
                break
            status = call("/api/onboarding/status")
        assert status["status"] == "ready", status
        assert [s["id"] for s in status["steps"]] == [
            "account", "creating", "installing", "connecting", "ready"]
        assert all(s["state"] == "done" for s in status["steps"])
        assert call("/api/me")["user"]["sprite_status"] == "ready"
        call("/api/files/upload?name=notes.txt", raw=b"hello pocket")
        files = call("/api/files")["files"]
        assert any(f["path"] == "notes.txt" for f in files)
        assert call("/api/files/download?path=notes.txt") == b"hello pocket"
        out = call("/api/ask", {"prompt": "run: tr a-z A-Z < notes.txt > shout.txt"})
        assert any(o["path"] == "shout.txt" for o in out["outputs"]), out
        assert call("/api/files/download?path=shout.txt") == b"HELLO POCKET"
        call("/api/logout", {})
        try:
            call("/api/me")
            raise AssertionError("session survived logout")
        except urllib.error.HTTPError as exc:
            assert exc.code == 401
        call("/api/login", {"username": "tester", "password": "secret1"})
        assert call("/api/me")["user"]["username"] == "tester"
    finally:
        server.shutdown()


if __name__ == "__main__":
    test_flow()
    test_shell_tool_and_outputs()
    test_auth_register_login_and_legacy_claim()
    test_db_limits()
    test_http_end_to_end_mock()
    print("all tests passed")
