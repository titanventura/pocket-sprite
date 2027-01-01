"""The agent's file tools. Small, safe, and file-focused.

Every tool works inside one workspace folder (the user's files on
their Sprite) and returns a short human-readable result.
"""
import os
import subprocess
import sys
import zipfile

IMAGE_EXTS = {".jpg", ".jpeg", ".png", ".gif", ".webp"}
TEXT_EXTS = {".txt", ".md", ".csv", ".json", ".log"}


def _safe(workspace, name):
    path = os.path.normpath(os.path.join(workspace, name))
    if not path.startswith(os.path.abspath(workspace)):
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
}
