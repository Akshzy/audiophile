# Audiophile
Local-first audio acquisition and preservation prototype. Requires Python 3.10+ and FFmpeg/FFprobe on PATH (with LAME support).

```sh
python -m pip install -r requirements.txt
python -m audiophile acquire 'https://www.youtube.com/watch?v=YOUR_ID' downloads/track --authorized
python -m audiophile inspect input.webm
python -m audiophile convert input.webm output.flac --format flac
python -m audiophile convert input.webm output.mp3 --format mp3
python -m unittest discover -s tests -v
```

Use acquisition only for recordings you are authorized to download, in accordance with source terms. The acquisition directory must be new. Keep the downloaded original. Original mode remuxes into a compatible container and checks decoded PCM equality. FLAC/ALAC conversion reports PCM equality rather than claiming restoration; compressed input does not become a genuine lossless master. MP3 export introduces lossy encoding. The current prototype does not implement AI restoration, artwork, GUI, or device synchronization. Live YouTube acquisition is not validated. Dependency versions and licensing need review before distribution.
