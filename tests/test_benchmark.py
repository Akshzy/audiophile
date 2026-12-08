import importlib.util
import tempfile
import unittest
from pathlib import Path

from audiophile.benchmark import compare, prepare
from audiophile.engine import run


@unittest.skipUnless(importlib.util.find_spec("numpy"), "NumPy is optional")
class BenchmarkTests(unittest.TestCase):
    def test_codec_padding_and_candidate_alignment(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            source = root / "source.wav"
            run(
                "ffmpeg", "-v", "error", "-f", "lavfi", "-i",
                "sine=frequency=997:sample_rate=48000:duration=0.11",
                str(source),
            )
            suite = root / "suite"
            manifest = prepare(source, suite, [64])
            reference = suite / "reference.wav"
            for entry in manifest["degradations"]:
                with self.subTest(codec=entry["codec"]):
                    result = compare(reference, suite / entry["file"])
                    self.assertEqual(result["frames_compared"], 5280)
                    self.assertGreater(result["baseline"]["error_rms_by_channel"][0], 0)

            delayed = root / "delayed.wav"
            run(
                "ffmpeg", "-v", "error", "-i", str(reference), "-af", "adelay=32S",
                "-c:a", "pcm_f32le", str(delayed),
            )
            result = compare(reference, suite / "aac-64k.m4a", delayed, candidate_delay=32)
            self.assertEqual(result["frames_compared"], 5280)
            self.assertEqual(result["candidate"]["error_rms_by_channel"], [0.0])
