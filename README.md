<div align="center">

# Audiophile

**Keep the original.**

Inspect, preserve, and convert audio with a local command-line tool.
Your audio stays on your computer while you inspect or convert it.

[Project site](https://audiophile-lime-five.vercel.app/) · [Download the CLI](https://audiophile-lime-five.vercel.app/audiophile.zip) · [Restoration research](docs/restoration.md)

</div>

---

## Quick start

Install **Python 3.11+**, **FFmpeg**, and **FFprobe**, then make sure they are on your PATH. For MP3 export, use an FFmpeg build with **libmp3lame**. Unzip the download or clone the repository, then run these commands from the project folder.

```sh
# Inspect codec, sample rate, channels, duration, and tags
python -m audiophile inspect input.wav

# Save a byte-for-byte copy
python -m audiophile convert input.wav archive/input.wav --format original

# Export the first audio stream to FLAC
python -m audiophile convert input.wav listening/input.flac --format flac
```

## Choose an export format

| Format | Output | What it preserves |
| --- | --- | --- |
| `original` | Same extension as the input | Every byte, including artwork, metadata, and additional streams |
| `remux` | Compatible container chosen by the output extension | Copies the first audio stream and requires exact decoded PCM |
| `flac` · `alac` | `.flac` · `.m4a` | Requires exact decoded PCM from the first audio stream by default |
| `mp3` · `mp3-v0` | `.mp3` | Encodes with LAME at 320 kbps or V0 variable bitrate |
| `aac` | `.m4a` | Encodes with AAC at 256 kbps |

All exports reject changes to the sample rate or channel count. Converted files carry container tags where supported by FFmpeg. Use `--allow-quantization` with FLAC or ALAC if you accept reduced sample precision. Converting a lossy source to FLAC or ALAC cannot recover information lost during the original encoding.

Each conversion prints a JSON report with source and output properties, SHA-256 digests for the files and decoded PCM, and any measured PCM change. Save that report by redirecting standard output to a file. Existing destinations are protected against overwrite. Publishing an export requires a filesystem that supports hard links.

## Acquire audio

Audiophile accepts direct HTTPS URLs that end in an audio file extension and supports a YouTube adapter through optional `yt-dlp`. Only acquire media when you have permission and the source terms allow it.

```sh
# Optional dependency for YouTube
python -m pip install -r requirements.txt
python -m audiophile acquire 'https://youtu.be/VIDEO_ID' downloads/track --authorized
```

Choose a new destination directory. The CLI shows download and verification progress and decodes the first audio stream before publishing the original file. Press <kbd>Ctrl</kbd>+<kbd>C</kbd> to cancel.

The accompanying `provenance.json` records the source host, adapter, timestamp, audio properties, and file and PCM hashes. It includes the public video ID for YouTube and omits direct URL paths and queries because they can contain credentials. An abrupt termination during publication can leave the manifest without its audio file.

## Verification and research

| Area | Verified result |
| --- | --- |
| Lossless export | Generated 24-bit stereo fixtures matched decoded PCM after remux, FLAC, and ALAC. A full music FLAC also matched after ALAC export and retained its title and artist tags. |
| Original copy | Concurrent exports left one byte-identical result. A live direct HTTPS Vorbis download and its original copy also shared the same file hash. |
| YouTube | The failure path cleaned up its destination after the proxy returned HTTP 403. Successful live acquisition remains unverified. |
| Restoration | Apollo ran on CPU in a separate benchmark. Its outputs increased sample error on both channels in all six comparisons, and the CLI has no restoration mode. [Benchmark notes](docs/restoration.md) |

The lab tests do not establish listening quality or hardware playback compatibility. macOS and Windows validation and artwork transfer during conversion remain pending.

Run the suite locally from the project folder. Install NumPy separately to include the optional benchmark test.

```sh
python -m unittest discover -s tests -v
```

Direct HTTPS smoke test used [Example.ogg from Wikimedia Commons](https://commons.wikimedia.org/wiki/File:Example.ogg).

The lossless music test used [Alexi Action, I Am Robot](https://commons.wikimedia.org/wiki/File:Alexi_Action_-_I_Am_Robot_(dark_synthwave).flac).
