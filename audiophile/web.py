"""Run the Audiophile acquisition interface on this computer."""

import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from uuid import uuid4

from .acquisition import acquire, acquisition_url

HOST = "127.0.0.1"
PORT = 8765
ORIGIN = f"http://{HOST}:{PORT}"
SITE = Path(__file__).resolve().parent.parent / "site"
ASSETS = {
    "/": ("index.html", "text/html; charset=utf-8"),
    "/style.css": ("style.css", "text/css; charset=utf-8"),
    "/lamejs.js": ("lamejs.js", "text/javascript; charset=utf-8"),
    "/catalog.js": ("catalog.js", "text/javascript; charset=utf-8"),
    "/batch.js": ("batch.js", "text/javascript; charset=utf-8"),
    "/enhance.js": ("enhance.js", "text/javascript; charset=utf-8"),
    "/convert.js": ("convert.js", "text/javascript; charset=utf-8"),
    "/mp3-worker.js": ("mp3-worker.js", "text/javascript; charset=utf-8"),
    "/app.js": ("app.js", "text/javascript; charset=utf-8"),
    "/audiophile.zip": ("audiophile.zip", "application/zip"),
}


class Handler(BaseHTTPRequestHandler):
    def send(self, status, body, content_type):
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Content-Security-Policy", "default-src 'self'; media-src 'self' blob:; frame-ancestors 'none'")
        self.end_headers()
        self.wfile.write(body)

    def send_json(self, status, data):
        self.send(status, json.dumps(data).encode(), "application/json; charset=utf-8")

    def do_GET(self):
        if self.headers.get("Host") != f"{HOST}:{PORT}":
            self.send_error(403)
            return
        asset = ASSETS.get(self.path)
        if not asset:
            self.send_error(404)
            return
        name, content_type = asset
        path = SITE / name
        if not path.is_file():
            self.send_error(404)
            return
        self.send(200, path.read_bytes(), content_type)

    def do_POST(self):
        if (
            self.path != "/acquire"
            or self.headers.get("Host") != f"{HOST}:{PORT}"
            or self.headers.get("Origin") != ORIGIN
            or self.headers.get_content_type() != "application/json"
        ):
            self.send_json(403, {"error": "Open the local Audiophile page to download audio."})
            return
        try:
            size = int(self.headers.get("Content-Length", "0"))
            if not 0 < size <= 4096:
                raise ValueError("Invalid request length.")
            request = json.loads(self.rfile.read(size))
            if not isinstance(request, dict) or request.get("authorized") is not True:
                raise ValueError("Confirm you have permission to download the audio.")
            url = request.get("url")
            if not isinstance(url, str):
                raise ValueError("Enter a YouTube video URL.")
            kind, url = acquisition_url(url)
            if kind != "youtube":
                raise ValueError("Enter a YouTube video URL.")
            destination = Path.cwd() / "downloads" / uuid4().hex[:16]
            source = acquire(url, destination, authorized=True)
        except (OSError, RuntimeError, ValueError) as exc:
            self.send_json(400, {"error": str(exc)})
            return
        self.send_json(200, {"path": str(source)})


def main():
    with ThreadingHTTPServer((HOST, PORT), Handler) as server:
        print(f"Open {ORIGIN}/ to use Audiophile. Press Ctrl+C to stop.", flush=True)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass


if __name__ == "__main__":
    main()
