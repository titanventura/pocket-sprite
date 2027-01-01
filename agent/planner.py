"""The agent loop. This runs ON the user's Sprite.

It asks the model what to do, runs one tool, shows the model the
result, and repeats. The model is reached through a Sprites
connector: CONNECTOR_BASE_URL points at the connector gateway, and
no API key exists on this machine.

With no connector configured, a tiny keyword planner keeps the demo
working offline for the common requests.
"""
import json
import os
import urllib.request

from agent.tools import TOOLS, list_files

MAX_STEPS = 15
CONNECTOR_BASE_URL = os.environ.get("CONNECTOR_BASE_URL", "")
MODEL = os.environ.get("MODEL", "gpt-4o-mini")

SYSTEM = """You are Pocket Sprite, a friendly agent living on the user's
personal computer. You help with their files using tools.
Reply with ONE JSON object per turn, nothing else. You must run a tool before claiming anything about the files; never say you read or created something unless a tool result shows it. In the done summary, quote the actual content or result the user asked for.
{"tool": "<name>", "args": {...}} to run a tool, or
{"done": "<short friendly summary>"} when finished.
Tools (use exactly these argument names):
- list_files {} : list all files
- unzip {"zip_name": "upload.zip"}
- make_zip {}
- merge_pdfs {}
- resize_images {"width": 800}
- make_gallery {}
- read_text {"name": "note.txt"}
- run_python {"code": "..."}
"""


def _ask_model(messages):
    req = urllib.request.Request(
        f"{CONNECTOR_BASE_URL}/chat/completions",
        data=json.dumps({"model": MODEL, "messages": messages, "max_tokens": 1000}).encode(),
        headers={"Content-Type": "application/json"},  # no key: connector adds it
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=120) as resp:
        data = json.loads(resp.read())
    return data["choices"][0]["message"]["content"]


def _keyword_plan(prompt):
    """Offline fallback so the demo never hard-fails."""
    p = prompt.lower()
    if "gallery" in p:
        return [{"tool": "make_gallery", "args": {}}]
    if "merge" in p and "pdf" in p:
        return [{"tool": "merge_pdfs", "args": {}}]
    if "resize" in p:
        return [{"tool": "resize_images", "args": {"width": 800}}]
    if "zip" in p:
        return [{"tool": "make_zip", "args": {}}]
    return [{"tool": "list_files", "args": {}}]


def run_agent(workspace, prompt):
    """Run one request. Returns {steps: [...], summary: str}."""
    steps = []

    def run_tool(name, args):
        fn, _desc = TOOLS[name]
        try:
            result = fn(workspace, args)
        except Exception as exc:
            result = f"Error: {exc}. Check argument names and retry."
        steps.append({"tool": name, "args": args, "result": result})
        return result

    if not CONNECTOR_BASE_URL:
        for action in _keyword_plan(prompt):
            run_tool(action["tool"], action["args"])
        return {"steps": steps, "summary": steps[-1]["result"]}

    messages = [
        {"role": "system", "content": SYSTEM},
        {
            "role": "user",
            "content": f"Files:\n{list_files(workspace)}\n\nRequest: {prompt}",
        },
    ]
    for _ in range(MAX_STEPS):
        reply = _ask_model(messages)
        messages.append({"role": "assistant", "content": reply})
        try:
            start, end = reply.index("{"), reply.rindex("}") + 1
            action = json.loads(reply[start:end])
        except (ValueError, json.JSONDecodeError):
            return {"steps": steps, "summary": reply[:500]}
        if ("done" in action or "summary" in action) and not steps:
            messages.append({"role": "user", "content":
                "You have not run any tool yet. Run the right tool first, "
                "then answer from its result."})
            continue
        if "done" in action or "summary" in action:
            return {"steps": steps,
                    "summary": action.get("done") or action["summary"]}
        tool = action.get("tool") or action.get("action")
        if tool not in TOOLS:
            messages.append({"role": "user", "content":
                "Reply with one JSON object: {\"tool\": name, \"args\": {...}} "
                "or {\"done\": \"...\"}"})
            continue
        args = action.get("args") or action.get("parameters") or {}
        if isinstance(args, dict) and "parameters" in args:
            args = args["parameters"]
        result = run_tool(tool, args)
        messages.append({"role": "user", "content": f"Tool result:\n{result}"})
    return {"steps": steps, "summary": "Stopped after the step limit."}
