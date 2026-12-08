# Audiophile

Audiophile preserves and converts local audio. Use Python 3.11 or later and put FFmpeg and FFprobe on PATH. The MP3 encoder requires an FFmpeg build with libmp3lame.

```sh
python -m audiophile inspect input.wav
python -m audiophile convert input.wav archive/input.wav --format original
python -m audiophile convert input.wav listening/input.flac --format flac
python -m unittest discover -s tests -v
```

- `original` preserves the complete input byte for byte, including its metadata and other streams. Keep the input extension.
- `remux` copies the first audio stream to the container selected by the destination extension. Container compatibility and decoded PCM equality are required.
- `flac` and `alac` export the first audio stream and require exact decoded PCM equality. A source that cannot be represented exactly is rejected. Converting a lossy input to either format preserves its decoded samples without recovering information lost in the source.
- `mp3` uses LAME at 320 kbps. `aac` uses AAC at 256 kbps in M4A. Both add lossy encoding. All conversions reject a changed sample rate or channel count.
- Converted outputs carry container tags where supported by FFmpeg. Artwork and additional streams are preserved in original copies.

Each conversion prints JSON containing SHA-256 digests of the files and decoded PCM. Destination publication uses a same-filesystem hard link, so a filesystem supporting hard links is required. Existing paths are left untouched. Generated fixture results do not establish device compatibility or subjective audio quality.

## Acquisition

```sh
python -m pip install -r requirements.txt  # YouTube only
python -m audiophile acquire 'https://youtu.be/VIDEO_ID' downloads/track --authorized
```

The same command accepts a direct HTTPS audio URL with an audio file extension.
Only acquire media where both your rights and the source terms permit the download.
Use a new destination directory. The CLI stages the download, fully decodes its first
audio stream for verification, and publishes the original downloaded file. Progress
reports the download and verification stages. Ctrl+C cancels the command.

## Engineering verification

The imported prototype passed all three original tests in 1.669 s. The first milestone passed six tests in 4.233 s on Linux with Python 3.12.14 and FFmpeg/FFprobe 7.1.5. Generated dual-tone 48 kHz stereo 24-bit input matched its decoded PCM after remux, FLAC and ALAC export. AAC differed as expected. Tests rejected float-to-FLAC quantization and confirmed that concurrent original exports leave a single byte-identical result. CI is configured for three Python versions on Ubuntu. macOS, Windows, hardware playback and listening quality remain untested.


The acquisition milestone used yt-dlp 2026.12.06. The direct HTTPS smoke test downloaded
[Example.ogg from Wikimedia Commons](https://commons.wikimedia.org/wiki/File:Example.ogg)
(CC BY-SA 3.0). FFprobe reported Vorbis, 44.1 kHz stereo and 6.104036 s. A separate
original export had the same file SHA-256
`f57b56d8aae4c847cf01224fb45293610d801cfdac43d932b5eeab1cd318182a`.
The YouTube negative smoke test reached yt-dlp, which received HTTP 403 from the
proxy before extraction. It left no destination directory. Successful live YouTube
acquisition remains unverified.

Each acquisition writes `provenance.json` with the adapter, source host, timestamp,
file and decoded PCM hashes, and measured audio properties. For YouTube it also
records the public video ID. Direct URL paths and queries are omitted because
they can contain credentials. The file and manifest are published as individually
complete files. An abrupt termination during publication can leave a manifest
without its audio file.

For portable players, select `mp3` for constant 320 kbps, `mp3-v0` for LAME V0,
or `alac` for verified PCM-preserving M4A. For FLAC or ALAC, use
`--allow-quantization` only if you accept reduced sample precision. The JSON
report includes source and output properties and marks measured PCM changes.
Redirect the CLI's JSON to a file to keep it with a conversion. Device testing
and artwork transfer for converted files remain pending.

## Restoration research

The benchmark is offline and separate from the conversion and acquisition commands.
It creates MP3, AAC and Opus test inputs from an authorized reference and can compare
their decoded signals with an external model's output. See [the benchmark notes](docs/restoration.md)
for the protocol, model provenance and measured results.
