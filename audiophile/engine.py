import hashlib
import json
import subprocess
import tempfile
from pathlib import Path
from urllib.parse import urlparse


def run(*args):
    return subprocess.run(args, check=True, capture_output=True).stdout


def inspect(path):
    data = json.loads(run('ffprobe', '-v', 'error', '-select_streams', 'a:0', '-show_streams', '-show_format', '-of', 'json', str(path)))
    if not data.get('streams'):
        raise ValueError('No audio stream found')
    return data['streams'][0]


def pcm_hash(path):
    return run('ffmpeg', '-v', 'error', '-i', str(path), '-map', '0:a:0', '-c:a', 'pcm_s32le', '-f', 'hash', '-hash', 'sha256', '-').decode().strip()


def acquire(url, directory, authorized=False):
    if not authorized:
        raise ValueError('Confirm permission to download this recording first.')
    parsed = urlparse(url)
    if parsed.scheme != 'https' or parsed.hostname not in {'youtube.com','www.youtube.com','music.youtube.com','youtu.be','m.youtube.com'} or parsed.username or parsed.password:
        raise ValueError('Expected an HTTPS YouTube URL')
    import yt_dlp
    with yt_dlp.YoutubeDL({'format':'bestaudio/best','noplaylist':True,'outtmpl':str(Path(directory)/'source.%(ext)s'),'quiet':True,'restrictfilenames':True}) as downloader:
        info = downloader.extract_info(url, download=True)
        path = Path(downloader.prepare_filename(info))
    if not path.is_file():
        raise RuntimeError('Download did not produce an audio file')
    return path


def export(source, destination, mode):
    source, destination = Path(source), Path(destination)
    if destination.exists():
        raise FileExistsError(destination)
    if mode not in {'original','mp3','flac','alac'}:
        raise ValueError('Unsupported output mode')
    original = inspect(source)
    expected = {'mp3':'.mp3','flac':'.flac','alac':'.m4a'}.get(mode)
    if expected and destination.suffix.lower()!=expected:
        raise ValueError(f'Expected {expected} extension')
    destination.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=destination.parent) as tmp:
        output = Path(tmp)/destination.name
        if mode=='original':
            args=['-c:a','copy']
        elif mode=='mp3':
            args=['-c:a','libmp3lame','-b:a','320k']
        else:
            args=['-c:a',mode]
        run('ffmpeg','-nostdin','-v','error','-i',str(source),'-map','0:a:0','-map_metadata','0',*args,str(output))
        result=inspect(output)
        # Full decode detects corrupt output; PCM equality is measured, not assumed.
        before, after=pcm_hash(source),pcm_hash(output)
        if mode=='original' and before!=after:
            raise RuntimeError('Source preservation check failed')
        report={'source_codec':original['codec_name'],'output_codec':result['codec_name'],'sample_rate':result['sample_rate'],'channels':result['channels'],'decoded_pcm_equal':before==after,'source_lossless_not_established':True,'enhancement_applied':False}
        # Exclusive creation prevents accidental overwrite.
        with destination.open('xb') as target, output.open('rb') as src:
            import shutil
            try:
                shutil.copyfileobj(src,target)
            except BaseException:
                destination.unlink(missing_ok=True)
                raise
    return report
