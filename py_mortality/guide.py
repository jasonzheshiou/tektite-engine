"""Static delivery for the A/E human guide, kept inside the engine root."""
import re
from http.server import SimpleHTTPRequestHandler
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BASE = (ROOT / "docs" / "ae_app_guide").resolve()

_MIME = {".html": "text/html; charset=utf-8", ".json": "application/json",
         ".css": "text/css; charset=utf-8", ".js": "text/javascript; charset=utf-8",
         ".png": "image/png", ".jpg": "image/jpeg", ".svg": "image/svg+xml",
         ".mp4": "video/mp4", ".webm": "video/webm", ".wav": "audio/wav",
         ".vtt": "text/vtt; charset=utf-8", ".srt": "application/x-subrip"}


def _send_file(handler, fp):
    """Whole file for plain GETs, single-range slices for video seeking (206)."""
    data_len = fp.stat().st_size
    ctype = _MIME.get(fp.suffix.lower(), "application/octet-stream")
    start, end, partial = 0, data_len - 1, False
    rng = handler.headers.get("Range")
    if rng:
        m = re.fullmatch(r"bytes=(\d*)-(\d*)", rng.strip())
        if m and (m.group(1) or m.group(2)):
            lo, hi = m.group(1), m.group(2)
            start = int(lo) if lo else max(0, data_len - int(hi))
            end = min(int(hi) if hi else data_len - 1, data_len - 1)
            partial = True
        if start > end or start >= data_len:
            handler.send_response(416)
            handler.send_header("Content-Range", f"bytes */{data_len}")
            handler.end_headers()
            return
    with fp.open("rb") as f:
        f.seek(start)
        body = f.read(end - start + 1)
    handler.send_response(206 if partial else 200)
    handler.send_header("Content-Type", ctype)
    handler.send_header("Content-Length", str(len(body)))
    handler.send_header("Accept-Ranges", "bytes")
    if partial:
        handler.send_header("Content-Range", f"bytes {start}-{end}/{data_len}")
    handler.end_headers()
    handler.wfile.write(body)


def serve_static(handler, path):
    """Serve docs/ae_app_guide under /guide/, then defer to the app's static handler."""
    if path.startswith("/guide/"):
        rel = path[len("/guide/"):].split("?")[0] or "index.html"
        fp = (BASE / rel).resolve()
        if fp != BASE and BASE not in fp.parents:
            return handler._json({"error": "that guide path is not usable"}, 400)
        if not fp.is_file():
            return handler._json({"error": "guide file not found"}, 404)
        return _send_file(handler, fp)
    return SimpleHTTPRequestHandler.do_GET(handler)
