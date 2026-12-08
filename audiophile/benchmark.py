"""Offline diagnostic benchmark for aligned reference, codec and model outputs."""

import argparse
import json
import math
from fractions import Fraction
from pathlib import Path
import tempfile

from .engine import LOCAL_INPUT, file_hash, inspect, local_file, run


CODECS = {
    "mp3": ("libmp3lame", "mp3"),
    "aac": ("aac", "m4a"),
    "opus": ("libopus", "opus"),
}
MAX_SECONDS = 30


def prepare(reference, directory, bitrates):
    source = local_file(reference)
    destination = Path(directory).absolute()
    if destination.exists():
        raise FileExistsError(destination)
    destination.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=destination.parent) as tmp:
        staged = Path(tmp) / "benchmark"
        staged.mkdir()
        # A short, fixed-rate reference ensures all three encoders use the same
        # input geometry. Float WAV stores the actual reference used for testing.
        baseline = staged / "reference.wav"
        run(
            "ffmpeg", "-nostdin", "-v", "error", "-xerror", *LOCAL_INPUT, "-i",
            str(source), "-map", "0:a:0", "-ar", "48000", "-t", str(MAX_SECONDS),
            "-c:a", "pcm_f32le", str(baseline),
        )
        audio = inspect(baseline)
        if audio["channels"] not in (1, 2):
            raise ValueError("Benchmark input must have one or two channels.")
        manifest = {
            "input_sha256": file_hash(source),
            "reference_sha256": file_hash(baseline),
            "sample_rate": 48000,
            "channels": audio["channels"],
            "degradations": [],
        }
        for name, (encoder, extension) in CODECS.items():
            for bitrate in sorted(set(bitrates)):
                output = staged / f"{name}-{bitrate}k.{extension}"
                run(
                    "ffmpeg", "-nostdin", "-v", "error", "-xerror", "-i", str(baseline),
                    "-c:a", encoder, "-b:a", f"{bitrate}k", str(output),
                )
                manifest["degradations"].append({
                    "file": output.name,
                    "codec": name,
                    "target_kbps": bitrate,
                    "sha256": file_hash(output),
                })
        (staged / "benchmark.json").write_text(json.dumps(manifest, indent=2) + "\n")
        # A populated destination is never replaced. Require exclusive directory
        # creation first so concurrent benchmark jobs cannot remove each other's work.
        destination.mkdir()
        published = []
        try:
            for item in staged.iterdir():
                target = destination / item.name
                item.rename(target)
                published.append(target)
        except BaseException:
            for item in published:
                item.unlink()
            destination.rmdir()
            raise
    return manifest


def decode(path, np):
    source = local_file(path)
    probe = inspect(source)
    channels = probe["channels"]
    rate = int(probe["sample_rate"])
    if channels not in (1, 2) or not 8000 <= rate <= 192000:
        raise ValueError("Benchmark requires mono or stereo between 8 and 192 kHz.")
    raw = run(
        "ffmpeg", "-nostdin", "-v", "error", "-xerror", *LOCAL_INPUT, "-i", str(source),
        "-map", "0:a:0", "-t", str(MAX_SECONDS + 1), "-c:a", "pcm_f32le", "-f", "f32le", "-",
    )
    samples = np.frombuffer(raw, dtype="<f4").reshape(-1, channels).astype(np.float64)
    if not 0 < len(samples) <= rate * MAX_SECONDS or not np.isfinite(samples).all():
        raise ValueError("Benchmark requires finite audio of at most 30 seconds.")
    # AAC in MP4 can decode a final complete codec frame even when the stream
    # duration specifies fewer samples. Honor that duration only for AAC/MP4.
    if (probe["codec_name"] == "aac" and "mp4" in probe["container"].split(",")
            and isinstance(probe.get("duration_ts"), int)):
        frames = probe["duration_ts"] * Fraction(probe["time_base"]) * rate
        if frames.denominator == 1 and 0 <= len(samples) - frames < 1024:
            samples = samples[:int(frames)]
    return samples, rate


def measure(reference, signal, np):
    error = reference - signal
    reference_power = np.mean(reference**2, axis=0)
    error_power = np.mean(error**2, axis=0)
    snr = [
        10 * math.log10(float(power / noise)) if power > 0 and noise > 0 else None
        for power, noise in zip(reference_power, error_power)
    ]
    peak = float(np.max(np.abs(signal)))
    spectral_distance = None
    window_size = 1024
    frames = len(signal) // window_size
    if frames:
        window = np.hanning(window_size)[None, :, None]
        spectra = [
            np.abs(np.fft.rfft(data[:frames * window_size].reshape(
                frames, window_size, signal.shape[1],
            ) * window, axis=1))
            for data in (reference, signal)
        ]
        difference_db = 20 * (np.log10(np.maximum(spectra[0], 1e-8))
                              - np.log10(np.maximum(spectra[1], 1e-8)))
        spectral_distance = np.mean(np.sqrt(np.mean(difference_db**2, axis=1)), axis=0).tolist()
    stereo_correlation = None
    if signal.shape[1] == 2 and np.all(np.std(signal, axis=0) > 0):
        stereo_correlation = float(np.corrcoef(signal.T)[0, 1])
    return {
        "sample_peak_dbfs": 20 * math.log10(peak) if peak else None,
        "samples_above_full_scale": int(np.count_nonzero(np.abs(signal) > 1)),
        "rms_by_channel": np.sqrt(np.mean(signal**2, axis=0)).tolist(),
        "error_rms_by_channel": np.sqrt(error_power).tolist(),
        "snr_db_by_channel": snr,
        "log_spectral_distance_db_by_channel": spectral_distance,
        "stereo_correlation": stereo_correlation,
    }


def compare(reference, baseline, candidate=None, *, candidate_delay=0):
    try:
        import numpy as np
    except ImportError as exc:
        raise RuntimeError("Install NumPy in a separate environment for benchmarking.") from exc

    ref, rate = decode(reference, np)
    compressed, compressed_rate = decode(baseline, np)
    if rate != compressed_rate or ref.shape != compressed.shape:
        raise ValueError("Decoded baseline must match the reference rate, length and channels.")
    if candidate is None:
        return {"sample_rate": rate, "frames_compared": len(ref), "baseline": measure(ref, compressed, np)}
    output, output_rate = decode(candidate, np)
    if output_rate != rate or output.shape[1] != ref.shape[1]:
        raise ValueError("Candidate rate and channels must match the reference.")
    start = max(0, -candidate_delay)
    stop = min(len(ref), len(output) - candidate_delay)
    max_delta = rate // 10
    if (abs(candidate_delay) > max_delta or abs(len(output) - len(ref)) > max_delta
            or stop - start < len(ref) - max_delta or stop <= start):
        raise ValueError("Candidate timing differs by more than the permitted 100 ms.")
    output = output[start + candidate_delay:stop + candidate_delay]
    return {
        "sample_rate": rate,
        "frames_compared": stop - start,
        "candidate_delay_frames": candidate_delay,
        "baseline": measure(ref[start:stop], compressed[start:stop], np),
        "candidate": measure(ref[start:stop], output, np),
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    setup = commands.add_parser("prepare")
    setup.add_argument("reference")
    setup.add_argument("directory")
    setup.add_argument("--bitrates", nargs="+", type=int, choices=range(16, 257), default=[64, 128],
                       metavar="KBPS")
    evaluation = commands.add_parser("compare")
    evaluation.add_argument("reference")
    evaluation.add_argument("baseline")
    evaluation.add_argument("candidate", nargs="?")
    evaluation.add_argument("--candidate-delay", type=int, default=0, metavar="FRAMES")
    args = parser.parse_args()
    try:
        if args.command == "prepare":
            result = prepare(args.reference, args.directory, args.bitrates)
        else:
            result = compare(args.reference, args.baseline, args.candidate,
                             candidate_delay=args.candidate_delay)
    except (OSError, RuntimeError, ValueError) as exc:
        parser.exit(1, f"Error: {exc}\n")
    print(json.dumps(result, indent=2, allow_nan=False))


if __name__ == "__main__":
    main()
