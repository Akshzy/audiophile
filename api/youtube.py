"""Resolve authorized public YouTube audio without storing media on Vercel."""

import json
from http.server import BaseHTTPRequestHandler
from urllib.parse import urlsplit

from yt_dlp import YoutubeDL
from yt_dlp.utils import DownloadError

from audiophile.acquisition import acquisition_url


class QuietLogger:
    # Extractor messages can contain signed URLs.
    def debug(self, message):
        pass

    def warning(self, message):
        pass

    def error(self, message):
        pass


def audio_url(url):
    with YoutubeDL({
        "format": "bestaudio[protocol=https]",
        "noplaylist": True,
        "cachedir": False,
        "retries": 0,
        "extractor_retries": 0,
        "socket_timeout": 6,
        "logger": QuietLogger(),
    }) as downloader:
        result = downloader.extract_info(url, download=False)
    if result.get("is_live") or result.get("vcodec") != "none" or result.get("acodec") == "none":
        raise ValueError("YouTube did not offer a downloadable audio-only file.")
    source = urlsplit(result.get("url", ""))
    if (
        source.scheme != "https"
        or not source.hostname
        or not source.hostname.endswith(".googlevideo.com")
        or source.username is not None
        or source.password is not None
    ):
        raise ValueError("YouTube did not offer a supported direct audio link.")
    return source.geturl()


class handler(BaseHTTPRequestHandler):
    def respond(self, status, body):
        payload = json.dumps(body).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(payload)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(payload)

    def do_POST(self):
        try:
            length = int(self.headers.get("Content-Length", "0"))
            if not 0 < length <= 4096 or self.headers.get_content_type() != "application/json":
                raise ValueError("Submit a YouTube video URL.")
            data = json.loads(self.rfile.read(length))
            if not isinstance(data, dict) or data.get("authorized") is not True:
                raise ValueError("Confirm that you have permission to download the audio.")
            url = data.get("url")
            if not isinstance(url, str):
                raise ValueError("Enter a YouTube video URL.")
            kind, canonical = acquisition_url(url)
            if kind != "youtube":
                raise ValueError("Enter a YouTube video URL.")
        except (UnicodeError, ValueError) as exc:
            self.respond(400, {"error": str(exc)})
            return

        try:
            source = audio_url(canonical)
        except DownloadError as exc:
            detail = str(exc).casefold()
            if any(item in detail for item in ("sign in", "403", "not a bot", "login required")):
                self.respond(502, {"error": "YouTube blocked access from the Vercel server. No audio link was returned."})
            else:
                self.respond(502, {"error": "YouTube did not provide an audio link for this video."})
            return
        except ValueError as exc:
            self.respond(502, {"error": str(exc)})
            return
        self.respond(200, {"url": source})
