"""Local-only web interface."""

from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from importlib.resources import files
import json
from urllib.parse import urlsplit

from .audit import AuditError, audit
from .report import render_report


ASSETS = {
    "/": ("index.html", "text/html"),
    "/style.css": ("style.css", "text/css"),
    "/app.js": ("app.js", "text/javascript"),
    "/service": ("service.html", "text/html"),
}


class Handler(BaseHTTPRequestHandler):
    def send_body(self, status: int, body: bytes, content_type: str, *, download=False):
        self.send_response(status)
        self.send_header("Content-Type", content_type + "; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        if download:
            self.send_header("Content-Disposition", 'attachment; filename="launch-report.html"')
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        path = urlsplit(self.path).path
        if path == "/api/report":
            if not getattr(self.server, "last_report", None):
                self.send_error(404, "Run a check first")
                return
            self.send_body(200, render_report(self.server.last_report).encode("utf-8"), "text/html", download=True)
        elif path in ASSETS:
            filename, content_type = ASSETS[path]
            self.send_body(200, files("launchcheck").joinpath("static", filename).read_bytes(), content_type)
        else:
            self.send_error(404, "Not found")

    def do_POST(self):
        if urlsplit(self.path).path != "/api/check":
            self.send_error(404, "Not found")
            return
        origin = self.headers.get("Origin")
        host = self.headers.get("Host", "")
        if origin and origin not in {f"http://{host}", f"https://{host}"}:
            self.send_error(403, "Cross-origin request denied")
            return
        if self.headers.get("Content-Type", "").split(";")[0] != "application/json":
            self.send_error(415, "Use application/json")
            return
        try:
            length = int(self.headers.get("Content-Length", "0"))
            if not 1 <= length <= 4096:
                raise ValueError("Request must be 1–4096 bytes")
            payload = json.loads(self.rfile.read(length))
            url = payload.get("url", "")
            if not isinstance(url, str):
                raise ValueError("URL must be text")
            result = audit(url)
        except (ValueError, json.JSONDecodeError, AuditError) as exc:
            self.send_body(400, json.dumps({"error": str(exc)}).encode("utf-8"), "application/json")
            return
        self.server.last_report = result
        self.send_body(200, json.dumps(result).encode("utf-8"), "application/json")


def serve(port: int = 8766):
    with ThreadingHTTPServer(("127.0.0.1", port), Handler) as server:
        server.last_report = None
        print(f"Website Launch Check: http://127.0.0.1:{port}", flush=True)
        print("Press Ctrl+C to stop.", flush=True)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass
