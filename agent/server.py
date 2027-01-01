"""Agent service. Runs inside each user's Sprite, port 8080.

The orchestrator sends {"prompt": "..."} to POST /ask and gets back
the steps the agent took, a summary, the output files it created,
and which model answered.
"""
import json
import os
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from agent.planner import AGENT_VERSION, MODEL, PROVIDERS, TARGETS, run_agent
from agent.tools import list_files

WORKSPACE = os.environ.get("WORKSPACE", os.path.expanduser("~/workspace"))
os.makedirs(WORKSPACE, exist_ok=True)
_cancel = threading.Event()


class Handler(BaseHTTPRequestHandler):
    def _send(self, code, payload):
        body = json.dumps(payload).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        path = self.path.split("?")[0]
        if path == "/health":
            self._send(200, {"ok": True, "version": AGENT_VERSION,
                             "model": MODEL,
                             "providers": PROVIDERS,
                             "connector_configured": bool(TARGETS)})
        elif path == "/files":
            self._send(200, {"files": list_files(WORKSPACE)})
        else:
            self._send(404, {"error": "not found"})

    def do_POST(self):
        path = self.path.split("?")[0]
        if path == "/cancel":
            _cancel.set()  # best effort: checked between agent rounds
            return self._send(200, {"ok": True})
        if path != "/ask":
            return self._send(404, {"error": "not found"})
        try:
            length = int(self.headers.get("Content-Length", 0))
            prompt = json.loads(self.rfile.read(length)).get("prompt", "")
            _cancel.clear()
            self._send(200, run_agent(WORKSPACE, prompt,
                                      cancel_event=_cancel))
        except Exception as exc:  # report, never crash the service
            self._send(500, {"error": str(exc)})

    def log_message(self, *args):
        pass


if __name__ == "__main__":
    server = ThreadingHTTPServer(("0.0.0.0", 8080), Handler)
    server.daemon_threads = True
    server.serve_forever()
