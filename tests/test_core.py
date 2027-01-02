import http.cookiejar
import io
import json
import os
import sqlite3
import sys
import tempfile
import threading
import urllib.request
import zipfile
from unittest.mock import patch

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ.pop("GEMINI_CONNECTOR_BASE_URL", None)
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
    try:
        db.register("aswath-s", "secret1", allow_claim=False)
        raise AssertionError("public signup claimed an existing workspace")
    except AuthError as exc:
        assert exc.status == 409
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


def test_native_upload():
    from app.config import Config
    from app.sprites import SpritesClient
    client = SpritesClient(Config(sprites_token="test", sprites_api="https://example.test"))
    payload = bytes(range(256)) * 4096
    with patch("urllib.request.urlopen") as send:
        send.return_value = io.BytesIO(json.dumps({"size": len(payload)}).encode())
        client.upload_file("demo", "../a & b+.bin", payload, extract=True)
        send.assert_called_once()
        req = send.call_args.args[0]
        assert req.get_method() == "PUT" and req.data == payload
        assert req.get_header("Content-type") == "application/octet-stream"
        assert req.full_url == ("https://example.test/v1/sprites/demo/fs/write"
                                "?path=%2Fhome%2Fsprite%2Fworkspace%2Fa+%26+b%2B.bin")
        send.return_value = io.BytesIO(b'{"size": 1}')
        try:
            client.upload_file("demo", "short.bin", payload)
            raise AssertionError("short write reported as complete")
        except RuntimeError as exc:
            assert "full upload" in str(exc)


def test_large_upload():
    from app.config import Config
    from app.sprites import SpritesClient
    client = SpritesClient(Config(sprites_token="test"))
    with patch("app.sprites.WRITE_BYTES", 3), patch.object(client, "_write_file") as write, \
            patch.object(client, "_exec_python", return_value="RESULT:ok") as join, \
            patch.object(client, "exec") as cleanup:
        client.upload_file("demo", "large.bin", b"1234567")
        assert [call.args[2] for call in write.call_args_list] == [b"123", b"456", b"7"]
        assert join.call_args.args[-3:] == ("large.bin", "3", "7")
        cleanup.assert_not_called()
        write.side_effect = [None, OSError("interrupted")]
        try:
            client.upload_file("demo", "large.bin", b"1234567")
            raise AssertionError("incomplete transfer succeeded")
        except OSError:
            pass
        join.assert_called_once()
        cleanup.assert_called_once()
        assert write.call_args.args[1].split("/")[0] in cleanup.call_args.args[1]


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
        assert b'href="/presentation"' in call("/")
        with patch("app.server.PUBLIC_INVITE", False):
            assert b"test-invite" not in call("/presentation")
        with patch("app.server.PUBLIC_INVITE", True):
            assert b"<strong>test-invite</strong>" in call("/presentation")
        with zipfile.ZipFile(io.BytesIO(call("/presentation/Weekend.zip"))) as archive:
            assert len(archive.namelist()) == 6
            for name in archive.namelist():
                assert call("/presentation/" + name) == archive.read(name)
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
        from app.server import sprites
        with patch.object(sprites, "ensure") as ensure:
            result = call("/api/files/upload?name=notes.txt", raw=b"hello pocket")
            assert result["files"][0]["path"] == "notes.txt"
            with patch.object(sprites, "list_files") as listing:
                result = call("/api/files/upload?name=batch.txt&list=0", raw=b"batch")
                assert "files" not in result and result["sprite"]
                listing.assert_not_called()
            ensure.assert_not_called()
        buf = io.BytesIO()
        with zipfile.ZipFile(buf, "w") as archive:
            archive.writestr("nested/hello.txt", "hello")
        call("/api/files/upload?name=files.zip&extract=1&list=0", raw=buf.getvalue())
        assert call("/api/files/download?path=nested/hello.txt") == b"hello"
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
    assert "Verified receipt: merged 1 of 1 requested PDFs into pharmacy.pdf" in out, out
    assert "Output pages: 1 (input pages: 1)" in out, out
    assert os.path.getsize(os.path.join(ws, "pharmacy.pdf")) > 0
    missing = merge_pdfs(ws, ["missing.pdf"], "x.pdf")
    assert "merged 0 of 1" in missing and "not found" in missing, missing
    assert not os.path.exists(os.path.join(ws, "x.pdf"))


def test_step_budget_and_cancel():
    import agent.planner as planner
    ws = tempfile.mkdtemp()
    calls = {"n": 0}

    def fake_ask(messages, models=None, allow_tools=True, prompt=None):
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

def test_model_order_and_reasoning_payload():
    import agent.planner as planner
    assert planner.DEFAULT_MODELS[0] == "z-ai/glm-5.3:free"
    assert planner.DEFAULT_MODELS[-1] == "google/gemma-4-31b-it:free"
    assert all(m.endswith(":free") for m in planner.DEFAULT_MODELS)
    payload = planner._payload("z-ai/glm-5.3:free", [], True)
    assert payload["reasoning"] == {"effort": "low", "exclude": True}
    assert payload["max_tokens"] == 2000
    assert "reasoning" not in planner._payload("m:free", [], True,
                                               reasoning=False)


def test_truncation_retry():
    import agent.planner as planner
    replies = [
        {"choices": [{"finish_reason": "length",
                      "message": {"role": "assistant", "content": None}}]},
        {"choices": [{"finish_reason": "tool_calls",
                      "message": {"role": "assistant", "content": None,
                                  "tool_calls": [{"id": "1", "type": "function",
                                      "function": {"name": "list_files",
                                                   "arguments": "{}"}}]}}]},
    ]
    sent = []

    class FakeResp:
        def __init__(self, data):
            self.data = data
        def read(self):
            return json.dumps(self.data).encode()
        def __enter__(self):
            return self
        def __exit__(self, *args):
            return False

    def fake_urlopen(req, timeout=None):
        sent.append(json.loads(req.data))
        return FakeResp(replies[len(sent) - 1])

    old_url = planner.CONNECTOR_BASE_URL
    old_open = planner.urllib.request.urlopen
    planner.CONNECTOR_BASE_URL = "http://connector.test"
    planner.urllib.request.urlopen = fake_urlopen
    try:
        message, model, attempts = planner._ask_model(
            [{"role": "user", "content": "hi"}], ["z-ai/glm-5.3:free"])
        assert attempts == 2 and model == "z-ai/glm-5.3:free"
        assert message["tool_calls"][0]["function"]["name"] == "list_files"
        assert sent[0]["max_tokens"] == 2000
        assert sent[1]["max_tokens"] == planner.RETRY_MAX_TOKENS
        assert sent[0]["reasoning"]["effort"] == "low"
    finally:
        planner.CONNECTOR_BASE_URL = old_url
        planner.urllib.request.urlopen = old_open


def test_preinspection_in_first_message():
    import agent.planner as planner
    ws = tempfile.mkdtemp()
    _make_pdf(os.path.join(ws, "insurance-policy.pdf"),
              "Health insurance policy sample")
    _make_pdf(os.path.join(ws, "pharmacy.pdf"), "Pharmacy bill sample")
    seen = {}
    rounds = {"n": 0}

    def counting_ask(messages, models=None, allow_tools=True, prompt=None):
        rounds["n"] += 1
        seen.setdefault("first", messages[1]["content"])
        if rounds["n"] == 1:
            return {"role": "assistant", "content": None, "tool_calls": [
                {"id": "1", "type": "function",
                 "function": {"name": "merge_pdfs",
                              "arguments": json.dumps(
                                  {"files": ["insurance-policy.pdf"],
                                   "output": "insurance-merged.pdf"})}}]}, "m:free", 1
        return {"role": "assistant",
                "content": "Merged insurance-merged.pdf"}, "m:free", 1

    old_url, old_ask = planner.CONNECTOR_BASE_URL, planner._ask_model
    planner.CONNECTOR_BASE_URL = "http://connector.test"
    planner._ask_model = counting_ask
    try:
        out = planner.run_agent(
            ws, "whichever is related to insurance, give me those "
                "files alone in a merged manner")
        assert "PDF inspection" in seen["first"], seen["first"]
        assert "insurance-policy.pdf" in seen["first"]
        assert rounds["n"] == 2, rounds
        assert any(o["path"] == "insurance-merged.pdf"
                   for o in out["outputs"]), out
        assert planner._preinspect(ws, "make a gallery") == ""
    finally:
        planner.CONNECTOR_BASE_URL, planner._ask_model = old_url, old_ask


def test_gemini_provider_ready():
    import agent.planner as planner
    payload = planner._gemini_payload(
        [{"role": "system", "content": "be brief"},
         {"role": "user", "content": "merge insurance pdfs"},
         {"role": "assistant", "content": None, "tool_calls": [
             {"id": "gemini_0", "type": "function",
              "function": {"name": "merge_pdfs",
                           "arguments": '{"files": ["a.pdf"]}'}}]},
         {"role": "tool", "name": "merge_pdfs",
          "tool_call_id": "gemini_0", "content": "Merged 1 PDFs"}],
        True)
    assert payload["generationConfig"]["thinkingConfig"] == {
        "thinkingLevel": "low"}
    assert payload["systemInstruction"]["parts"][0]["text"] == "be brief"
    assert payload["contents"][1]["parts"][0]["functionCall"]["name"] == "merge_pdfs"
    assert payload["contents"][2]["parts"][0]["functionResponse"]["name"] == "merge_pdfs"
    assert payload["tools"][0]["functionDeclarations"]
    message, finish = planner._parse_gemini({"candidates": [{
        "finishReason": "STOP",
        "content": {"parts": [{"functionCall": {
            "name": "list_files", "args": {}},
            "thoughtSignature": "sig123"}]}}]})
    assert message["tool_calls"][0]["function"]["name"] == "list_files"
    assert finish == "stop"
    # thought_signature must round-trip verbatim for Gemini 3
    payload = planner._gemini_payload([message], True)
    part = payload["contents"][0]["parts"][0]
    assert part["thoughtSignature"] == "sig123"
    # and private keys never leak to OpenRouter
    payload = planner._payload("m:free", [message], True)
    assert "_gemini_parts" not in payload["messages"][0]
    old_g, old_o = (planner.GEMINI_CONNECTOR_BASE_URL,
                    planner.CONNECTOR_BASE_URL)
    planner.GEMINI_CONNECTOR_BASE_URL = "http://sprite.internal/v1/gateway/gemini/TEST"
    planner.CONNECTOR_BASE_URL = "http://sprite.internal/openrouter/v1"
    try:
        targets = planner._targets()
        assert targets[0][0] == "gemini"
        assert targets[0][2] == "gemini-3.5-flash-lite"
        assert targets[-1][0] == "openrouter"
        planner.GEMINI_CONNECTOR_BASE_URL = ""
        assert planner._targets()[0][0] == "openrouter"
    finally:
        planner.GEMINI_CONNECTOR_BASE_URL = old_g
        planner.CONNECTOR_BASE_URL = old_o


def _make_encrypted_pdf(path, text):
    from pypdf import PdfReader, PdfWriter
    plain = path + ".plain.pdf"
    _make_pdf(plain, text)
    writer = PdfWriter()
    for page in PdfReader(plain).pages:
        writer.add_page(page)
    writer.encrypt("secret-password")
    with open(path, "wb") as fh:
        writer.write(fh)
    os.remove(plain)


def test_merge_receipt_six_resumes():
    """The reported bug: 6 resumes, claim said 5, output had 4.
    Receipt must state the true included and excluded counts."""
    from pypdf import PdfReader
    ws = tempfile.mkdtemp()
    names = ["Aswath Resume 2026.pdf", "resume final v2.pdf",
             "CV - Aswath S.pdf", "My Resume (copy).pdf"]
    for name in names:
        _make_pdf(os.path.join(ws, name), f"Resume of Aswath {name}")
    _make_encrypted_pdf(os.path.join(ws, "resume locked.pdf"), "locked")
    with open(os.path.join(ws, "resume broken.pdf"), "wb") as fh:
        fh.write(b"not a pdf at all")
    _make_pdf(os.path.join(ws, "bank statement.pdf"), "Bank")
    info = inspect_pdfs(ws)
    assert "7 PDFs total" in info, info
    assert "resume locked.pdf" in info and "encrypted" in info, info
    assert "resume broken.pdf" in info and "corrupt" in info, info
    # select by number, with a duplicate and the output as input
    from agent.tools import pdf_inventory
    numbers = [item["index"] for item in pdf_inventory(ws)
               if "resume" in item["name"].lower()
               or item["name"].startswith("CV")]
    assert len(numbers) == 6, numbers
    out = merge_pdfs(ws, ["all-resumes.pdf"], "all-resumes.pdf",
                     file_numbers=numbers + [numbers[0]])
    assert "merged 4 of 6 requested PDFs into all-resumes.pdf" in out, out
    assert "Output pages: 4 (input pages: 4)" in out, out
    assert "resume locked.pdf (encrypted)" in out, out
    assert "resume broken.pdf (corrupt" in out, out
    assert "duplicate skipped" in out, out
    assert "output file excluded as input" in out, out
    assert len(PdfReader(os.path.join(ws, "all-resumes.pdf")).pages) == 4


def test_inventory_completeness_over_20():
    ws = tempfile.mkdtemp()
    for i in range(25):
        _make_pdf(os.path.join(ws, f"resume {i:02d}.pdf"), f"Resume {i}")
    info = inspect_pdfs(ws)
    assert "25 PDFs total" in info, info[:200]
    for i in range(25):
        assert f"[{i + 1}] resume {i:02d}.pdf" in info, info
    assert "more PDFs not inspected" not in info
    listing = list_files(ws)
    assert listing.startswith("25 files total:"), listing[:100]


def test_completeness_nudge_and_grounded_summary():
    import agent.planner as planner
    ws = tempfile.mkdtemp()
    for name in ["resume one.pdf", "resume two.pdf", "resume three.pdf"]:
        _make_pdf(os.path.join(ws, name), "Resume sample")
    _make_pdf(os.path.join(ws, "bank.pdf"), "Bank sample")
    from agent.tools import pdf_inventory
    resume_numbers = [item["index"] for item in pdf_inventory(ws)
                      if "resume" in item["name"]]
    rounds = {"n": 0}
    seen = {}

    def fake_ask(messages, models=None, allow_tools=True, prompt=None):
        rounds["n"] += 1
        seen.setdefault("first", messages[1]["content"])
        if rounds["n"] == 1:
            # model omits one resume, the original bug
            picked = resume_numbers[:2]
            return {"role": "assistant", "content": None, "tool_calls": [
                {"id": "1", "type": "function",
                 "function": {"name": "merge_pdfs",
                              "arguments": json.dumps(
                                  {"file_numbers": picked,
                                   "output": "all-resumes.pdf"})}}]}, "m:free", 1
        if rounds["n"] == 2:
            assert any("Completeness check failed" in str(m.get("content"))
                       for m in messages), messages
            return {"role": "assistant", "content": None, "tool_calls": [
                {"id": "2", "type": "function",
                 "function": {"name": "merge_pdfs",
                              "arguments": json.dumps(
                                  {"file_numbers": resume_numbers,
                                   "output": "all-resumes.pdf"})}}]}, "m:free", 1
        # model hallucinates a wrong count in free text
        return {"role": "assistant",
                "content": "Done, I combined 5 resumes."}, "m:free", 1

    old_url, old_ask = planner.CONNECTOR_BASE_URL, planner._ask_model
    planner.CONNECTOR_BASE_URL = "http://connector.test"
    planner._ask_model = fake_ask
    try:
        out = planner.run_agent(
            ws, "combine all my resumes into one PDF")
        assert "Completeness check" in seen["first"], seen["first"]
        assert "3 files" in seen["first"], seen["first"]
        assert rounds["n"] == 3, rounds
        # The output sorts before all inputs. Retry IDs must still point at
        # the original filenames, and the model's wrong count must disappear.
        assert "combined 5" not in out["summary"]
        for number, name in zip(resume_numbers, sorted(
                ["resume one.pdf", "resume two.pdf", "resume three.pdf"])):
            assert f"[{number}] {name}" in out["summary"], out
        assert "Verified receipt: merged 3 of 3 requested PDFs" in out["summary"], out["summary"]
        assert "Output pages: 3 (input pages: 3)" in out["summary"]
        assert "Warning:" not in out["summary"], out["summary"]
        from pypdf import PdfReader
        assert len(PdfReader(os.path.join(ws, "all-resumes.pdf")).pages) == 3
    finally:
        planner.CONNECTOR_BASE_URL, planner._ask_model = old_url, old_ask


def test_zip_tool_only_on_zip_intent():
    import agent.planner as planner
    for prompt in ("compress this PDF", "do not zip", "don't zip my files",
                   "install a package", "open photos.zip", "no archive please"):
        assert not planner.wants_zip(prompt), prompt
    merge = "combine all my resumes into one PDF"
    names = [t["function"]["name"]
             for t in planner.tool_schemas(merge)]
    assert "make_zip" not in names, names
    payload = planner._payload("m:free", [], True, prompt=merge)
    assert "make_zip" not in [t["function"]["name"]
                              for t in payload["tools"]]
    gem = planner._gemini_payload([], True, prompt=merge)
    decls = gem["tools"][0]["functionDeclarations"]
    assert "make_zip" not in [d["name"] for d in decls]
    for prompt in ("zip these files", "make an archive",
                   "bundle everything", "compress the folder",
                   "package my files"):
        names = [t["function"]["name"]
                 for t in planner.tool_schemas(prompt)]
        assert "make_zip" in names, prompt
    # harness guard: shell-created results.zip removed, not in outputs
    ws = tempfile.mkdtemp()
    out = run_agent(ws, "run: printf x > results.zip; printf y > out.txt")
    assert not os.path.exists(os.path.join(ws, "results.zip"))
    assert all(o["path"] != "results.zip" for o in out["outputs"]), out
    assert any(o["path"] == "out.txt" for o in out["outputs"]), out
    # zip intent keeps it
    out = run_agent(ws, "run: printf x > results.zip # zip please")
    assert any(o["path"] == "results.zip" for o in out["outputs"]), out


def test_empty_selection_never_merges_all():
    from agent.tools import TOOLS
    with tempfile.TemporaryDirectory() as ws:
        _make_pdf(os.path.join(ws, "private.pdf"), "Private")
        merge = TOOLS["merge_pdfs"][0]
        for args in ({"files": []}, {"file_numbers": []}, {"numbers": []},
                     {"files": None}, {"files": "private.pdf"}):
            assert "No output created" in merge(ws, args)
            assert not os.path.exists(os.path.join(ws, "merged.pdf"))
        assert "merged 1 of 1" in merge(ws, {})


def test_clarification_and_final_round():
    from unittest.mock import patch
    import agent.planner as planner
    question = "Which documents should I merge?"
    with tempfile.TemporaryDirectory() as ws, patch.object(
            planner, "CONNECTOR_BASE_URL", "http://connector.test"):
        with patch.object(planner, "_ask_model", return_value=(
                {"role": "assistant", "content": question}, "m:free", 1)):
            result = run_agent(ws, "merge the relevant documents")
            assert result["summary"] == question and result["model_calls"] == 1
        call = {"role": "assistant", "tool_calls": [{"function": {
            "name": "write_file", "arguments": {"path": "late.txt", "content": "x"}}}]}
        with patch.object(planner, "MAX_STEPS", 1), patch.object(
                planner, "_ask_model", return_value=(call, "m:free", 1)):
            result = run_agent(ws, "list files")
            assert not result["steps"] and not os.path.exists(os.path.join(ws, "late.txt"))


def test_python_exit_code():
    from agent.tools import run_python
    with tempfile.TemporaryDirectory() as ws:
        assert "exit code: 1" in run_python(ws, "raise SystemExit(1)")
        assert "exit code: 0" in run_python(ws, "pass")


if __name__ == "__main__":
    test_flow()
    test_shell_tool_and_outputs()
    test_auth_register_login_and_legacy_claim()
    test_db_limits()
    test_native_upload()
    test_large_upload()
    test_http_end_to_end_mock()
    test_inspect_and_merge_subset()
    test_step_budget_and_cancel()
    test_model_order_and_reasoning_payload()
    test_truncation_retry()
    test_preinspection_in_first_message()
    test_gemini_provider_ready()
    test_merge_receipt_six_resumes()
    test_inventory_completeness_over_20()
    test_completeness_nudge_and_grounded_summary()
    test_zip_tool_only_on_zip_intent()
    test_empty_selection_never_merges_all()
    test_clarification_and_final_round()
    test_python_exit_code()
    print("all tests passed")
