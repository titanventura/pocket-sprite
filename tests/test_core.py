import os, sys, tempfile, zipfile
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from agent.planner import run_agent
from agent.tools import list_files, unzip
from app.db import DB

def test_flow():
    ws = tempfile.mkdtemp()
    with zipfile.ZipFile(os.path.join(ws, "upload.zip"), "w") as z:
        z.writestr("note.txt", "hello")
        z.writestr("photo.jpg", b"not-a-real-jpeg")
    assert "Unzipped 2" in unzip(ws, "upload.zip")
    assert "note.txt" in list_files(ws)
    out = run_agent(ws, "make a gallery from the photos")
    assert "Gallery" in out["summary"]

def test_db_limits():
    db = DB(":memory:")
    token, user = db.login("aswath")
    assert db.user_for_token(token)["name"] == "aswath"
    assert db.use_run(user["id"], 1)
    assert not db.use_run(user["id"], 1)
