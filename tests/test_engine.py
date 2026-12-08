import tempfile
import unittest
from pathlib import Path
from audiophile.engine import run, export, acquire

class EngineTests(unittest.TestCase):
    def test_formats(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d); source=p/'reference.wav'
            run('ffmpeg','-v','error','-f','lavfi','-i','sine=frequency=440:sample_rate=44100:duration=1','-ac','2',str(source))
            for mode,ext in [('original','wav'),('flac','flac'),('alac','m4a'),('mp3','mp3')]:
                with self.subTest(mode=mode):
                    dest=p/f'{mode}.{ext}'; report=export(source,dest,mode)
                    self.assertTrue(dest.stat().st_size>0)
                    self.assertEqual(report['decoded_pcm_equal'],mode!='mp3')
                    with self.assertRaises(FileExistsError): export(source,dest,mode)
    def test_permission(self):
        with self.assertRaises(ValueError): acquire('https://youtu.be/example','.')
    def test_url(self):
        with self.assertRaises(ValueError): acquire('https://example.com','.',True)
