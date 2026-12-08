<div align="center">

<a href="https://audiophile-lime-five.vercel.app/"><img src="assets/audiophile-disc.svg" alt="Audiophile vinyl record logo" width="96" height="96"></a>

# Audiophile

### Keep the original.

A local command-line tool for inspecting, preserving, and converting audio.

**[Live on Vercel](https://audiophile-lime-five.vercel.app/)** · [Download Audiophile](https://audiophile-lime-five.vercel.app/audiophile.zip) · [Benchmarks](docs/restoration.md)

</div>

---

## Quick start

Install **Python 3.11+**, **FFmpeg**, and **FFprobe**. Make sure they’re on your PATH, then open a terminal in the extracted download or cloned repository.

```sh
python -m audiophile inspect input.wav
python -m audiophile convert input.wav archive/input.wav --format original
python -m audiophile convert input.wav listening/input.flac --format flac
```

The first command shows what’s in the file. The second makes a byte-identical archive copy. The third exports the audio to FLAC and checks that the decoded samples match. Inspection and conversion run entirely on your computer.

## Pick a format

| I want to… | Use | What happens |
| :--- | :--- | :--- |
| Archive the whole file | `original` | Keeps every byte, including tags, artwork, and additional streams. Keep the source extension. |
| Move the audio to another container | `remux` | Copies the first audio stream and verifies decoded samples. The output extension must name a compatible container. |
| Keep the decoded samples | `flac` or `alac` | Exports the first audio stream to FLAC or M4A. Requires an exact match by default. |
| Export an MP3 | `mp3` or `mp3-v0` | Adds lossy encoding with LAME at 320 kbps or V0 variable bitrate. Requires FFmpeg with libmp3lame. |
| Export AAC | `aac` | Adds lossy encoding at 256 kbps in M4A. |

<details>
<summary>Export checks and reports</summary>

Conversions reject changes to sample rate or channel count and protect existing destinations from overwrite. The output filesystem must support hard links. Container tags carry over where FFmpeg supports them.

Pass `--allow-quantization` with FLAC or ALAC if you accept reduced sample precision. A lossless export cannot recover information lost in earlier encoding.

Each conversion prints a JSON report with source and output properties, file and decoded PCM SHA-256 hashes, and any measured PCM change. Redirect standard output to a file to keep the report.

</details>

## Acquire audio

Use a direct HTTPS audio URL or install the optional YouTube adapter. Only download media you have permission to acquire and that the source terms allow.

```sh
python -m pip install -r requirements.txt
python -m audiophile acquire 'https://youtu.be/VIDEO_ID' downloads/track --authorized
```

Choose a new destination directory. For a direct HTTPS URL with an audio file extension, use the same command with the direct URL and skip the dependency install. Audiophile reports progress and decodes the first audio stream before saving the original download. Press **Ctrl+C** to cancel.

<details>
<summary>What the provenance file records</summary>

`provenance.json` records the source host, adapter, timestamp, audio properties, file and PCM hashes, and the public video ID for YouTube. Direct URL paths and queries are omitted because they can contain credentials. An abrupt termination during publication can leave the manifest without its audio file.

</details>

## Tested so far

- **Preservation.** Generated 24-bit stereo files matched decoded PCM after remux, FLAC, and ALAC. A complete music FLAC also matched after ALAC export and kept its title and artist tags. Concurrent original exports left a single byte-identical copy. [Music test source](https://commons.wikimedia.org/wiki/File:Alexi_Action_-_I_Am_Robot_(dark_synthwave).flac)
- **Acquisition.** A live HTTPS Vorbis download and its original copy shared the same file hash. The YouTube attempt cleaned up after a proxy HTTP 403. Successful live YouTube acquisition remains unverified. [HTTPS test source](https://commons.wikimedia.org/wiki/File:Example.ogg)
- **Restoration.** Apollo ran on CPU outside Audiophile and increased sample error in all six comparisons. The CLI has no restoration mode. [Benchmark notes](docs/restoration.md)

macOS, Windows, physical player compatibility, listening quality, and artwork transfer during conversion remain unverified.

<details>
<summary>Run the tests</summary>

Install NumPy separately to include the optional benchmark test.

```sh
python -m unittest discover -s tests -v
```

</details>

## Convert MP4 to MP3 on the web

On the [Vercel page](https://audiophile-lime-five.vercel.app/), choose an MP4, select **Convert to MP3**, then download the result. The browser decodes the file and encodes a 320 kbps MP3 at 48 kHz without uploading the video. The converter accepts mono and stereo files up to 100 MiB and 10 minutes when the browser supports the input audio codec. It uses [LAME.js 1.2.7](https://github.com/shijinyu/lamejs) under LGPL-3.0.

## Paste an audio link

The [Vercel page](https://audiophile-lime-five.vercel.app/) converts supported direct HTTPS media links to MP3 when the media host allows cross-origin browser requests. YouTube links open an embedded external converter after submission. Audiophile shares only the video ID from the URL with dlsrv.online. The provider handles downloads inside the widget and may limit availability. Use either path only for media you have permission to download.

To use the separate local downloader, make sure Node.js 22+ or Deno 2.3+ is on your PATH and run these commands from an extracted Audiophile download or Git checkout.

```sh
python -m pip install -r requirements.txt
python -m audiophile.web
```

Open [the local app](http://127.0.0.1:8765/) and leave its terminal running. It saves the audio and provenance file under `downloads/`. File conversion is available through the CLI.

## Compare Clarity EQ in the browser

In **Enhance audio** on the [Vercel page](https://audiophile-lime-five.vercel.app/), select a mono or stereo audio file or MP4 and choose **Apply Clarity EQ**. For YouTube, save the file from the embedded converter first. Audio processing runs in the browser. The original file is untouched.

Clarity EQ is a 1.5 dB peaking filter at 3 kHz (Q 0.7). The browser decodes at 48 kHz. Both previews are attenuated to a shared RMS level as needed, with a −1 dBFS sample-peak ceiling. The separate 24-bit PCM WAV download matches the enhanced preview without another MP3 encode. The measurements do not establish true peak or perceptual quality. The EQ changes tone and cannot restore information lost to compression.

In Chromium, a one-second stereo test fixture produced a 24-bit stereo WAV at 48 kHz. The previews played and their RMS levels matched within 0.01 dB. The enhanced file measured −1.0 dBFS sample peak, and its 3 kHz tone gained 1.44 dB relative to 440 Hz.

## Build a music batch for a portable player

In **Batch tracks** on the [Vercel page](https://audiophile-lime-five.vercel.app/#batch), paste up to 20 individual track URLs, one per line. Direct media links must allow cross-origin browser requests. The browser encodes those tracks to separate 320 kbps MP3s at 48 kHz and packages completed files in one ZIP. A failed link leaves the other results available. The ZIP is limited to 100 MiB of MP3 files.

YouTube video links form a queue. Open each track in the embedded converter and use the provider’s download control. The queue survives returning to Audiophile in the same tab. Download individual YouTube MP3s separately from the ZIP. Unzip the direct-link tracks, then import the MP3s into your player's sync software. Device compatibility has not been tested.

### Find tracks by title and artist

Open **Find downloadable tracks by title and artist** in [Batch tracks](https://audiophile-lime-five.vercel.app/#batch). Enter one title and artist per line, select the recording you want from each set of matches, and add the selected links to your batch. Audiophile uses Wikimedia Commons and shows the listed source and licence for each result. It includes credits for selected catalog tracks in `sources.txt` inside the ZIP.

The catalog covers openly licensed or public-domain recordings listed on Commons. Search sends the titles to Wikimedia Commons and can return no match. Confirm the recording before downloading it and follow its licence terms. The YouTube queue is still a separate workflow.
