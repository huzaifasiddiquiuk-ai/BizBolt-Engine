# Installation and CLI

The local renderer targets CPython 3.10 through 3.14, with a Linux CI matrix.
Use FFmpeg and FFprobe on your PATH, with libx264 for encoding and libass with
font shaping for captions. macOS and Windows can use the same Python API and CLI
when these programs and fonts are available.

- Ubuntu or Debian. `sudo apt install ffmpeg fonts-noto-core`
- macOS with Homebrew. `brew install ffmpeg` and install the fonts for your script.
- Windows. Install a full FFmpeg build with libx264 and libass, add its `bin`
  directory to PATH, and install the appropriate fonts.

Check your build with `ffmpeg -encoders`, `ffmpeg -filters`, and `ffprobe -version`.

```bash
python -m venv .venv
source .venv/bin/activate
python -m pip install .
bizbolt-short --help
```

In PowerShell, activate with `.\.venv\Scripts\Activate.ps1`. Install from a source
checkout or a locally built wheel. See [Contributing](../CONTRIBUTING.md) for
distribution checks.

| Extra | Purpose |
|---|---|
| `.[tts]` | Edge TTS for script-only CLI runs. Requires internet access. |
| `.[whisper]` | Word timings from speech. Downloads model weights on first use unless cached. |
| `.[cloud]` | Drive and YouTube connection plus a local pipeline lock. |
| `.[oauth]` | Desktop OAuth authorization helper for cloud setup. |
| `.[dev]` | Test, lint, build, and package validation tools. |

For CPU-only Whisper on Linux, install a CPU PyTorch build before installing the
extra. Python and platform coverage for Whisper depends on its upstream packages.
The cloud workflow uses Python 3.12. [PyTorch installation](https://pytorch.org/get-started/locally/)

```bash
python -m pip install torch --index-url https://download.pytorch.org/whl/cpu
python -m pip install ".[whisper]"
```

| CLI option | Behavior |
|---|---|
| `--images DIR` | Required. Regular JPG, JPEG, PNG, or WebP files in filename order. |
| `--voice FILE` | Recorded narration. WAV, MP3, AAC, FLAC, and common M4A/MP4 or Ogg files are supported. |
| `--script FILE` | UTF-8 narration text. Used for TTS when voice is absent, and for estimated captions in script mode. |
| `--captions script\|whisper\|none` | Defaults to script mode when a script is supplied, Whisper otherwise. |
| `--tts-voice NAME` | Edge voice used in script-only runs. |
| `--whisper-model NAME` | Defaults to `small` for the local CLI. |
| `--language CODE` | Whisper language code. Defaults to `en`. Use `auto` for detection. |
| `--music FILE` | Optional background track, looped and mixed at 10% input gain. |
| `--config FILE` | JSON configuration including resolution, CPU limits, and caption style. |
| `--log-format text\|json` | Progress and application errors on stderr. |
| `-o FILE` | Destination MP4. Defaults to `short.mp4`. |

A lower `height` such as 640 and a faster x264 preset are useful on smaller
machines. [Example configuration](../examples/render.json) · [Configuration reference](API.md)
