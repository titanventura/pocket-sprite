"""Talking to Sprites.

Real mode: create a Sprite through the Sprites API, set up the agent
service inside it, and reach it by executing commands on that Sprite.
Uploads use the filesystem API. The agent port is never exposed
publicly.

Mock mode (no token): one local folder per user and the same agent
code imported directly, so the whole flow runs on a laptop.
"""
import base64
import http.client
import json
import os
import re
import secrets
import shlex
import threading
import urllib.parse
import urllib.request
import zipfile

AGENT_VERSION = "8"
DEFAULT_MODELS = (
    "z-ai/glm-5.3:free,"
    "nvidia/nemotron-3-ultra-550b-a55b:free,"
    "prime-intellect/intellect-4:free,"
    "google/gemma-4-31b-it:free"
)
# Keep individual writes below the relay limit (25 MiB PUTs returned 502).
WRITE_BYTES = 8 * 1024 * 1024
DOWNLOAD_CAP_BYTES = 25 * 1024 * 1024


class TooLargeError(ValueError):
    pass


def sprite_name_for(user_name, prefix=None):
    slug = re.sub(r"[^a-z0-9]+", "-", user_name.lower()).strip("-")
    if prefix is None:
        prefix = os.environ.get("SPRITE_PREFIX", "pocket-")
    return f"{prefix}{slug}"[:48]


def _basename(filename):
    """Reduce an uploaded filename to a safe plain name."""
    name = os.path.basename((filename or "").replace("\\", "/").strip())
    if not name or name in (".", ".."):
        raise ValueError("a filename is required")
    return name


def _extract_zip(workspace, zip_path):
    """Extract a zip inside workspace, refusing paths that escape it."""
    root = os.path.abspath(workspace)
    count = 0
    with zipfile.ZipFile(zip_path) as archive:
        for member in archive.namelist():
            target = os.path.abspath(os.path.join(root, member))
            if target != root and not target.startswith(root + os.sep):
                raise ValueError(f"zip entry escapes the workspace: {member}")
            if not member.endswith("/"):
                count += 1
        for member in archive.namelist():
            parts = member.split("/")
            if "__MACOSX" in parts or any(x.startswith(".") for x in parts):
                continue
            archive.extract(member, root)
    return count


# Small Python programs run on the Sprite through exec. They print a
# marker line so the result is easy to pick out of the exec output.

_LIST_SCRIPT = """
import json, os
root = os.path.expanduser("~/workspace")
os.makedirs(root, exist_ok=True)
files = []
for dirpath, dirs, names in os.walk(root):
    dirs[:] = [d for d in dirs
               if d != "__MACOSX" and not d.startswith(".")]
    for name in names:
        if name.startswith(".") or name == "upload.zip":
            continue
        full = os.path.join(dirpath, name)
        try:
            stat = os.stat(full)
        except OSError:
            continue
        files.append({
            "path": os.path.relpath(full, root).replace(os.sep, "/"),
            "size": stat.st_size,
            "modified": int(stat.st_mtime),
        })
files.sort(key=lambda item: item["path"])
print("FILES:" + json.dumps(files))
"""

_DOWNLOAD_SCRIPT = """
import base64, os, sys
root = os.path.abspath(os.path.expanduser("~/workspace"))
target = os.path.abspath(os.path.join(root, sys.argv[1]))
if target != root and not target.startswith(root + os.sep):
    print("ERROR:path escapes the workspace")
elif not os.path.isfile(target):
    print("ERROR:file not found")
elif os.path.getsize(target) > 25 * 1024 * 1024:
    print("ERROR:file is larger than the 25 MB download cap")
else:
    with open(target, "rb") as fh:
        data = fh.read()
    print("B64START")
    print(base64.b64encode(data).decode())
    print("B64END")
"""

_DELETE_SCRIPT = """
import os, sys
root = os.path.abspath(os.path.expanduser("~/workspace"))
target = os.path.abspath(os.path.join(root, sys.argv[1]))
if target == root or not target.startswith(root + os.sep):
    print("ERROR:path escapes the workspace")
elif not os.path.isfile(target):
    print("ERROR:file not found")
else:
    os.remove(target)
    print("OK")
"""

_JOIN_UPLOAD_SCRIPT = """
import os, shutil, sys
root = os.path.expanduser("~/workspace")
folder = os.path.join(root, sys.argv[1])
target = os.path.join(root, sys.argv[2])
count, expected = map(int, sys.argv[3:])
tmp = os.path.join(folder, "complete")
with open(tmp, "xb") as output:
    for i in range(count):
        with open(os.path.join(folder, str(i)), "rb") as part:
            shutil.copyfileobj(part, output)
if os.path.getsize(tmp) != expected:
    print("ERROR:incomplete upload")
    sys.exit(0)
os.replace(tmp, target)
shutil.rmtree(folder)
print("RESULT:ok")
"""

_EXTRACT_UPLOAD_SCRIPT = """
import os, sys, zipfile
root = os.path.abspath(os.path.expanduser("~/workspace"))
filename = os.path.basename(sys.argv[1])
target = os.path.join(root, filename)
if not zipfile.is_zipfile(target):
    print("ERROR:invalid ZIP file")
    sys.exit(0)
count = 0
with zipfile.ZipFile(target) as archive:
    for member in archive.namelist():
        dest = os.path.abspath(os.path.join(root, member))
        if dest != root and not dest.startswith(root + os.sep):
            print("ERROR:zip entry escapes the workspace: " + member)
            sys.exit(0)
        if not member.endswith("/"):
            count += 1
    for member in archive.namelist():
        parts = member.split("/")
        if "__MACOSX" in parts or any(x.startswith(".") for x in parts):
            continue
        archive.extract(member, root)
message = "Uploaded " + filename + " and extracted " + str(count) + " files."
print("RESULT:" + message)
"""


class SpritesClient:
    def __init__(self, config):
        self.config = config
        self._cancel = threading.Event()

    @property
    def mock(self):
        return not self.config.sprites_token

    # -- low level real-mode plumbing -----------------------------------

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
        try:
            with urllib.request.urlopen(req, timeout=120) as resp:
                return resp.read()
        except http.client.IncompleteRead as exc:
            return exc.partial  # exec stream echoes the command, then closes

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

    def _exec_python(self, sprite_name, script, *args):
        """Run a Python program on the Sprite with plain string args."""
        encoded = base64.b64encode(script.encode()).decode()
        quoted_args = " ".join(shlex.quote(arg) for arg in args)
        command = f"printf %s '{encoded}' | base64 -d | python3 - {quoted_args}"
        return self.exec(sprite_name, command)

    @staticmethod
    def _marked(out, marker):
        for line in out.splitlines():
            if line.startswith(marker):
                return line[len(marker):].strip()
        return None

    def _raise_for_error(self, out):
        message = self._marked(out, "ERROR:")
        if message is None:
            return
        if "not found" in message:
            raise FileNotFoundError(message)
        if "larger" in message:
            raise TooLargeError(message)
        raise ValueError(message)

    def _health(self, sprite_name):
        out = self.exec(sprite_name, "curl -s -m 5 localhost:8080/health")
        start, end = out.find("{"), out.rfind("}") + 1
        if start < 0 or end <= start:
            return None
        try:
            return json.loads(out[start:end])
        except json.JSONDecodeError:
            return None

    # -- sprite setup ----------------------------------------------------

    def ensure(self, name):
        """Create the Sprite if needed and make sure the agent is current."""
        return self.provision(name)

    def provision(self, name, progress=None):
        """Create the Sprite, install the agent, verify the model link.

        progress(step) is called with "creating", "installing" and
        "connecting" as each real stage starts, for the onboarding
        wizard. Returns the sprite name.
        """
        def report(step):
            if progress:
                progress(step)

        report("creating")
        if self.mock:
            os.makedirs(self.workspace(name), exist_ok=True)
            report("installing")
            report("connecting")
            return name
        try:
            self._api("/v1/sprites", {"name": name})
        except Exception:
            pass  # may already exist for this user
        report("installing")
        health = self._health(name)
        if health and health.get("version") == AGENT_VERSION:
            report("connecting")
            self._check_model_link(health)
            return name  # current agent already set up
        gateway = (
            os.environ.get("CONNECTOR_GATEWAY_URL")
            or os.environ.get("CONNECTOR_BASE_URL", "")
        )
        models = os.environ.get("MODELS", DEFAULT_MODELS)
        model = os.environ.get("MODEL") or models.split(",")[0].strip()
        # sprite-env splits --env values on commas, so pass the model
        # list semicolon separated; the agent accepts either.
        models_env = models.replace(",", ";")
        gemini_gateway = os.environ.get("GEMINI_CONNECTOR_GATEWAY_URL", "")
        gemini_models = os.environ.get(
            "GEMINI_MODELS", "gemini-3.5-flash-lite,gemini-3.1-flash-lite")
        gemini_env = ""
        if gemini_gateway:
            gemini_env = (
                f"  --env {shlex.quote('GEMINI_CONNECTOR_BASE_URL=' + gemini_gateway)} \\\n"
                f"  --env {shlex.quote('GEMINI_MODELS=' + gemini_models.replace(',', ';'))} \\\n"
            )
        setup = f"""
set -e
cd ~
if [ -d ~/pocket-sprite/.git ]; then
  git -C ~/pocket-sprite pull -q || true
else
  git clone -q https://github.com/titanventura/pocket-sprite.git
fi
python3 -c "import PIL, pypdf, fitz" 2>/dev/null \
  || pip install -q --user Pillow pypdf PyMuPDF
mkdir -p ~/workspace
sprite-env services delete agent >/dev/null 2>&1 || true
sprite-env services create agent --http-port 8080 --restart always \
  --env {shlex.quote('CONNECTOR_BASE_URL=' + gateway)} \
  --env {shlex.quote('MODEL=' + model)} \
  --env {shlex.quote('MODELS=' + models_env)} \
{gemini_env}  -- /bin/sh -lc "cd ~/pocket-sprite && python3 -m agent.server" >/dev/null
for i in 1 2 3 4 5 6 7 8 9 10; do
  out=$(curl -s -m 2 localhost:8080/health || true)
  case "$out" in *'"version": "{AGENT_VERSION}"'*|*'"version":"{AGENT_VERSION}"'*) echo "$out"; exit 0;; esac
  sleep 1
done
curl -s -m 5 localhost:8080/health || true
"""
        out = self.exec(name, setup)
        health = None
        start, end = out.rfind("{"), out.rfind("}") + 1
        if start >= 0 and end > start:
            try:
                health = json.loads(out[start:end])
            except json.JSONDecodeError:
                health = None
        if not health or health.get("version") != AGENT_VERSION:
            raise RuntimeError(
                "agent setup did not reach version "
                f"{AGENT_VERSION}: {out[-300:]}"
            )
        report("connecting")
        self._check_model_link(health)
        return name

    @staticmethod
    def _check_model_link(health):
        """The connecting step: agent must report a configured connector
        and a free model. No model call is made, to spare free quota."""
        if not health.get("connector_configured"):
            raise RuntimeError("agent has no model connector configured")
        model = health.get("model") or ""
        # Free means an OpenRouter :free model or a Gemini Flash model
        # on the free tier. Anything else could spend credits.
        if model and not (model.endswith(":free")
                          or model.startswith("gemini-")):
            raise RuntimeError(f"agent model {model} is not a free model")

    def create(self, name):
        """Old name for ensure(), kept for compatibility."""
        return self.ensure(name)

    # -- files -----------------------------------------------------------

    def workspace(self, sprite_name):
        """Local workspace path in mock mode."""
        path = os.path.join(self.config.mock_dir, sprite_name, "workspace")
        os.makedirs(path, exist_ok=True)
        return path

    def _safe_local(self, sprite_name, relpath):
        root = os.path.abspath(self.workspace(sprite_name))
        target = os.path.abspath(os.path.join(root, relpath or ""))
        if target != root and not target.startswith(root + os.sep):
            raise ValueError("path escapes the workspace")
        return target

    def _write_file(self, sprite_name, name, data):
        query = urllib.parse.urlencode({"path": "/home/sprite/workspace/" + name})
        req = urllib.request.Request(
            f"{self.config.sprites_api}/v1/sprites/{sprite_name}/fs/write?{query}",
            data=data, method="PUT",
            headers={
                "Authorization": f"Bearer {self.config.sprites_token}",
                "Content-Type": "application/octet-stream",
            },
        )
        with urllib.request.urlopen(req, timeout=120) as resp:
            if json.load(resp).get("size") != len(data):
                raise RuntimeError("Sprite did not confirm the full upload")

    def _write_large_file(self, sprite_name, name, data):
        folder = ".pocket-upload-" + secrets.token_hex(12)
        parts = range(0, len(data), WRITE_BYTES)
        try:
            for i, start in enumerate(parts):
                self._write_file(sprite_name, f"{folder}/{i}", data[start:start + WRITE_BYTES])
            out = self._exec_python(sprite_name, _JOIN_UPLOAD_SCRIPT, folder, name,
                                    str(len(parts)), str(len(data)))
            if self._marked(out, "RESULT:") != "ok":
                raise RuntimeError("Sprite could not assemble the upload")
        except Exception:
            # Only remove this request's randomly generated staging directory.
            try:
                self.exec(sprite_name, f"rm -rf -- ~/workspace/{folder}")
            except Exception:
                pass
            raise

    def upload_file(self, sprite_name, filename, data, extract=False):
        """Store one file in the workspace. Returns a result message."""
        name = _basename(filename)
        if not data:
            raise ValueError("empty upload")
        if self.mock:
            workspace = self.workspace(sprite_name)
            target = os.path.join(workspace, name)
            with open(target, "wb") as fh:
                fh.write(data)
            if extract and name.lower().endswith(".zip"):
                count = _extract_zip(workspace, target)
                return f"Uploaded {name} and extracted {count} files."
            return f"Uploaded {name}."
        if len(data) > WRITE_BYTES:
            self._write_large_file(sprite_name, name, data)
        else:
            self._write_file(sprite_name, name, data)
        if not (extract and name.lower().endswith(".zip")):
            return f"Uploaded {name}."
        out = self._exec_python(sprite_name, _EXTRACT_UPLOAD_SCRIPT, name)
        self._raise_for_error(out)
        result = self._marked(out, "RESULT:")
        if result is None:
            raise RuntimeError(f"upload failed: {out[-300:]}")
        return result

    def upload(self, sprite_name, zip_bytes):
        """Old zip-only upload, kept for compatibility."""
        return self.upload_file(sprite_name, "upload.zip", zip_bytes, extract=True)

    def list_files(self, sprite_name):
        """[{path, size, modified}] for every file in the workspace."""
        if self.mock:
            root = self.workspace(sprite_name)
            files = []
            for dirpath, dirs, names in os.walk(root):
                dirs[:] = [d for d in dirs
                           if d != "__MACOSX" and not d.startswith(".")]
                for name in names:
                    if name.startswith(".") or name == "upload.zip":
                        continue
                    full = os.path.join(dirpath, name)
                    stat = os.stat(full)
                    files.append({
                        "path": os.path.relpath(full, root).replace(os.sep, "/"),
                        "size": stat.st_size,
                        "modified": int(stat.st_mtime),
                    })
            files.sort(key=lambda item: item["path"])
            return files
        out = self._exec_python(sprite_name, _LIST_SCRIPT)
        payload = self._marked(out, "FILES:")
        if payload is None:
            raise RuntimeError(f"could not list files: {out[-300:]}")
        return json.loads(payload)

    def download_file(self, sprite_name, path):
        """Raw bytes of one workspace file, capped at 25 MB."""
        if self.mock:
            target = self._safe_local(sprite_name, path)
            if not os.path.isfile(target):
                raise FileNotFoundError("file not found")
            if os.path.getsize(target) > DOWNLOAD_CAP_BYTES:
                raise TooLargeError("file is larger than the 25 MB download cap")
            with open(target, "rb") as fh:
                return fh.read()
        out = self._exec_python(sprite_name, _DOWNLOAD_SCRIPT, path or "")
        self._raise_for_error(out)
        start = out.find("B64START")
        end = out.find("B64END")
        if start < 0 or end < 0 or end <= start:
            raise RuntimeError(f"download failed: {out[-300:]}")
        encoded = re.sub(r"\s+", "", out[start + len("B64START"):end])
        return base64.b64decode(encoded, validate=True)

    def delete_file(self, sprite_name, path):
        if self.mock:
            target = self._safe_local(sprite_name, path)
            if target == os.path.abspath(self.workspace(sprite_name)):
                raise ValueError("path escapes the workspace")
            if not os.path.isfile(target):
                raise FileNotFoundError("file not found")
            os.remove(target)
            return True
        out = self._exec_python(sprite_name, _DELETE_SCRIPT, path or "")
        self._raise_for_error(out)
        if "OK" not in out.splitlines():
            raise RuntimeError(f"delete failed: {out[-300:]}")
        return True

    # -- agent -----------------------------------------------------------

    def ask(self, sprite_name, prompt):
        """Send one request to the agent living on the user's Sprite.

        Returns the agent result: {steps, summary, outputs, model}.
        """
        if self.mock:
            from agent.planner import run_agent

            self._cancel.clear()
            result = run_agent(self.workspace(sprite_name), prompt,
                               cancel_event=self._cancel)
        else:
            payload = base64.b64encode(
                json.dumps({"prompt": prompt}).encode()
            ).decode()
            script = (
                f"echo {payload} | base64 -d | "
                "curl -s -m 210 -X POST localhost:8080/ask "
                "-H 'Content-Type: application/json' --data-binary @-"
            )
            out = self.exec(sprite_name, script)
            start, end = out.find("{"), out.rfind("}") + 1
            if start < 0 or end <= start:
                raise RuntimeError(f"agent did not answer: {out[-300:]}")
            result = json.loads(out[start:end])
        if not isinstance(result, dict):
            raise RuntimeError("agent returned an unexpected answer")
        if result.get("error"):
            raise RuntimeError(str(result["error"]))
        result.setdefault("steps", [])
        result.setdefault("summary", "")
        result.setdefault("outputs", [])
        result.setdefault("model", None)
        return result


    def cancel(self, sprite_name):
        """Best effort cancel of the running agent request."""
        if self.mock:
            self._cancel.set()
            return True
        self.exec(sprite_name,
                  "curl -s -m 5 -X POST localhost:8080/cancel")
        return True
