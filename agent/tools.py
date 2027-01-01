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


def _safe(workspace, name):
    base = os.path.abspath(workspace)
    path = os.path.normpath(os.path.join(base, name))
    if path != base and not path.startswith(base + os.sep):
        raise ValueError("path escapes the workspace")
    return path


def list_files(workspace):
    out = []
    for root, _dirs, files in os.walk(workspace):
        for f in sorted(files):
            rel = os.path.relpath(os.path.join(root, f), workspace)
            size = os.path.getsize(os.path.join(root, f))
            out.append(f"{rel} ({size} bytes)")
    return "\n".join(out) or "(empty)"


def unzip(workspace, zip_name):
    path = _safe(workspace, zip_name)
    with zipfile.ZipFile(path) as z:
        names = [n for n in z.namelist() if not n.endswith("/")]
        for n in names:  # reject zip-slip entries
            _safe(workspace, n)
        z.extractall(workspace)
    return f"Unzipped {len(names)} files."


def make_zip(workspace, zip_name="results.zip"):
    path = _safe(workspace, zip_name)
    count = 0
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as z:
        for root, _dirs, files in os.walk(workspace):
            for f in files:
                full = os.path.join(root, f)
                if full != path:
                    z.write(full, os.path.relpath(full, workspace))
                    count += 1
    return f"Zipped {count} files into {zip_name}."


def merge_pdfs(workspace, out_name="merged.pdf"):
    from pypdf import PdfWriter

    pdfs = sorted(
        f for f in os.listdir(workspace) if f.lower().endswith(".pdf")
    )
    if not pdfs:
        return "No PDFs found to merge."
    writer = PdfWriter()
    for pdf in pdfs:
        writer.append(os.path.join(workspace, pdf))
    with open(_safe(workspace, out_name), "wb") as fh:
        writer.write(fh)
    return f"Merged {len(pdfs)} PDFs into {out_name}."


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


def read_text(workspace, name, limit=4000):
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
    return out[:4000] or "(no output)"


def run_shell(workspace, command, timeout=60):
    """Run a shell command on this Sprite, starting in the workspace.

    Unrestricted by design: this is the user's own isolated machine.
    Timeout is capped at 120 seconds and output at 8000 chars.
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
    return header + out[: 8000 - len(header)]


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
    for root, _dirs, files in os.walk(workspace):
        for f in files:
            full = os.path.join(root, f)
            try:
                out[os.path.relpath(full, workspace)] = {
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


# name -> (function, one-line description for the model)
TOOLS = {
    "list_files": (lambda ws, a: list_files(ws), "List all files with sizes"),
    "unzip": (lambda ws, a: unzip(ws, a.get("zip_name") or a.get("filename") or a.get("name") or "upload.zip"), "Unzip an uploaded zip"),
    "make_zip": (lambda ws, a: make_zip(ws), "Zip everything into results.zip"),
    "merge_pdfs": (lambda ws, a: merge_pdfs(ws), "Merge all PDFs into merged.pdf"),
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
