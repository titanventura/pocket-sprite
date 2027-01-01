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

from agent.tools import (TOOLS, cap, changed_files, inspect_pdfs,
                         list_files, pdf_names, snapshot)

AGENT_VERSION = "8"
MAX_STEPS = 8  # tool rounds per request, to conserve free model quota
RUN_TIMEOUT = 180  # seconds for one whole request
MAX_TOKENS = 2000
RETRY_MAX_TOKENS = 4000
REASONING = {"effort": "low", "exclude": True}
CONNECTOR_BASE_URL = os.environ.get("CONNECTOR_BASE_URL", "")
GEMINI_CONNECTOR_BASE_URL = os.environ.get("GEMINI_CONNECTOR_BASE_URL", "")

# Verified against the OpenRouter model list on 1 Jan 2027: all free,
# all support tool calling. Order from live logs that evening: GLM
# tool calls are reliable and fast, Nemotron fallback works, Gemma is
# frequently rate limited upstream so it goes last.
DEFAULT_MODELS = [
    "z-ai/glm-5.3:free",
    "nvidia/nemotron-3-ultra-550b-a55b:free",
    "prime-intellect/intellect-4:free",
    "google/gemma-4-31b-it:free",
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

# Provider chain, primary first. Gemini is primary when
# GEMINI_CONNECTOR_BASE_URL points at its Sprites connector gateway
# root; the connector serves native generateContent only, so the
# planner speaks that format for Gemini. OpenRouter free is fallback.
GEMINI_MODELS = [
    m.strip() for m in os.environ.get(
        "GEMINI_MODELS",
        "gemini-3.5-flash-lite,gemini-3.1-flash-lite").replace(";", ",").split(",")
    if m.strip()
]


def _targets():
    targets = []
    if GEMINI_CONNECTOR_BASE_URL:
        targets += [("gemini", GEMINI_CONNECTOR_BASE_URL, m)
                    for m in GEMINI_MODELS]
    if CONNECTOR_BASE_URL:
        targets += [("openrouter", CONNECTOR_BASE_URL, m) for m in MODELS]
    return targets


TARGETS = _targets()
PROVIDERS = [name for name, _url, _m in
             dict.fromkeys((t[0], t[1], "") for t in TARGETS)]
MODEL = TARGETS[0][2] if TARGETS else MODELS[0]

SYSTEM = """You are Pocket Sprite, a friendly agent on the user's
personal computer. You have at most 8 tool rounds per request, so be
efficient: batch independent tool calls in one round, and prefer the
built-in tools over writing scripts.

Rules:
- pypdf, Pillow and PyMuPDF are already installed. Never use apt or
  sudo (they cannot work here) and do not install packages for common
  PDF or image tasks. pip install --user only if truly needed.
- For PDF merges use inspect_pdfs first, then merge_pdfs with an
  explicit file list. If a PDF inspection summary is already in the
  first message, select the matching files from it and call
  merge_pdfs directly in round 1. Never try OCR, tesseract or poppler.
- If which files match is ambiguous, or PDFs are scanned with no
  text, state your best guess and ask the user to confirm. Do not
  merge, delete or overwrite anything destructive on a guess.
- The file list in the first message is current. Do not call
  list_files unless files changed since.
- Use tools before claiming anything. Create output files in the
  workspace so the user can download them, then name them and quote
  the actual result. Keep it short and friendly.
- Counts come from tool receipts, never from your own estimate.
  Quote receipt numbers exactly: how many files were merged, page
  counts, and every excluded file with its reason. Never invent a
  count that differs from the receipt.
- Never create a zip, archive or bundle unless the user explicitly
  asks for one. Downloadable outputs are the specific files created
  for the request, not a results.zip of everything.
- When the request says all or every, account for every candidate
  file: include it, or state why it was excluded. Prefer selecting
  PDFs by their inventory numbers (file_numbers) over typing long
  filenames, which risks omissions."""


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
          "Complete numbered inventory of PDFs: total count, pages, "
          "first text, scanned, encrypted or corrupt flags.",
          {"files": {"type": "array", "items": {"type": "string"}}}),
    _tool("merge_pdfs",
          "Merge PDFs selected by inventory file_numbers (preferred) "
          "or exact names. Returns a verified receipt with included "
          "and excluded files and page counts. Omit selection only "
          "if the user asked for all PDFs.",
          {"file_numbers": {"type": "array",
                            "items": {"type": "integer"}},
           "files": {"type": "array", "items": {"type": "string"}},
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


def wants_zip(prompt):
    """Require archive intent, not a .zip filename or document compression."""
    import re
    text = re.sub(r"\S+\.zip\b", "", (prompt or "").lower().replace("’", "'"))
    if re.search(r"\b(?:no|not|never|don't|without|avoid|skip)\b"
                 r"[^.,;\n]{0,40}\b(?:zip|zipping|archive|bundle|package|compress)\b", text):
        return False
    return bool(re.search(
        r"\b(?:zip|archive|bundle)\b|"
        r"\b(?:compress|package)\s+(?:(?:my|the|these|those|all|your|this|a)\s+)*"
        r"(?:files|folders?|directories|directory|everything)\b", text))


def tool_schemas(prompt=None):
    """Tools for one run. make_zip only when zip was requested, so
    the model cannot voluntarily bundle everything into results.zip."""
    if wants_zip(prompt):
        return list(TOOL_SCHEMAS)
    return [t for t in TOOL_SCHEMAS
            if t["function"]["name"] != "make_zip"]


def _payload(model, messages, allow_tools, max_tokens=MAX_TOKENS,
             reasoning=True, provider="openrouter", prompt=None):
    payload = {
        "model": model,
        "messages": [{k: v for k, v in m.items()
                      if not k.startswith("_")} for m in messages],
        "tools": tool_schemas(prompt) if allow_tools else [],
        "max_tokens": max_tokens,
    }
    if reasoning:
        # Reasoning tokens count against max_tokens. Cap effort so a
        # reasoning model cannot spend the whole budget thinking and
        # return no tool call or content.
        if provider == "gemini":
            payload["reasoning_effort"] = "low"
        else:
            payload["reasoning"] = dict(REASONING)
    return payload


def _is_empty(message):
    if message.get("tool_calls"):
        return False
    content = message.get("content")
    return not (isinstance(content, str) and content.strip())



def _gemini_payload(messages, allow_tools, max_tokens=MAX_TOKENS,
                    reasoning=True, prompt=None):
    """Convert chat messages to Gemini generateContent format."""
    system = []
    contents = []
    call_names = {}
    for msg in messages:
        role = msg.get("role")
        content = msg.get("content")
        if role == "system":
            if content:
                system.append({"text": str(content)})
        elif role == "user":
            contents.append({"role": "user",
                             "parts": [{"text": str(content or "")}]})
        elif role == "assistant":
            if msg.get("_gemini_parts"):
                contents.append({"role": "model",
                                 "parts": msg["_gemini_parts"]})
                continue
            parts = []
            if isinstance(content, str) and content.strip():
                parts.append({"text": content})
            for call in msg.get("tool_calls") or []:
                fn = call.get("function") or {}
                args = _parse_args(call) or {}
                if call.get("id"):
                    call_names[call["id"]] = fn.get("name") or ""
                parts.append({"functionCall": {
                    "name": fn.get("name") or "", "args": args}})
            if parts:
                contents.append({"role": "model", "parts": parts})
        elif role == "tool":
            name = msg.get("name") or call_names.get(
                msg.get("tool_call_id"), "tool")
            contents.append({"role": "user", "parts": [{
                "functionResponse": {
                    "name": name,
                    "response": {"result": str(content or "")}}}]})
    payload = {"contents": contents,
               "generationConfig": {"maxOutputTokens": max_tokens}}
    if reasoning:
        payload["generationConfig"]["thinkingConfig"] = {
            "thinkingLevel": "low"}
    if system:
        payload["systemInstruction"] = {"parts": system}
    if allow_tools:
        declarations = []
        for tool in tool_schemas(prompt):
            fn = tool["function"]
            declarations.append({
                "name": fn["name"],
                "description": fn["description"],
                "parameters": fn["parameters"],
            })
        payload["tools"] = [{"functionDeclarations": declarations}]
    return payload


def _parse_gemini(data):
    """Gemini response to (chat message, finish_reason)."""
    candidate = data["candidates"][0]
    parts = (candidate.get("content") or {}).get("parts") or []
    text = "".join(part.get("text", "") for part in parts)
    calls = []
    for index, part in enumerate(parts):
        call = part.get("functionCall")
        if call:
            calls.append({
                "id": f"gemini_{index}",
                "type": "function",
                "function": {
                    "name": call.get("name") or "",
                    "arguments": json.dumps(call.get("args") or {}),
                },
            })
    message = {"role": "assistant", "content": text or None}
    if calls:
        message["tool_calls"] = calls
        # Gemini 3 requires the thought_signature inside functionCall
        # parts to be sent back verbatim on the next round.
        message["_gemini_parts"] = parts
    finish = candidate.get("finishReason") or ""
    return message, ("length" if finish == "MAX_TOKENS" else finish.lower())


def _ask_model(messages, models=None, allow_tools=True, prompt=None):
    """Ask the model, trying each free model in turn.

    Returns (message, model_used, attempts). Raises if every free
    model fails, for example all of them rate limited. A response
    truncated by reasoning (finish_reason length, no tool call, no
    content) is retried once with more room, then the next model.
    """
    errors = []
    attempts = 0
    if models:
        # Plain model names mean the OpenRouter connector (tests, and
        # the sticky list in run_agent passes full targets instead).
        targets = [t if isinstance(t, tuple)
                   else ("openrouter", CONNECTOR_BASE_URL, t)
                   for t in models]
    else:
        targets = _targets()
    for provider, base_url, model in targets:
        max_tokens = MAX_TOKENS
        reasoning = True
        retried_truncation = False
        while True:
            attempts += 1
            if provider == "gemini":
                url = (f"{base_url.rstrip('/')}/v1beta/models/"
                       f"{model}:generateContent")
                body = _gemini_payload(messages, allow_tools,
                                       max_tokens, reasoning, prompt)
            else:
                url = f"{base_url.rstrip('/')}/chat/completions"
                body = _payload(model, messages, allow_tools,
                                max_tokens, reasoning, provider, prompt)
            req = urllib.request.Request(
                url,
                data=json.dumps(body).encode(),
                headers={"Content-Type": "application/json"},
                method="POST",
            )
            try:
                with urllib.request.urlopen(req, timeout=60) as resp:
                    data = json.loads(resp.read())
            except urllib.error.HTTPError as exc:
                detail = exc.read().decode(errors="replace")[:300] if exc.fp else ""
                if exc.code == 400 and reasoning:
                    reasoning = False  # provider rejects the parameter
                    continue
                errors.append(
                    f"{provider}/{model}: HTTP {exc.code} {detail}".strip())
                break
            except Exception as exc:  # network error, timeout, bad JSON
                errors.append(f"{model}: {exc}")
                break
            if isinstance(data, dict) and data.get("error"):
                err = data["error"]
                detail = err.get("message", err) if isinstance(err, dict) else err
                errors.append(f"{model}: {detail}")
                break
            try:
                if provider == "gemini":
                    message, finish_reason = _parse_gemini(data)
                else:
                    choice = data["choices"][0]
                    message = choice["message"]
                    finish_reason = choice.get("finish_reason")
            except (KeyError, IndexError, TypeError):
                errors.append(f"{model}: unexpected response {str(data)[:200]}")
                break
            if not isinstance(message, dict):
                errors.append(f"{model}: unexpected message {str(message)[:200]}")
                break
            if _is_empty(message):
                # Truncated reasoning or an empty reply: never surface
                # this as the final answer. Retry once with more room.
                if not retried_truncation:
                    retried_truncation = True
                    max_tokens = RETRY_MAX_TOKENS
                    continue
                errors.append(
                    f"{model}: empty reply "
                    f"(finish_reason={finish_reason})")
                break
            return message, model, attempts
    raise RuntimeError(
        "All free models failed, most likely a free model rate limit. "
        "Wait a bit and try again. Tried: " + "; ".join(errors)
    )



_PDF_WORDS = ("pdf", "merge", "related", "doc", "file", "insurance",
              "pharmacy", "bill", "combine", "together", "resume",
              "cv", "certificate", "invoice")

_STOPWORDS = {
    "all", "every", "each", "combine", "merge", "merged", "into",
    "one", "single", "pdf", "pdfs", "file", "files", "doc", "docs",
    "document", "documents", "give", "get", "related", "whichever",
    "alone", "manner", "together", "please", "the", "my", "me",
    "only", "just", "with", "from", "that", "this", "them", "those",
    "these", "want", "need", "make", "create",
}
_SYNONYMS = {"resume": ("resume", "cv"), "cv": ("cv", "resume")}


def _category_keywords(prompt):
    """Category words from an 'all X' request, e.g. resumes -> resume."""
    import re

    words = re.findall(r"[a-z]+", prompt.lower())
    keywords = []
    for word in words:
        stem = word[:-1] if word.endswith("s") and len(word) > 3 else word
        if stem not in _STOPWORDS and len(stem) >= 2 \
                and stem not in keywords:
            keywords.append(stem)
    return keywords


def _candidates(workspace, prompt, inventory_names=None):
    """Filename candidates for an 'all X' request, from the inventory.

    Deterministic completeness check: if the user said all/every,
    every PDF whose filename matches a category keyword must be
    accounted for. Returns (keywords, [inventory items]).
    """
    import re

    text = prompt.lower()
    if not re.search(r"\b(all|every|each)\b", text):
        return [], []
    keywords = _category_keywords(prompt)
    if not keywords:
        return [], []
    needles = []
    for keyword in keywords:
        needles.extend(_SYNONYMS.get(keyword, (keyword,)))
    found = []
    if inventory_names is None:
        inventory_names = pdf_names(workspace)
    for index, name in enumerate(inventory_names, 1):
        if any(needle in name.lower() for needle in needles):
            found.append({"name": name, "index": index})
    return keywords, found


def _preinspect(workspace, prompt, inventory_names=None):
    """Deterministic PDF inspection before the first model call.

    For document requests this saves a whole model round: the model
    sees the complete numbered inventory up front and can select by
    number and call merge_pdfs in round 1. For 'all X' requests it
    also lists the filename candidates that must all be accounted
    for. Returns "" when not applicable.
    """
    text = prompt.lower()
    if not any(word in text for word in _PDF_WORDS):
        return ""
    if inventory_names is None:
        inventory_names = pdf_names(workspace)
    if not inventory_names:
        return ""
    try:
        summary = inspect_pdfs(workspace, inventory_names=inventory_names)
    except Exception:
        return ""
    keywords, candidates = _candidates(workspace, prompt, inventory_names)
    if candidates:
        listing = "; ".join(
            f"[{item['index']}] {item['name']}" for item in candidates)
        summary += (
            f"\n\nCompleteness check: the request says all/every. "
            f"Filename candidates for {'/'.join(keywords)}: "
            f"{len(candidates)} files: {listing}. Account for every "
            "candidate: pass all their numbers in merge_pdfs "
            "file_numbers, or state the exclusion reason for any "
            "you leave out. Encrypted or corrupt candidates are "
            "excluded by the tool and named in its receipt.")
    return cap(summary, 8000)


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
    if wants_zip(p):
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
    merge_results = {}  # Latest result per output, including failed retries.
    model_calls = 0
    started = time.time()
    before = snapshot(workspace)
    inventory_names = tuple(pdf_names(workspace))
    _keywords, candidates = _candidates(workspace, prompt, inventory_names)
    candidate_names = {item["name"] for item in candidates}
    last_merge_picked = None  # names requested in the latest merge
    completeness_nudged = False
    zip_intent = wants_zip(prompt)

    def stopped():
        if cancel_event is not None and cancel_event.is_set():
            return "Cancelled."
        if time.time() - started > RUN_TIMEOUT:
            return "Stopped: this run took too long. Try a smaller request."
        return None

    def finish(summary, model, *, model_answer=False):
        if merge_results:
            report = "\n\n".join(merge_results.values())
            if model_answer:
                summary = report
            elif summary != report:
                summary += "\n\n" + report
        if candidate_names and last_merge_picked is not None:
            omitted = sorted(candidate_names - set(last_merge_picked))
            if omitted:
                summary += (
                    "\n\nWarning: "
                    f"{len(omitted)} filename candidate(s) matching "
                    "your request were not included in the merge: "
                    + "; ".join(omitted) + ".")
        outputs = [
            item for item in changed_files(before, snapshot(workspace))
            if os.path.basename(item["path"]) != "upload.b64"
            and (zip_intent
                 or os.path.basename(item["path"]) != "results.zip")
            and "__pycache__" not in item["path"].split(os.sep)
        ]
        return {"steps": steps, "summary": summary,
                "outputs": outputs, "model": model,
                "model_calls": model_calls}

    def run_tool(name, args):
        nonlocal last_merge_picked
        if name == "make_zip" and not zip_intent:
            result = ("Blocked: the user did not ask for a zip or "
                      "bundle, so no results.zip was created. "
                      "Downloadable outputs are the specific files "
                      "created for this request.")
            steps.append({"tool": name, "args": args,
                          "result": result})
            return result
        zip_path = os.path.join(workspace, "results.zip")
        zip_before = (os.path.getmtime(zip_path)
                      if os.path.exists(zip_path) else None)
        if name not in TOOLS:
            result = f"Unknown tool: {name}. Pick one of: {', '.join(TOOLS)}."
        else:
            fn, _desc = TOOLS[name]
            try:
                if name == "merge_pdfs":
                    last_merge_picked = []
                    result = fn(workspace, args, inventory_names=inventory_names,
                                selected=last_merge_picked)
                elif name == "inspect_pdfs":
                    result = fn(workspace, args, inventory_names=inventory_names)
                else:
                    result = fn(workspace, args)
            except Exception as exc:
                result = f"Error: {exc}. Check argument names and retry."
            if not isinstance(result, str):
                result = str(result)
        if not zip_intent and name in ("run_shell", "run_python") \
                and os.path.exists(zip_path) \
                and os.path.getmtime(zip_path) != zip_before:
            os.remove(zip_path)
            result += ("\nNote: results.zip was removed because "
                       "the user did not ask for a zip or bundle.")
        limit = {"inspect_pdfs": 8000, "merge_pdfs": 6000,
                 "list_files": 8000}.get(name, 3000)
        result = cap(result, limit)
        if name == "merge_pdfs":
            output = args.get("output") or args.get("out_name") or "merged.pdf"
            merge_results[str(output)] = result
        steps.append({"tool": name, "args": args, "result": cap(result, 1500)})
        return result

    targets = _targets()
    if not targets:
        for name, args in _keyword_plan(prompt):
            run_tool(name, args)
        return finish(steps[-1]["result"], "offline")

    first = f"Files:\n{list_files(workspace)}"
    summary = _preinspect(workspace, prompt, inventory_names)
    if summary:
        steps.append({"tool": "inspect_pdfs (automatic)", "args": {},
                      "result": cap(summary, 3000)})
        first += (
            "\n\nPDF inspection (already done for you, do not call "
            "inspect_pdfs again):\n" + summary +
            "\n\nSelect the files that match the request from this "
            "inventory. Only for a requested merge, call merge_pdfs with "
            "file_numbers for every match. Ask to confirm only if "
            "the match is genuinely ambiguous or scanned."
        )
    messages = [
        {"role": "system", "content": SYSTEM},
        {"role": "user", "content": f"{first}\n\nRequest: {prompt}"},
    ]
    model_used = MODEL
    models = list(targets)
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
            messages, models, allow_tools=not last, prompt=prompt)
        model_calls += attempts
        # Stick with the model that worked, to spare free quota.
        models = ([t for t in models if t[2] == model_used]
                  + [t for t in models if t[2] != model_used])
        messages.append(message)
        calls = message.get("tool_calls") or []
        if not calls:
            real_steps = [x for x in steps if not x["tool"].endswith("(automatic)")]
            if str(message.get("content") or "").rstrip().endswith("?"):
                return finish(cap(message["content"], 1000), model_used)
            if not real_steps and not nudged:
                nudged = True
                messages.append({"role": "user", "content":
                    "Run the right tool first, then answer from its result."})
                continue
            content = message.get("content") or ""
            if not isinstance(content, str):
                content = json.dumps(content)
            return finish(cap(content, 1000), model_used, model_answer=True)
        if last:
            break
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
                "name": name,
                "tool_call_id": call.get("id") or f"call_{index}",
                "content": result,
            })
        if candidate_names and last_merge_picked \
                and not completeness_nudged \
                and round_no < MAX_STEPS:
            omitted = [item for item in candidates
                       if item["name"] not in set(last_merge_picked)]
            if omitted:
                completeness_nudged = True
                listing = "; ".join(
                    f"[{item['index']}] {item['name']}"
                    for item in omitted)
                numbers = [item["index"] for item in candidates]
                messages.append({"role": "user", "content":
                    "Completeness check failed: your merge omitted "
                    f"{len(omitted)} filename candidate(s) for this "
                    f"all/every request: {listing}. Call merge_pdfs "
                    f"again with file_numbers {numbers} so every "
                    "candidate is included or excluded by the tool "
                    "with a reason in the receipt, unless you can "
                    "state a clear reason each omitted file does "
                    "not match."})
    return finish("Stopped after the step limit. Ask me to continue "
                  "if you want more done.", model_used)
