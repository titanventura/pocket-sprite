"""Talking to Sprites.

Real mode: create a Sprite through the Sprites API, set up the agent
service inside it, and reach it by executing a local curl on that
Sprite. The agent port is never exposed publicly.

Mock mode (no token): one local folder per user and the same agent
code imported directly, so the whole flow runs on a laptop.
"""
import base64
import json
import os
import re
import urllib.parse
import urllib.request


def sprite_name_for(user_name):
    slug = re.sub(r"[^a-z0-9]+", "-", user_name.lower()).strip("-")
    prefix = os.environ.get("SPRITE_PREFIX", "pocket-")
    return f"{prefix}{slug}"[:48]


class SpritesClient:
    def __init__(self, config):
        self.config = config

    @property
    def mock(self):
        return not self.config.sprites_token

    def _api(self, path, payload=None):
        req = urllib.request.Request(
            f"{self.config.sprites_api}{path}",
            data=json.dumps(payload).encode() if payload is not None else None,
            headers={
                "Authorization": f"Bearer {self.config.sprites_token}",
                "Content-Type": "application/json",
            },
            method="POST" if payload is not None else "GET",
        )
        with urllib.request.urlopen(req, timeout=120) as resp:
            return resp.read()

    def exec(self, sprite_name, script):
        """Run a bash script on the Sprite, return its stdout text."""
        query = urllib.parse.urlencode([("command", script)])
        raw = self._api(f"/v1/sprites/{sprite_name}/exec?{query}", payload={})
        out = []
        for line in raw.decode("utf-8", "replace").splitlines():
            try:
                event = json.loads(line)
            except json.JSONDecodeError:
                continue
            if event.get("type") in ("stdout", "stderr", "output"):
                out.append(event.get("data", ""))
        return "".join(out)

    def create(self, name):
        if self.mock:
            os.makedirs(os.path.join(self.config.mock_dir, name), exist_ok=True)
            return name
        try:
            self._api("/v1/sprites", {"name": name})
        except Exception:
            pass  # may already exist for this user
        gateway = os.environ.get("CONNECTOR_GATEWAY_URL", "")
        setup = f"""
set -e
cd ~
git clone -q https://github.com/titanventura/pocket-sprite.git 2>/dev/null \
  || (cd pocket-sprite && git pull -q)
python3 -c "import PIL, pypdf" 2>/dev/null \
  || pip install -q --user Pillow pypdf
mkdir -p ~/workspace
sprite-env services delete agent >/dev/null 2>&1 || true
sprite-env services create agent --http-port 8080 --restart always \
  --env CONNECTOR_BASE_URL={gateway} \
  --env MODEL={os.environ.get("MODEL", "openai/gpt-4.1-mini")} \
  -- /bin/sh -lc "cd ~/pocket-sprite && python3 -m agent.server" >/dev/null
sleep 2
curl -s localhost:8080/health
"""
        out = self.exec(name, setup)
        if '"ok"' not in out:
            raise RuntimeError(f"agent setup failed: {out[-300:]}")
        return name

    def workspace(self, sprite_name):
        """Local workspace path in mock mode."""
        path = os.path.join(self.config.mock_dir, sprite_name, "workspace")
        os.makedirs(path, exist_ok=True)
        return path

    def upload(self, sprite_name, zip_bytes):
        if self.mock:
            from agent.tools import unzip

            path = os.path.join(self.workspace(sprite_name), "upload.zip")
            with open(path, "wb") as fh:
                fh.write(zip_bytes)
            return unzip(self.workspace(sprite_name), "upload.zip")
        encoded = base64.b64encode(zip_bytes).decode()
        script = f"""
mkdir -p ~/workspace
echo {encoded} | base64 -d > ~/workspace/upload.zip
cd ~/workspace && python3 -c "import zipfile; z=zipfile.ZipFile('upload.zip'); z.extractall('.'); print('Unzipped', len(z.namelist()), 'files.')"
"""
        out = self.exec(sprite_name, script)
        match = re.search(r"Unzipped \d+ files\.", out)
        return match.group(0) if match else "Uploaded."

    def ask(self, sprite_name, prompt):
        """Send one request to the agent living on the user's Sprite."""
        if self.mock:
            from agent.planner import run_agent

            return run_agent(self.workspace(sprite_name), prompt)
        payload = base64.b64encode(
            json.dumps({"prompt": prompt}).encode()
        ).decode()
        script = (
            f"echo {payload} | base64 -d | "
            "curl -s -X POST localhost:8080/ask "
            "-H 'Content-Type: application/json' --data-binary @-"
        )
        out = self.exec(sprite_name, script)
        start, end = out.find("{"), out.rfind("}") + 1
        return json.loads(out[start:end])
