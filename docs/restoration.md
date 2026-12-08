# Restoration benchmark

Use an authorized known-reference recording. The harness prepares the first 30 seconds or less
as stereo or mono float WAV at 48 kHz, then encodes MP3, AAC and Opus at 64 and 128 kbps by
default. FFmpeg needs the LAME and libopus encoders. Prepare has no Python dependencies.
Install NumPy in a separate environment for analysis. NumPy 1.26.4 was used for this run.

```sh
python -m audiophile.benchmark prepare reference.flac benchmark
python -m pip install 'numpy>=1.26,<3'
python -m audiophile.benchmark compare benchmark/reference.wav benchmark/aac-64k.m4a
python -m audiophile.benchmark compare benchmark/reference.wav benchmark/aac-64k.m4a candidate.wav
```

FFmpeg decodes the container's priming and padding information. For AAC in MP4, the comparator
also trims up to one padded frame using the stream duration when it maps to an integer sample
count. The decoded baseline must have the same rate, channels and length as the reference.
If the candidate has a known alignment offset, pass a signed `--candidate-delay` in frames.
Positive values mean the candidate is delayed. Both signals are compared against the same
reference interval. Record any resampling or trimming outside the harness with the results.

Metrics include per-channel signal-to-noise ratio (SNR), log-spectral distance using 1024-sample Hann
windows, RMS and sample peak, samples exceeding full scale, and stereo correlation. SNR is null
if the reference or error power is zero. These diagnostics are sensitive to alignment and level.
Sample peak is measured at the stored sample positions. Perceptual and true-peak measurements,
blinded listening, and longer recordings are still needed.

## Upstream review

- Apollo code at `e84bcacc59d5455f05d86a5c97dd4aeb3c14dbb6` declares CC BY-SA 4.0.
  Its official model card separately declares CC BY-SA 4.0. The downloaded 66,541,845-byte
  `pytorch_model.bin` matched the Hugging Face LFS SHA-256
  `99d9af7f1ff20e63c393035513a655392818d66b4d7fc23d658175c1f15e8d76`.
  Apollo's inference requires 44.1 kHz. [Code and licence](https://github.com/JusperLee/Apollo/tree/e84bcacc59d5455f05d86a5c97dd4aeb3c14dbb6) · [Checkpoint revision](https://huggingface.co/JusperLee/Apollo/tree/c68bd80fdd9c0d93d2f4a833cb154624f660a561)
- North Star code at `8c51e27b9f27964294eb1beadfd7e7988d216aa4` declares Apache-2.0.
  The project describes a distributable checkpoint as in preparation and its release list
  was empty when checked. No inference run was possible with published weights. [Upstream](https://github.com/Lercas/north-star/tree/8c51e27b9f27964294eb1beadfd7e7988d216aa4)
- FFmpeg's upstream legal page describes the LGPL base and GPL build options. The tested
  system binary was built with `--enable-gpl` and is installed separately. The optional
  yt-dlp Python package declares the Unlicense upstream. [FFmpeg licensing](https://ffmpeg.org/legal.html) · [yt-dlp licence](https://github.com/yt-dlp/yt-dlp/blob/master/LICENSE)

Apollo was tested outside Audiophile using PyTorch and torchaudio 2.11.0+cpu, NumPy 1.26.4,
soundfile 0.14.0, huggingface-hub 1.27.0, and OmegaConf 2.3.0. The first run failed under
PyTorch's restricted loader because the official checkpoint contains OmegaConf metadata.
The smoke run used `TORCH_FORCE_WEIGHTS_ONLY_LOAD=1` and a scoped `torch.serialization.safe_globals`
allowlist for the verified checkpoint containing `DictConfig`, `ListConfig`, `ContainerMetadata`,
`Metadata`, `AnyNode`, `TorchVersion`, `typing.Any`, `collections.defaultdict`, `list`, `dict` and
`int`. No loader or checkpoint is bundled with Audiophile.

## Results on 8 December 2026

Linux x86-64 on an AMD EPYC 9V74 host, Python 3.12.14 and FFmpeg 7.1.5. Apollo ran with two OpenMP
and MKL threads. The source inputs were a generated two-second stereo fixture with independent
low and high tones per channel and a two-second excerpt beginning at 30 s from Alexi Action's
*I Am Robot*. The original 37.755646 s music file was 44.1 kHz stereo 24-bit FLAC. Its full
ALAC export matched decoded PCM SHA-256
`7e6d0428b75afb06073950cc5c8bb4d3806fca7dd8213cf030abf14ada991b89` and retained the title and
artist tags. No media is committed. [Alexi Action, I Am Robot, CC BY 3.0](https://commons.wikimedia.org/wiki/File:Alexi_Action_-_I_Am_Robot_(dark_synthwave).flac)

The 48 kHz diagnostic suite generated and decoded all six codec/bitrate pairs successfully after
accounting for AAC padding. For the Apollo runs, MP3 was encoded at 44.1 kHz. AAC and Opus were
encoded at 48 kHz, decoded, resampled to 44.1 kHz, and trimmed to the reference's 88,200 frames.
Apollo and each compressed baseline received the same decoded inputs. Results below use zero
offset.

| Reference | Codec (64 kbps) | Baseline SNR (L / R dB) | Apollo SNR (L / R dB) | Baseline spectral distance (L / R dB) | Apollo spectral distance (L / R dB) |
| --- | --- | --- | --- | --- | --- |
| Synthetic | MP3 | 10.55 / 19.07 | 9.86 / 0.76 | 32.43 / 25.24 | 36.71 / 38.24 |
| Synthetic | AAC | 9.59 / 13.57 | 8.33 / 0.46 | 15.01 / 24.16 | 53.43 / 38.58 |
| Synthetic | Opus | 33.63 / 32.95 | 13.91 / 0.61 | 27.14 / 32.59 | 48.61 / 44.37 |
| Music excerpt | MP3 | 21.00 / 20.90 | 5.44 / 5.82 | 28.66 / 27.35 | 25.79 / 25.14 |
| Music excerpt | AAC | 14.41 / 15.07 | 4.95 / 5.50 | 22.11 / 19.12 | 21.15 / 20.70 |
| Music excerpt | Opus | 18.79 / 18.37 | 5.91 / 6.26 | 17.56 / 18.28 | 22.74 / 22.80 |

A separate per-channel cross-correlation check within ±100 ms found zero lag on the music
excerpt except for a one-sample peak offset in the right channel of the Apollo MP3 output.
Apollo took 12.0–17.3 s per two-second input and peaked at about 1.4–1.5 GiB process RSS.
On the music excerpt, samples over full scale rose from 0 to 5 for MP3, from 5 to 6 for AAC,
and from 26 to 111 for Opus. The numbers describe floating-point samples above 0 dBFS.
Apollo reduced some spectral distances but raised sample error on both channels in every run.
These two excerpts do not establish perceptual quality or generalization. Keep Apollo outside the
application pending wider, level-matched listening and measurements. North Star still needs a
distributable checkpoint. Optional restoration and the GUI remain open milestones.
