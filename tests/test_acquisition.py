import hashlib
import io
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from audiophile.acquisition import acquire, acquisition_url
from audiophile.engine import run


class Response(io.BytesIO):
    def __init__(self, data, length=None):
        super().__init__(data)
        self.headers = {"Content-Length": str(len(data) if length is None else length)}


class AcquisitionTests(unittest.TestCase):
    def test_youtube_forms_and_playlist_rejection(self):
        for url in (
            "https://youtu.be/0123456789A?si=tracking",
            "https://m.youtube.com/watch?v=0123456789A&list=PLabc",
            "https://www.youtube.com/shorts/0123456789A",
        ):
            self.assertEqual(acquisition_url(url), (
                "youtube", "https://www.youtube.com/watch?v=0123456789A",
            ))
        with self.assertRaises(ValueError):
            acquisition_url("https://www.youtube.com/playlist?list=PLabc")

    @patch("importlib.util.find_spec", return_value=True)
    @patch("audiophile.engine.run")
    def test_youtube_failure_reports_status_without_signed_url(self, command, _find_spec):
        command.side_effect = RuntimeError("403 Forbidden https://cdn.invalid/?token=private")
        with tempfile.TemporaryDirectory() as tmp:
            directory = Path(tmp) / "archive"
            with self.assertRaisesRegex(RuntimeError, "^YouTube audio download failed.*HTTP 403") as error:
                acquire("https://youtu.be/0123456789A", directory, True)
            self.assertNotIn("private", str(error.exception))
            self.assertFalse(directory.exists())
            self.assertEqual(command.call_args.args[-1], "https://www.youtube.com/watch?v=0123456789A")

    @patch("urllib.request.build_opener")
    def test_download_preserves_bytes_and_checks_response(self, opener):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            fixture = root / "fixture.wav"
            run("ffmpeg", "-v", "error", "-f", "lavfi", "-i", "sine=d=0.1", str(fixture))
            data = fixture.read_bytes()
            url = "https://example.com/audio.wav?token=private"
            destination = root / "archive"
            opener.return_value.open.return_value = Response(data)
            progress = []
            result = acquire(url, destination, True, progress=progress.append)
            self.assertEqual(result.read_bytes(), data)
            manifest_text = (destination / "provenance.json").read_text()
            manifest = json.loads(manifest_text)
            self.assertEqual(manifest["sha256"], hashlib.sha256(data).hexdigest())
            self.assertEqual(manifest["audio"]["codec_name"], "pcm_s16le")
            self.assertNotIn("private", manifest_text)
            self.assertEqual(progress, ["Downloading audio", "Verifying downloaded audio"])
            with self.assertRaises(FileExistsError):
                acquire(url, destination, True)

            destination = root / "partial"
            opener.return_value.open.return_value = Response(data, len(data) + 1)
            with self.assertRaisesRegex(RuntimeError, "incomplete"):
                acquire(url, destination, True)
            self.assertFalse(destination.exists())
            self.assertEqual(set(root.iterdir()), {fixture, result.parent})

            opener.return_value.open.return_value = Response(b"not audio")
            with self.assertRaises(RuntimeError):
                acquire(url, destination, True)
            self.assertFalse(destination.exists())
