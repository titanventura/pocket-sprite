"""The agent loop. This runs ON the user's Sprite.

It asks the model what to do, runs the tools it picks, shows it the
results, and repeats until it answers. The model is reached through
a Sprites connector: CONNECTOR_BASE_URL points at the connector
gateway, and no API key exists on this machine.

Only free models are used, never a paid fallback: the user has no
OpenRouter credits. If a free model is rate limited or errors, the
next free model in the list is tried.

With no connector configured, a tiny keyword planner keeps the demo
working offline for the common requests.
"""
import json
import os
import time
import urllib.error
import urllib.request

from agent.tools import TOOLS, cap, changed_files, list_files, snapshot

AGENT_VERSION = "4"
MAX_STEPS = 8  # tool rounds per request, to conserve free model quota
RUN_TIMEOUT = 180  # seconds for one whole request
MAX_TOKENS = 800
CONNECTOR_BASE_URL = os.environ.get("CONNECTOR_BASE_URL", "")

# Verified against the OpenRouter model list on 1 Jan 2027: all free,
# all support tool calling. Order is preference; fallbacks on 429/404.
# Fast instruct model first; reasoning-heavy models only as fallback,
# because their long reasoning burns free quota and time.
DEFAULT_MODELS = [
    "google/gemma-4-31b-it:free",
    "z-ai/glm-5.3:free",
    "nvidia/nemotron-3-ultra-550b-a55b:free",
    "prime-intellect/intellect-4:free",
]


def _parse_models():
    """Model list from env: MODELS (comma list) wins, else MODEL first.

    Non-free models are dropped so a stray env value can never spend
    credits the user does not have.
    """
    # Semicolon separated in the Sprite service env, because sprite-env
    # treats commas as separators between env assignments. Commas also work.
    listed = [m.strip() for m in os.environ.get("MODELS", "").replace(";", ",").split(",") if m.strip()]
    if listed:
        candidates = listed
    else:
        candidates = [os.environ.get("MODEL", "").strip() or DEFAULT_MODELS[0]]
        candidates += DEFAULT_MODELS
    models = []
    for model in candidates:
        if (model.endswith(":free") or model == "openrouter/free") and model not in models:
            models.append(model)
    return models or list(DEFAULT_MODELS)


MODELS = _parse_models()
MODEL = MODELS[0]

SYSTEM = """You are Pocket Sprite, a friendly agent on the user's
personal computer. You have at most 8 tool rounds per request, so be
efficient: batch independent tool calls in one round, and prefer the
built-in tools over writing scripts.

Rules:
- pypdf, Pillow and PyMuPDF are already installed. Never use apt or
  sudo (they cannot work here) and do not install packages for common
  PDF or image tasks. pip install --user only if truly needed.
- For PDF questions use inspect_pdfs first, then merge_pdfs with an
  explicit file list. Never try OCR, tesseract or poppler.
- If which files match is ambiguous, or PDFs are scanned with no
  text, state your best guess and ask the user to confirm. Do not
  merge, delete or overwrite anything destructive on a guess.
- The file list in the first message is current. Do not call
  list_files unless files changed since.
- Use tools before claiming anything. Create output files in the
  workspace so the user can download them, then name them and quote
  the actual result. Keep it short and friendly."""


# Tool schemas for the model, one per tool in agent/tools.py.
def _tool(name, description, properties=None, required=None):
    return {
        "type": "function",
        "function": {
            "name": name,
            "description": description,
            "parameters": {
                "type": "object",
                "properties": properties or {},
                "required": required or [],
            },
        },
    }


TOOL_SCHEMAS = [
    _tool("list_files", "List all files with sizes"),
    _tool("unzip", "Unzip an uploaded zip",
          {"zip_name": {"type": "string"}}, ["zip_name"]),
    _tool("make_zip", "Zip everything into results.zip"),
    _tool("inspect_pdfs",
          "Inspect PDFs in one call: pages, first text, scanned or "
          "corrupt flags. Optional explicit file list.",
          {"files": {"type": "array", "items": {"type": "string"}}}),
    _tool("merge_pdfs",
          "Merge an explicit list of PDFs into one output PDF. "
          "Omit files only if the user asked for all PDFs.",
          {"files": {"type": "array", "items": {"type": "string"}},
           "output": {"type": "string"}}),
    _tool("resize_images", "Resize images to a max width",
          {"width": {"type": "integer"}}),
    _tool("make_gallery", "Build gallery.html from the photos"),
    _tool("read_text", "Read a text file",
          {"name": {"type": "string"}}, ["name"]),
    _tool("run_python", "Run a short Python script in the workspace",
          {"code": {"type": "string"}}, ["code"]),
    _tool("run_shell",
          "Run a shell command on this computer, starting in the "
          "workspace. No apt or sudo. Timeout in seconds, max 120.",
          {"command": {"type": "string"},
           "timeout": {"type": "integer"}}, ["command"]),
    _tool("write_file", "Write a text file in the workspace",
          {"path": {"type": "string"},
           "content": {"type": "string"}}, ["path", "content"]),
    _tool("delete_file", "Delete a file in the workspace",
          {"path": {"type": "string"}}, ["path"]),
]


def _ask_model(messages, models=None, allow_tools=True):
    """Ask the model, trying each free model in turn.

    Returns (message, model_used, attempts). Raises if every free
    model fails, for example all of them rate limited.
    """
    errors = []
    attempts = 0
    for model in models or MODELS:
        attempts += 1
        req = urllib.request.Request(
            f"{CONNECTOR_BASE_URL}/chat/completions",
            data=json.dumps({
                "model": model,
                "messages": messages,
                "tools": TOOL_SCHEMAS if allow_tools else [],
                "max_tokens": MAX_TOKENS,
            }).encode(),
            headers={"Content-Type": "application/json"},  # no key: connector adds it
            method="POST",
        )
        try:
            with urllib.request.urlopen(req, timeout=60) as resp:
                data = json.loads(resp.read())
        except urllib.error.HTTPError as exc:
            # 429 rate limit, 404 unknown model, 5xx provider trouble,
            # and any other HTTP error: try the next free model.
            detail = exc.read().decode(errors="replace")[:300] if exc.fp else ""
            errors.append(f"{model}: HTTP {exc.code} {detail}".strip())
            continue
        except Exception as exc:  # network error, timeout, bad JSON
            errors.append(f"{model}: {exc}")
            continue
        if isinstance(data, dict) and data.get("error"):
            err = data["error"]
            detail = err.get("message", err) if isinstance(err, dict) else err
            errors.append(f"{model}: {detail}")
            continue
        try:
            message = data["choices"][0]["message"]
        except (KeyError, IndexError, TypeError):
            errors.append(f"{model}: unexpected response {str(data)[:200]}")
            continue
        if isinstance(message, dict):
            return message, model, attempts
        errors.append(f"{model}: unexpected message {str(message)[:200]}")
    raise RuntimeError(
        "All free models failed, most likely a free model rate limit. "
        "Wait a bit and try again. Tried: " + "; ".join(errors)
    )


def _keyword_plan(prompt):
    """Offline fallback so the demo never hard-fails."""
    text = prompt.strip()
    if text.lower().startswith("run:"):
        command = text[4:].strip()
        if command:
            return [("run_shell", {"command": command})]
    p = prompt.lower()
    if "gallery" in p:
        return [("make_gallery", {})]
    if "merge" in p and "pdf" in p:
        return [("merge_pdfs", {})]
    if "resize" in p:
        return [("resize_images", {"width": 800})]
    if "zip" in p:
        return [("make_zip", {})]
    return [("list_files", {})]


def _parse_args(call):
    """Tool arguments as a dict, or None if they are malformed."""
    raw = (call.get("function") or {}).get("arguments")
    if raw is None or raw == "":
        return {}
    if isinstance(raw, dict):
        return raw
    try:
        args = json.loads(raw)
    except (TypeError, ValueError):
        return None
    return args if isinstance(args, dict) else None


def run_agent(workspace, prompt, cancel_event=None):
    """Run one request.

    Returns {steps, summary, outputs: [{path, size}], model}, where
    outputs are the files created or changed during the run and model
    is the free model that answered, or "offline".
    """
    steps = []
    model_calls = 0
    started = time.time()
    before = snapshot(workspace)

    def stopped():
        if cancel_event is not None and cancel_event.is_set():
            return "Cancelled."
        if time.time() - started > RUN_TIMEOUT:
            return "Stopped: this run took too long. Try a smaller request."
        return None

    def finish(summary, model):
        outputs = [
            item for item in changed_files(before, snapshot(workspace))
            if os.path.basename(item["path"]) != "upload.b64"
            and "__pycache__" not in item["path"].split(os.sep)
        ]
        return {"steps": steps, "summary": summary,
                "outputs": outputs, "model": model,
                "model_calls": model_calls}

    def run_tool(name, args):
        if name not in TOOLS:
            result = f"Unknown tool: {name}. Pick one of: {', '.join(TOOLS)}."
        else:
            fn, _desc = TOOLS[name]
            try:
                result = fn(workspace, args)
            except Exception as exc:
                result = f"Error: {exc}. Check argument names and retry."
            if not isinstance(result, str):
                result = str(result)
        result = cap(result)
        steps.append({"tool": name, "args": args, "result": cap(result, 1500)})
        return result

    if not CONNECTOR_BASE_URL:
        for name, args in _keyword_plan(prompt):
            run_tool(name, args)
        return finish(steps[-1]["result"], "offline")

    messages = [
        {"role": "system", "content": SYSTEM},
        {"role": "user",
         "content": f"Files:\n{list_files(workspace)}\n\nRequest: {prompt}"},
    ]
    model_used = MODEL
    models = list(MODELS)
    nudged = False
    for round_no in range(1, MAX_STEPS + 1):
        stop = stopped()
        if stop:
            return finish(stop, model_used)
        last = round_no == MAX_STEPS
        if last:
            messages.append({"role": "user", "content":
                "Step budget reached. Give your final answer now, or "
                "ask one clarifying question. No more tools."})
        message, model_used, attempts = _ask_model(
            messages, models, allow_tools=not last)
        model_calls += attempts
        # Stick with the model that worked, to spare free quota.
        models = [model_used] + [m for m in models if m != model_used]
        messages.append(message)
        calls = message.get("tool_calls") or []
        if not calls:
            if not steps and not nudged:  # must touch the files before answering
                nudged = True
                messages.append({"role": "user", "content":
                    "Run the right tool first, then answer from its result."})
                continue
            content = message.get("content") or ""
            if not isinstance(content, str):
                content = json.dumps(content)
            return finish(cap(content, 1000), model_used)
        for index, call in enumerate(calls):
            stop = stopped()
            if stop:
                return finish(stop, model_used)
            if not isinstance(call, dict):
                call = {}
            name = (call.get("function") or {}).get("name") or ""
            args = _parse_args(call)
            if args is None:
                result = "Error: tool arguments were not valid JSON. Retry with a JSON object."
                steps.append({"tool": name, "args": {}, "result": result})
            else:
                result = run_tool(name, args)
            messages.append({
                "role": "tool",
                "tool_call_id": call.get("id") or f"call_{index}",
                "content": result,
            })
    return finish("Stopped after the step limit. Ask me to continue "
                  "if you want more done.", model_used)
