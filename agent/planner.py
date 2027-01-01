"""The agent loop. This runs ON the user's Sprite.

It asks the model what to do, runs the tools it picks, shows it the
results, and repeats until it answers. The model is reached through
a Sprites connector: CONNECTOR_BASE_URL points at the connector
gateway, and no API key exists on this machine.

With no connector configured, a tiny keyword planner keeps the demo
working offline for the common requests.
"""
import json
import os
import urllib.request

from agent.tools import TOOLS, list_files

MAX_STEPS = 15
CONNECTOR_BASE_URL = os.environ.get("CONNECTOR_BASE_URL", "")
MODEL = os.environ.get("MODEL", "openai/gpt-4.1-mini")

SYSTEM = """You are Pocket Sprite, a friendly agent living on the user's
personal computer. You help with their files using tools.
Always use tools before claiming anything about the files. Never say
you read or created something unless a tool result shows it. In your
final answer, quote the actual content or result the user asked for.
Keep it short and friendly."""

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
    _tool("merge_pdfs", "Merge all PDFs into merged.pdf"),
    _tool("resize_images", "Resize images to a max width",
          {"width": {"type": "integer"}}),
    _tool("make_gallery", "Build gallery.html from the photos"),
    _tool("read_text", "Read a text file",
          {"name": {"type": "string"}}, ["name"]),
    _tool("run_python", "Run a short Python script in the workspace",
          {"code": {"type": "string"}}, ["code"]),
]


def _ask_model(messages):
    req = urllib.request.Request(
        f"{CONNECTOR_BASE_URL}/chat/completions",
        data=json.dumps({
            "model": MODEL,
            "messages": messages,
            "tools": TOOL_SCHEMAS,
            "max_tokens": 1000,
        }).encode(),
        headers={"Content-Type": "application/json"},  # no key: connector adds it
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=120) as resp:
        return json.loads(resp.read())["choices"][0]["message"]


def _keyword_plan(prompt):
    """Offline fallback so the demo never hard-fails."""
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
        for name, args in _keyword_plan(prompt):
            run_tool(name, args)
        return {"steps": steps, "summary": steps[-1]["result"]}

    messages = [
        {"role": "system", "content": SYSTEM},
        {"role": "user",
         "content": f"Files:\n{list_files(workspace)}\n\nRequest: {prompt}"},
    ]
    for _ in range(MAX_STEPS):
        message = _ask_model(messages)
        messages.append(message)
        calls = message.get("tool_calls") or []
        if not calls:
            if not steps:  # must touch the files before answering
                messages.append({"role": "user", "content":
                    "Run the right tool first, then answer from its result."})
                continue
            return {"steps": steps, "summary": (message.get("content") or "")[:1000]}
        for call in calls:
            name = call["function"]["name"]
            args = json.loads(call["function"].get("arguments") or "{}")
            result = run_tool(name, args) if name in TOOLS else "Unknown tool."
            messages.append({
                "role": "tool",
                "tool_call_id": call["id"],
                "content": result,
            })
    return {"steps": steps, "summary": "Stopped after the step limit."}
