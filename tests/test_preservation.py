import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from audiophile.engine import export, inspect, run


class PreservationTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name)

    def fixture(self, codec):
        source = self.root / "Référence.wav"
        run(
            "ffmpeg", "-v", "error", "-f", "lavfi", "-i",
            "aevalsrc=0.1*sin(2*PI*440*t)|0.1*sin(2*PI*997*t):s=48000:d=0.2",
            "-metadata", "title=Reference", "-c:a", codec, str(source),
        )
        return source

    def test_24_bit_stereo_exports(self):
        source = self.fixture("pcm_s24le")
        for mode, extension, codec in (
            ("original", "wav", "pcm_s24le"), ("remux", "mka", "pcm_s24le"),
            ("flac", "flac", "flac"), ("alac", "m4a", "alac"),
            ("aac", "m4a", "aac"), ("mp3-v0", "mp3", "mp3"),
        ):
            with self.subTest(mode=mode):
                output = self.root / f"{mode}.{extension}"
                report = export(source, output, mode)
                self.assertEqual(report["output_codec"], codec)
                self.assertEqual(report["decoded_pcm_equal"], mode not in {"aac", "mp3-v0"})
                self.assertEqual((report["sample_rate"], report["channels"]), ("48000", 2))
                tags = {key.lower(): value for key, value in inspect(output)["container_tags"].items()}
                self.assertEqual(tags["title"], "Reference")
                if mode == "original":
                    self.assertEqual(source.read_bytes(), output.read_bytes())

    def test_unrepresentable_pcm_leaves_no_output(self):
        source = self.fixture("pcm_f32le")
        output = self.root / "float.flac"
        with self.assertRaisesRegex(RuntimeError, "changes decoded PCM"):
            export(source, output, "flac")
        self.assertEqual(list(self.root.iterdir()), [source])
        report = export(source, output, "flac", allow_pcm_change=True)
        self.assertTrue(report["pcm_quantized"])
        self.assertFalse(report["decoded_pcm_equal"])

    def test_concurrent_export_does_not_replace_winner(self):
        source = self.fixture("pcm_s24le")
        output = self.root / "copy.wav"
        with ThreadPoolExecutor(max_workers=2) as pool:
            jobs = [pool.submit(export, source, output, "original") for _ in range(2)]
        self.assertEqual(sum(isinstance(job.exception(), FileExistsError) for job in jobs), 1)
        self.assertEqual(sum(job.exception() is None for job in jobs), 1)
        self.assertEqual(output.read_bytes(), source.read_bytes())
