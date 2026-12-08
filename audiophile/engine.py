import hashlib
import json
import os
import shutil
import subprocess
import tempfile
from pathlib import Path
from urllib.parse import urlparse


FORMATS = {
    "original": (None, ()),
    "remux": (None, ("-c:a", "copy")),
    "flac": (".flac", ("-c:a", "flac", "-sample_fmt", "s32")),
    "alac": (".m4a", ("-c:a", "alac", "-sample_fmt", "s32p")),
    "mp3": (".mp3", ("-c:a", "libmp3lame", "-b:a", "320k")),
    "aac": (".m4a", ("-c:a", "aac", "-b:a", "256k")),
}


def run(*args, timeout=600):
    try:
        return subprocess.run(args, check=True, capture_output=True, timeout=timeout).stdout
    except FileNotFoundError as exc:
        raise RuntimeError(f"Install {args[0]} and add it to PATH.") from exc
    except subprocess.TimeoutExpired as exc:
        raise RuntimeError(f"{args[0]} timed out after {timeout} seconds.") from exc
    except subprocess.CalledProcessError as exc:
        detail = exc.stderr.decode(errors="replace").strip()
        raise RuntimeError(f"{args[0]} failed: {detail or exc.returncode}") from exc


def local_file(path):
    path = Path(path).resolve(strict=True)
    if not path.is_file():
        raise ValueError(f"Expected a local regular file: {path}")
    return path


def inspect(path):
    path = local_file(path)
    data = json.loads(run(
        "ffprobe", "-v", "error", "-protocol_whitelist", "file",
        "-select_streams", "a:0", "-show_streams", "-show_format",
        "-of", "json", str(path), timeout=30,
    ))
    if not data.get("streams"):
        raise ValueError("No audio stream found.")
    stream = data["streams"][0]
    container = data["format"]
    return {
        **stream,
        "container": container["format_name"],
        "container_duration": container.get("duration"),
        "container_bit_rate": container.get("bit_rate"),
        "container_tags": container.get("tags", {}),
    }


def pcm_hash(path):
    # Float64 represents all signed 32-bit PCM values exactly and preserves
    # differences that conversion to signed integer could hide on float sources.
    return run(
        "ffmpeg", "-nostdin", "-v", "error", "-xerror",
        "-protocol_whitelist", "file", "-i", str(local_file(path)),
        "-map", "0:a:0", "-c:a", "pcm_f64le", "-f", "hash", "-hash", "sha256", "-",
    ).decode().strip().split("=", 1)[1]


def file_hash(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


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
    source, destination = local_file(source), Path(destination).absolute()
    if os.path.lexists(destination):
        raise FileExistsError(destination)
    if mode not in FORMATS:
        raise ValueError(f"Unsupported output format: {mode}")
    extension, encoder = FORMATS[mode]
    if mode == "original":
        extension = source.suffix.lower()
    if extension is not None and destination.suffix.lower() != extension:
        raise ValueError(f"Expected output extension {extension!r} for {mode}.")

    destination.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=destination.parent) as tmp:
        output = Path(tmp) / destination.name
        # Probe and encode from a single snapshot, without modifying the input.
        snapshot = Path(tmp) / f"snapshot{source.suffix}"
        if snapshot == output:
            snapshot = Path(tmp) / "input" / source.name
            snapshot.parent.mkdir()
        shutil.copyfile(source, snapshot)
        original = inspect(snapshot)
        source_digest = file_hash(snapshot)
        before = pcm_hash(snapshot)
        if mode == "original":
            output = snapshot
            result, after = original, before
        else:
            run(
                "ffmpeg", "-nostdin", "-v", "error", "-xerror",
                "-protocol_whitelist", "file", "-i", str(snapshot),
                "-map", "0:a:0", "-map_metadata", "0", *encoder, str(output),
            )
            result, after = inspect(output), pcm_hash(output)

        for field in ("sample_rate", "channels"):
            if original[field] != result[field]:
                raise RuntimeError(f"Export would change {field}. Choose another format.")
        pcm_equal = before == after
        if mode in {"remux", "flac", "alac"} and not pcm_equal:
            raise RuntimeError(
                "Export changes decoded PCM. Choose original to preserve the input."
            )

        report = {
            "format": mode,
            "source_codec": original["codec_name"],
            "output_codec": result["codec_name"],
            "sample_rate": result["sample_rate"],
            "channels": result["channels"],
            "source_sha256": source_digest,
            "output_sha256": file_hash(output) if mode != "original" else source_digest,
            "source_pcm_sha256": before,
            "output_pcm_sha256": after,
            "decoded_pcm_equal": pcm_equal,
            "additional_lossy_encoding": mode in {"mp3", "aac"},
            "source_lossless_not_established": True,
            "enhancement_applied": False,
        }
        # The same-filesystem link publishes the complete file exclusively.
        with output.open("rb+") as stream:
            os.fsync(stream.fileno())
        os.link(output, destination)
    return report
