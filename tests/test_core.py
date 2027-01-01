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
from agent.tools import inspect_pdfs, list_files, merge_pdfs, run_shell, unzip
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




def _make_pdf(path, text):
    from pypdf import PdfWriter
    from pypdf.generic import DecodedStreamObject, DictionaryObject, NameObject
    writer = PdfWriter()
    page = writer.add_blank_page(200, 200)
    stream = DecodedStreamObject()
    stream.set_data(f"BT /F1 12 Tf 20 180 Td ({text}) Tj ET".encode())
    page[NameObject("/Contents")] = writer._add_object(stream)
    font = DictionaryObject()
    font.update({NameObject("/Type"): NameObject("/Font"),
                 NameObject("/Subtype"): NameObject("/Type1"),
                 NameObject("/BaseFont"): NameObject("/Helvetica")})
    page[NameObject("/Resources")] = DictionaryObject(
        {NameObject("/Font"): DictionaryObject(
            {NameObject("/F1"): writer._add_object(font)})})
    with open(path, "wb") as fh:
        writer.write(fh)


def test_inspect_and_merge_subset():
    ws = tempfile.mkdtemp()
    _make_pdf(os.path.join(ws, "pharmacy-bill.pdf"), "Pharmacy bill total 500")
    _make_pdf(os.path.join(ws, "bank.pdf"), "Bank statement")
    with open(os.path.join(ws, "broken.pdf"), "wb") as fh:
        fh.write(b"not a pdf")
    os.makedirs(os.path.join(ws, "__MACOSX"))
    with open(os.path.join(ws, "__MACOSX", "._bank.pdf"), "wb") as fh:
        fh.write(b"junk")
    listing = list_files(ws)
    assert "__MACOSX" not in listing and "upload.zip" not in listing
    info = inspect_pdfs(ws)
    assert "pharmacy-bill.pdf (1 pages)" in info, info
    assert "broken.pdf: corrupt" in info, info
    out = merge_pdfs(ws, ["pharmacy-bill.pdf"], "pharmacy.pdf")
    assert "Merged 1 PDFs into pharmacy.pdf" in out, out
    assert os.path.getsize(os.path.join(ws, "pharmacy.pdf")) > 0
    assert "nothing merged" in merge_pdfs(ws, ["missing.pdf"], "x.pdf")


def test_step_budget_and_cancel():
    import agent.planner as planner
    ws = tempfile.mkdtemp()
    calls = {"n": 0}

    def fake_ask(messages, models=None, allow_tools=True):
        calls["n"] += 1
        if not allow_tools:
            return {"role": "assistant", "content": "final answer"}, "m:free", 1
        return {"role": "assistant", "content": None, "tool_calls": [
            {"id": str(calls["n"]), "type": "function",
             "function": {"name": "list_files", "arguments": "{}"}}]}, "m:free", 1

    old_url, old_ask = planner.CONNECTOR_BASE_URL, planner._ask_model
    planner.CONNECTOR_BASE_URL = "http://connector.test"
    planner._ask_model = fake_ask
    try:
        out = planner.run_agent(ws, "loop forever")
        assert calls["n"] == planner.MAX_STEPS == 8, calls
        assert out["summary"] == "final answer"
        assert out["model_calls"] == 8
        import threading
        event = threading.Event()
        event.set()
        out = planner.run_agent(ws, "hi", cancel_event=event)
        assert out["summary"] == "Cancelled."
    finally:
        planner.CONNECTOR_BASE_URL, planner._ask_model = old_url, old_ask

if __name__ == "__main__":
    test_flow()
    test_shell_tool_and_outputs()
    test_auth_register_login_and_legacy_claim()
    test_db_limits()
    test_http_end_to_end_mock()
    test_inspect_and_merge_subset()
    test_step_budget_and_cancel()
    print("all tests passed")
