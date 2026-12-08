import json
import os
import re
import tempfile
import time
from datetime import datetime, timezone
from http.client import HTTPException
from pathlib import Path
from urllib.parse import parse_qs, urlsplit


YOUTUBE_HOSTS = {"youtube.com", "www.youtube.com", "music.youtube.com", "m.youtube.com", "youtu.be"}
AUDIO_EXTENSIONS = {".aac", ".aif", ".aiff", ".alac", ".flac", ".m4a", ".mp3", ".oga",
                    ".ogg", ".opus", ".wav", ".webm", ".wma", ".wv"}
MAX_DOWNLOAD = 1024**3


def acquisition_url(url):
    if any(character.isspace() for character in url):
        raise ValueError("Encode spaces and other whitespace in the URL.")
    parsed = urlsplit(url)
    if (parsed.scheme != "https" or not parsed.hostname or parsed.username is not None
            or parsed.password is not None):
        raise ValueError("Expected an HTTPS URL without embedded credentials.")
    if parsed.hostname not in YOUTUBE_HOSTS:
        if Path(parsed.path).suffix.lower() not in AUDIO_EXTENSIONS:
            raise ValueError("Expected a YouTube video or a direct HTTPS audio file URL.")
        return "direct", url

    if parsed.hostname == "youtu.be":
        video_id = parsed.path.removeprefix("/")
    elif parsed.path == "/watch":
        ids = parse_qs(parsed.query).get("v", [])
        video_id = ids[0] if len(ids) == 1 else ""
    elif parsed.path.startswith(("/shorts/", "/live/", "/embed/")):
        video_id = parsed.path.split("/", 2)[2]
    else:
        video_id = ""
    if not re.fullmatch(r"[a-zA-Z0-9_-]{11}", video_id):
        raise ValueError("Expected a supported single YouTube video URL.")
    return "youtube", f"https://www.youtube.com/watch?v={video_id}"


def download_direct(url, staging):
    from urllib.error import HTTPError, URLError
    from urllib.request import HTTPRedirectHandler, Request, build_opener

    class HTTPSRedirects(HTTPRedirectHandler):
        def redirect_request(self, req, fp, code, msg, headers, newurl):
            parsed = urlsplit(newurl)
            if parsed.scheme != "https" or parsed.username is not None or parsed.password is not None:
                raise RuntimeError("The server redirected to an unsupported URL.")
            return super().redirect_request(req, fp, code, msg, headers, newurl)

    path = staging / ("source" + Path(urlsplit(url).path).suffix.lower())
    request = Request(url, headers={
        "User-Agent": "Audiophile/0.1 (https://github.com/Akshzy/audiophile)",
    })
    try:
        with build_opener(HTTPSRedirects()).open(request, timeout=30) as response:
            with path.open("wb") as stream:
                size = 0
                expected = response.headers.get("Content-Length")
                if expected and expected.isdecimal() and int(expected) > MAX_DOWNLOAD:
                    raise RuntimeError("The audio file exceeds the 1 GiB download limit.")
                deadline = time.monotonic() + 600
                while chunk := response.read(1024 * 1024):
                    size += len(chunk)
                    if size > MAX_DOWNLOAD or time.monotonic() > deadline:
                        raise RuntimeError("The download exceeded its size or time limit.")
                    stream.write(chunk)
                if expected and expected.isdecimal() and size != int(expected):
                    raise RuntimeError("The server returned an incomplete audio file.")
    except HTTPError as exc:
        raise RuntimeError(f"The audio server returned HTTP {exc.code}.") from None
    except (URLError, TimeoutError, HTTPException):
        raise RuntimeError("Could not read the audio server over HTTPS.") from None
    return path


def download_youtube(url, staging):
    from .engine import run

    import importlib.util
    import sys

    if importlib.util.find_spec("yt_dlp") is None:
        raise RuntimeError("Install the optional YouTube dependency from requirements.txt.")
    try:
        filename = run(
            sys.executable, "-m", "yt_dlp", "--ignore-config", "--no-plugin-dirs",
            "--no-playlist", "--no-cache-dir", "--js-runtimes", "node", "--format", "bestaudio",
            "--extractor-retries", "1", "--retries", "1", "--socket-timeout", "20",
            "--max-filesize", str(MAX_DOWNLOAD), "--no-progress",
            "--output", str(staging / "source.%(ext)s"),
            "--print", "after_move:filepath", "--no-simulate", "--", url,
        ).decode().strip()
    except RuntimeError as exc:
        # Downloader diagnostics can include signed CDN URLs.
        detail = str(exc).casefold()
        if "403 forbidden" in detail:
            reason = "The network or source returned HTTP 403."
        elif "no supported javascript runtime" in detail or "challenge solving failed" in detail:
            reason = "Install Node.js 22+ or Deno 2.3+ and update the dependencies from requirements.txt."
        elif "sign in" in detail or "login required" in detail:
            reason = "YouTube requires sign-in for this request. The local app uses public video access."
        elif "video unavailable" in detail or "private video" in detail:
            reason = "YouTube reported that this video is unavailable."
        elif "timed out" in detail:
            reason = "The network request timed out."
        elif "requested format is not available" in detail:
            reason = "No downloadable audio-only format was available."
        else:
            reason = "The video or its audio could not be retrieved."
        raise RuntimeError(f"YouTube audio download failed. {reason}") from None
    if not filename:
        raise RuntimeError("YouTube did not return a downloadable audio-only file.")
    path = Path(filename)
    if path.parent != staging or path.is_symlink() or not path.is_file():
        raise RuntimeError("YouTube downloader returned an unexpected output path.")
    if path.stat().st_size > MAX_DOWNLOAD:
        raise RuntimeError("The audio file exceeds the 1 GiB download limit.")
    return path


def acquire(url, directory, authorized=False, *, progress=None):
    from .engine import audio_summary, file_hash, inspect, pcm_hash

    if not authorized:
        raise ValueError("Confirm permission to download this recording first.")
    kind, url = acquisition_url(url)
    directory = Path(directory).absolute()
    if os.path.lexists(directory):
        raise FileExistsError(directory)
    directory.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=directory.parent) as tmp:
        if progress:
            progress("Downloading audio")
        download = download_youtube if kind == "youtube" else download_direct
        path = download(url, Path(tmp))
        if progress:
            progress("Verifying downloaded audio")
        manifest = {
            "schema_version": 1,
            "acquired_at": datetime.now(timezone.utc).isoformat(),
            "adapter": kind,
            "source_host": urlsplit(url).hostname,
            "file": path.name,
            "sha256": file_hash(path),
            "decoded_pcm_sha256": pcm_hash(path),
            "audio": audio_summary(inspect(path)),
        }
        if kind == "youtube":
            manifest["video_id"] = urlsplit(url).query.removeprefix("v=")
        staged_manifest = Path(tmp) / "provenance.json"
        staged_manifest.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
        for item in (path, staged_manifest):
            with item.open("rb+") as stream:
                os.fsync(stream.fileno())
        directory.mkdir()
        target = directory / path.name
        manifest_target = directory / staged_manifest.name
        try:
            os.link(staged_manifest, manifest_target)
            os.link(path, target)
        except BaseException:
            target.unlink(missing_ok=True)
            manifest_target.unlink(missing_ok=True)
            directory.rmdir()
            raise
    return target
