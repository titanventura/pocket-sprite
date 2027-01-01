"""Talking to Sprites.

Real mode: create a Sprite through the Sprites API and run the agent
service inside it. Mock mode (no token): one local folder per user and
the same agent code imported directly, so the whole flow runs on a
laptop with no Fly account.
"""
import json
import os
import re
import urllib.request


def sprite_name_for(user_name):
    slug = re.sub(r"[^a-z0-9]+", "-", user_name.lower()).strip("-")
    return f"pocket-{slug}"[:40]


class SpritesClient:
    def __init__(self, config):
        self.config = config

    @property
    def mock(self):
        return not self.config.sprites_token

    def create(self, name):
        if self.mock:
            os.makedirs(os.path.join(self.config.mock_dir, name), exist_ok=True)
            return name
        req = urllib.request.Request(
            f"{self.config.sprites_api}/v1/sprites",
            data=json.dumps({"name": name}).encode(),
            headers={
                "Authorization": f"Bearer {self.config.sprites_token}",
                "Content-Type": "application/json",
            },
            method="POST",
        )
        with urllib.request.urlopen(req, timeout=60) as resp:
            return json.loads(resp.read()).get("name", name)

    def workspace(self, sprite_name):
        """Local workspace path in mock mode."""
        path = os.path.join(self.config.mock_dir, sprite_name, "workspace")
        os.makedirs(path, exist_ok=True)
        return path

    def ask(self, sprite_name, prompt):
        """Send one request to the agent living on the user's Sprite."""
        if self.mock:
            from agent.planner import run_agent

            return run_agent(self.workspace(sprite_name), prompt)
        # Real mode: the agent service listens on the Sprite's URL.
        url = f"https://{sprite_name}.sprites.app/ask"
        req = urllib.request.Request(
            url,
            data=json.dumps({"prompt": prompt}).encode(),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with urllib.request.urlopen(req, timeout=300) as resp:
            return json.loads(resp.read())
