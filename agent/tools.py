"""The agent's tools. They run inside the user's own Sprite.

File tools stay inside one workspace folder (the user's files) and
return a short human-readable result. run_shell is intentionally
unrestricted within the isolated Sprite, since it is the user's own
machine, but it starts in the workspace.
"""
import os
import subprocess
import sys
import zipfile

IMAGE_EXTS = {".jpg", ".jpeg", ".png", ".gif", ".webp"}
TEXT_EXTS = {".txt", ".md", ".csv", ".json", ".log"}
MAX_OUTPUT = 3000  # chars; keeps free-model context lean


def cap(text, limit=MAX_OUTPUT):
    text = str(text)
    if len(text) <= limit:
        return text
    return text[:limit] + f"\n... truncated ({len(text)} chars total)"


def is_hidden(relpath):
    """Junk that should never reach the model or listings."""
    parts = relpath.replace("\\", "/").split("/")
    if any(part == "__MACOSX" or part.startswith(".") for part in parts):
        return True
    return parts[-1] == "upload.zip"


def visible_files(workspace):
    out = []
    for root, dirs, files in os.walk(workspace):
        dirs[:] = [d for d in dirs if d != "__MACOSX" and not d.startswith(".")]
        for f in sorted(files):
            rel = os.path.relpath(os.path.join(root, f), workspace)
            if not is_hidden(rel):
                out.append(rel)
    return sorted(out)


def _safe(workspace, name):
    base = os.path.abspath(workspace)
    path = os.path.normpath(os.path.join(base, name))
    if path != base and not path.startswith(base + os.sep):
        raise ValueError("path escapes the workspace")
    return path


def list_files(workspace):
    files = visible_files(workspace)
    if not files:
        return "0 files total. (empty)"
    out = [f"{len(files)} files total:"]
    out += [
        f"{rel} ({os.path.getsize(os.path.join(workspace, rel))} bytes)"
        for rel in files[:100]
    ]
    if len(files) > 100:
        out.append(f"... and {len(files) - 100} more files not listed")
    return cap("\n".join(out), 8000)


def unzip(workspace, zip_name):
    path = _safe(workspace, zip_name)
    with zipfile.ZipFile(path) as z:
        names = [n for n in z.namelist()
                 if not n.endswith("/") and not is_hidden(n)]
        for n in names:  # reject zip-slip entries
            _safe(workspace, n)
            target = _safe(workspace, n)
            os.makedirs(os.path.dirname(target) or workspace, exist_ok=True)
            with z.open(n) as src, open(target, "wb") as dst:
                dst.write(src.read())
    return f"Unzipped {len(names)} files."


def make_zip(workspace, zip_name="results.zip"):
    path = _safe(workspace, zip_name)
    count = 0
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as z:
        for rel in visible_files(workspace):
            full = os.path.join(workspace, rel)
            if full != path and rel != zip_name:
                z.write(full, rel)
                count += 1
    return f"Zipped {count} files into {zip_name}."


def pdf_names(workspace):
    """All visible PDFs, sorted. Index in this list is the file number."""
    return [f for f in visible_files(workspace)
            if f.lower().endswith(".pdf")]


def pdf_inventory(workspace, names=None, *, inventory_names=None):
    """Numbered inventory of PDFs: pages, flags, first text.

    Numbers are 1-based positions in pdf_names(workspace) so the model
    can select by number instead of transcribing long filenames.
    """
    from pypdf import PdfReader

    all_pdfs = pdf_names(workspace) if inventory_names is None else inventory_names
    if names:
        wanted = [str(n) for n in names]
    else:
        wanted = all_pdfs
    out = []
    for name in wanted:
        item = {"index": (all_pdfs.index(name) + 1
                          if name in all_pdfs else None),
                "name": name, "pages": None, "flag": "", "text": ""}
        try:
            reader = PdfReader(_safe(workspace, name))
            if reader.is_encrypted:
                try:
                    opened = reader.decrypt("")
                except Exception:
                    opened = 0
                if not opened:
                    item["flag"] = "encrypted"
                    out.append(item)
                    continue
            item["pages"] = len(reader.pages)
            text = ""
            for page in reader.pages[:3]:
                text += " " + (page.extract_text() or "")
                if len(text) > 300:
                    break
            item["text"] = " ".join(text.split())[:300]
            if not item["text"]:
                item["flag"] = "no text layer, likely scanned"
        except FileNotFoundError:
            item["flag"] = "not found"
        except Exception as exc:
            item["flag"] = f"corrupt or unreadable ({type(exc).__name__})"
        out.append(item)
    return out


def inspect_pdfs(workspace, names=None, *, inventory_names=None):
    """Complete numbered inventory first, snippets as budget allows.

    Never silently truncates: the header states the total, every PDF
    up to 100 gets a line, and anything beyond is called out.
    """
    inventory = pdf_inventory(workspace, names, inventory_names=inventory_names)
    if not inventory:
        return "0 PDFs total. No PDFs found."
    total = len(inventory)
    header = (f"{total} PDFs total. Refer to files by number like [3] "
              "or exact name.")
    shown = inventory[:100]
    lines = [header]
    for item in shown:
        label = f"[{item['index']}]" if item["index"] else "[?]"
        if item["pages"] is not None:
            line = f"{label} {item['name']} ({item['pages']} pages)"
        else:
            line = f"{label} {item['name']}"
        if item["flag"]:
            line += f": {item['flag']}"
        lines.append(line)
    if len(inventory) > 100:
        lines.append(
            f"... and {len(inventory) - 100} more PDFs beyond the "
            "first 100, ask for a narrower inspection")
    # Snippets only with leftover budget, so the inventory itself
    # is never crowded out.
    budget = 8000 - len("\n".join(lines))
    for i, item in enumerate(shown):
        if budget <= 0:
            break
        if item["text"]:
            snippet = ": " + item["text"][:200]
            if len(snippet) <= budget:
                lines[i + 1] += snippet
                budget -= len(snippet)
    return cap("\n".join(lines), 8000)


def resolve_pdf_selection(workspace, files=None, file_numbers=None, *,
                          inventory_names=None):
    """Resolve names and/or inventory numbers to PDF names.

    Returns (names, problems): names deduped in selection order,
    problems describes duplicates and unknown numbers.
    """
    all_pdfs = pdf_names(workspace) if inventory_names is None else inventory_names
    picked = []
    problems = []

    def add(name, label):
        if name in picked:
            problems.append(f"duplicate skipped: {label}")
        else:
            picked.append(name)

    for entry in files or []:
        if isinstance(entry, int) or (
                isinstance(entry, str)
                and entry.strip().strip("[]#").isdigit()):
            number = int(str(entry).strip().strip("[]#"))
            if 1 <= number <= len(all_pdfs):
                add(all_pdfs[number - 1], f"[{number}] {all_pdfs[number - 1]}")
            else:
                problems.append(f"unknown file number: [{number}]")
        else:
            add(str(entry), str(entry))
    for entry in file_numbers or []:
        try:
            number = int(entry)
        except (TypeError, ValueError):
            problems.append(f"unknown file number: {entry}")
            continue
        if 1 <= number <= len(all_pdfs):
            add(all_pdfs[number - 1], f"[{number}] {all_pdfs[number - 1]}")
        else:
            problems.append(f"unknown file number: [{number}]")
    return picked, problems


def merge_pdfs(workspace, files=None, out_name="merged.pdf",
               file_numbers=None, *, inventory_names=None, selected=None):
    """Merge selected PDFs and return a verified receipt.

    Partial merge: encrypted, corrupt or missing files are excluded
    with reasons instead of aborting everything. The written output
    is re-read and its page count checked against the input sum.
    """
    from pypdf import PdfReader, PdfWriter

    # Freeze numbers before writing the output, including for standalone calls.
    if inventory_names is None:
        inventory_names = pdf_names(workspace)
    if files is None and file_numbers is None:
        pdfs = [f for f in inventory_names if f != out_name]
        problems = []
    else:
        if any(x is not None and not isinstance(x, list)
               for x in (files, file_numbers)):
            return "Error: PDF selections must be arrays. No output created."
        if not files and not file_numbers:
            return "Error: empty PDF selection. No output created."
        pdfs, problems = resolve_pdf_selection(
            workspace, files, file_numbers, inventory_names=inventory_names)
    if selected is not None:
        selected.extend(pdfs)
    excluded = list(problems)
    if out_name in pdfs:
        pdfs.remove(out_name)
        excluded.append(f"output file excluded as input: {out_name}")
    # Requested means distinct candidate files: duplicates and the
    # output itself do not inflate the denominator.
    requested = len(pdfs) + sum(
        1 for p in problems if p.startswith("unknown"))
    if not pdfs and not excluded:
        return ("Verified receipt: merged 0 of 0 requested PDFs. "
                "No PDFs found to merge, no output created.")
    writer = PdfWriter()
    included = []  # (name, pages)
    for pdf in pdfs:
        path = _safe(workspace, pdf)
        if not os.path.isfile(path):
            excluded.append(f"{pdf} (not found)")
            continue
        try:
            reader = PdfReader(path)
            if reader.is_encrypted:
                try:
                    opened = reader.decrypt("")
                except Exception:
                    opened = 0
                if not opened:
                    excluded.append(f"{pdf} (encrypted)")
                    continue
            pages = len(reader.pages)
            for page in reader.pages:
                writer.add_page(page)
        except Exception as exc:
            excluded.append(
                f"{pdf} (corrupt or unreadable, {type(exc).__name__})")
            continue
        included.append((pdf, pages))
    input_pages = sum(pages for _name, pages in included)
    if not included:
        return cap(
            f"Verified receipt: merged 0 of {requested} requested PDFs "
            f"into {out_name}. No output created. "
            f"Excluded: {'; '.join(excluded) or 'none'}.", 6000)
    out_path = _safe(workspace, out_name)
    parent = os.path.dirname(out_path)
    if parent:
        os.makedirs(parent, exist_ok=True)
    with open(out_path, "wb") as fh:
        writer.write(fh)
    try:
        output_pages = len(PdfReader(out_path).pages)
    except Exception:
        output_pages = None
    inventory = {name: i for i, name in enumerate(inventory_names, 1)}
    included_text = "; ".join(
        (f"[{inventory[name]}] " if inventory.get(name) else "")
        + f"{name} ({pages} pages)"
        for name, pages in included)
    receipt = (
        f"Verified receipt: merged {len(included)} of {requested} "
        f"requested PDFs into {out_name}. "
        f"Output pages: {output_pages} (input pages: {input_pages}). "
        f"Included: {included_text}. "
        f"Excluded: {'; '.join(excluded) if excluded else 'none'}.")
    if output_pages != input_pages:
        receipt = receipt.replace("Verified receipt:", "Verification failed:", 1)
        receipt += (
            " WARNING: output page count does not match input pages, "
            "the merge did not verify.")
    return cap(receipt, 6000)


def resize_images(workspace, width=800):
    from PIL import Image

    done = 0
    for f in sorted(os.listdir(workspace)):
        if os.path.splitext(f)[1].lower() in IMAGE_EXTS:
            img = Image.open(os.path.join(workspace, f))
            if img.width > width:
                height = int(img.height * width / img.width)
                img.resize((width, height)).save(os.path.join(workspace, f))
                done += 1
    return f"Resized {done} images to {width}px wide."


def make_gallery(workspace, out_name="gallery.html"):
    images = sorted(
        f
        for f in os.listdir(workspace)
        if os.path.splitext(f)[1].lower() in IMAGE_EXTS
    )
    cards = "\n".join(
        f'<figure><img src="{img}"><figcaption>{img}</figcaption></figure>'
        for img in images
    )
    html = (
        "<!DOCTYPE html><html><head><meta charset='utf-8'>"
        "<meta name='viewport' content='width=device-width,initial-scale=1'>"
        "<title>Gallery</title><style>body{font-family:sans-serif;background:#111;"
        "color:#eee}figure{display:inline-block;margin:8px}img{max-width:90vw;"
        "border-radius:8px}</style></head><body><h1>Gallery</h1>"
        f"{cards}</body></html>"
    )
    with open(_safe(workspace, out_name), "w") as fh:
        fh.write(html)
    return f"Gallery with {len(images)} photos saved as {out_name}."


def read_text(workspace, name, limit=2000):
    with open(_safe(workspace, name), errors="replace") as fh:
        return fh.read(limit)


def run_python(workspace, code, timeout=30):
    """Escape hatch for anything custom. Runs inside the workspace."""
    proc = subprocess.run(
        [sys.executable, "-c", code],
        cwd=workspace,
        capture_output=True,
        text=True,
        timeout=timeout,
    )
    out = (proc.stdout + proc.stderr).strip()
    return f"exit code: {proc.returncode}\n" + (cap(out, 2000) or "(no output)")


def run_shell(workspace, command, timeout=60):
    """Run a shell command on this Sprite, starting in the workspace.

    Unrestricted by design: this is the user's own isolated machine.
    Timeout is capped at 120 seconds and output at 3000 chars.
    """
    if not command or not str(command).strip():
        return "exit code: 2\n(no command given)"
    try:
        timeout = int(timeout)
    except (TypeError, ValueError):
        timeout = 60
    timeout = max(1, min(timeout, 120))
    try:
        proc = subprocess.run(
            ["/bin/bash", "-lc", str(command)],
            cwd=workspace,
            capture_output=True,
            text=True,
            errors="replace",
            timeout=timeout,
        )
        header = f"exit code: {proc.returncode}\n"
        out = (proc.stdout + proc.stderr).strip() or "(no output)"
    except subprocess.TimeoutExpired as exc:
        header = f"exit code: timeout after {timeout}s\n"
        partial = exc.stdout or ""
        if isinstance(partial, bytes):
            partial = partial.decode(errors="replace")
        out = partial.strip() or "(no output before timeout)"
    return header + cap(out, MAX_OUTPUT - len(header))


def write_file(workspace, path, content):
    """Write a text file in the workspace, creating folders as needed."""
    full = _safe(workspace, path)
    parent = os.path.dirname(full)
    if parent:
        os.makedirs(parent, exist_ok=True)
    text = content if isinstance(content, str) else str(content)
    with open(full, "w") as fh:
        fh.write(text)
    return f"Wrote {len(text.encode())} bytes to {path}."


def delete_file(workspace, path):
    """Delete one file in the workspace."""
    full = _safe(workspace, path)
    if not os.path.exists(full):
        return f"No such file: {path}"
    if os.path.isdir(full):
        return f"Not a file, not deleted: {path}"
    os.remove(full)
    return f"Deleted {path}."


def snapshot(workspace):
    """Map of relative path -> {size, mtime} for every workspace file."""
    out = {}
    for rel in visible_files(workspace):
        full = os.path.join(workspace, rel)
        try:
            out[rel] = {
                "size": os.path.getsize(full),
                "mtime": os.path.getmtime(full),
            }
        except OSError:
                continue  # file vanished mid-walk, skip it
    return out


def changed_files(before, after):
    """New or changed files between two snapshots, as [{path, size}]."""
    out = []
    for path in sorted(after):
        old = before.get(path)
        new = after[path]
        if old is None or old["size"] != new["size"] or old["mtime"] != new["mtime"]:
            out.append({"path": path, "size": new["size"]})
    return out


def merge_pdf_tool(ws, args, *, inventory_names=None, selected=None):
    # Only omission means "all". Preserve empty arrays and reject explicit null.
    keys = ("files", "pdfs", "names", "file_numbers", "numbers")
    if any(key in args and args[key] is None for key in keys):
        return "Error: null PDF selection. No output created."
    return merge_pdfs(
        ws, args.get("files", args.get("pdfs", args.get("names"))),
        args.get("output") or args.get("out_name") or "merged.pdf",
        args.get("file_numbers", args.get("numbers")),
        inventory_names=inventory_names, selected=selected)


# name -> (function, one-line description for the model)
TOOLS = {
    "list_files": (lambda ws, a: list_files(ws), "List all files with sizes"),
    "unzip": (lambda ws, a: unzip(ws, a.get("zip_name") or a.get("filename") or a.get("name") or "upload.zip"), "Unzip an uploaded zip"),
    "make_zip": (lambda ws, a: make_zip(ws), "Zip everything into results.zip"),
    "inspect_pdfs": (
        lambda ws, a, **kw: inspect_pdfs(ws, a.get("files") or a.get("names"), **kw),
        "Inspect PDFs: pages and first text, flags scanned or corrupt",
    ),
    "merge_pdfs": (
        merge_pdf_tool,
        "Merge PDFs selected by inventory number or name, verified receipt",
    ),
    "resize_images": (
        lambda ws, a: resize_images(ws, int(a.get("width", 800))),
        "Resize images to a max width",
    ),
    "make_gallery": (lambda ws, a: make_gallery(ws), "Build gallery.html from photos"),
    "read_text": (lambda ws, a: read_text(ws, a.get("name") or a.get("filename") or a.get("path")), "Read a text file"),
    "run_python": (
        lambda ws, a: run_python(ws, a["code"]),
        "Run a short Python script in the workspace",
    ),
    "run_shell": (
        lambda ws, a: run_shell(
            ws, a.get("command") or a.get("cmd") or "", a.get("timeout", 60)
        ),
        "Run a shell command on this computer, starting in the workspace",
    ),
    "write_file": (
        lambda ws, a: write_file(
            ws,
            a.get("path") or a.get("name") or a.get("filename"),
            a.get("content", a.get("text", "")),
        ),
        "Write a text file in the workspace",
    ),
    "delete_file": (
        lambda ws, a: delete_file(ws, a.get("path") or a.get("name") or a.get("filename")),
        "Delete a file in the workspace",
    ),
}
