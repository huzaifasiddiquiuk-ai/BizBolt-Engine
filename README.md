# BizBolt Engine

[![Tests](https://github.com/huzaifasiddiquiuk-ai/BizBolt-Engine/actions/workflows/tests.yml/badge.svg)](https://github.com/huzaifasiddiquiuk-ai/BizBolt-Engine/actions/workflows/tests.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)

BizBolt Engine turns a sequence of images and recorded narration into a
captioned 9:16 MP4. The Python API and `bizbolt-short` CLI render on the CPU using
FFmpeg. An optional n8n and GitHub Actions pipeline generates assets, stages them in
Google Drive, and uploads the rendered video to YouTube.

<p align="center">
  <img src="docs/assets/demo.gif" width="270" alt="BizBolt sample video with word-timed captions">
</p>

<p align="center"><sub>Rendered with <code>bizbolt-short</code> using the sample artwork and script in <a href="examples">examples</a>.</sub></p>

## Run the offline demo

Install Python 3.10+ and FFmpeg with FFprobe, libx264 and libass. Run these commands from the checkout.

```bash
python -m pip install .
python examples/offline_demo.py -o demo.mp4
```

The demo generates its own images and a tone, then applies timed captions. It uses
no credentials, services, model downloads, or Python dependencies at render time.
Use **Actions → Offline demo** to run the same example on GitHub and download the MP4.
The workflow also accepts custom narration text for an optional online Edge TTS run.

<details>
<summary>Generate a GIF from the offline demo</summary>

Install DejaVu Sans for the demo's caption typography. This example renders
generated artwork and supplied word timings, then encodes a looping 288×512 GIF.

```bash
python -m pip install . Pillow
demo_work="$(mktemp -d)"
python examples/make_sample_images.py "$demo_work/images"
python examples/offline_demo.py --images "$demo_work/images" -o "$demo_work/demo.mp4"
ffmpeg -y -i "$demo_work/demo.mp4" -an \
  -vf 'fps=10,scale=288:512:flags=lanczos,split[a][b];[a]palettegen=max_colors=96:stats_mode=diff[p];[b][p]paletteuse=dither=bayer:bayer_scale=5:diff_mode=rectangle' \
  -loop 0 "$demo_work/demo.gif"
printf '%s\n' "$demo_work/demo.gif"
```

</details>

## Render your own material

```bash
bizbolt-short --images photos/ --voice narration.wav --script narration.txt \
  --config examples/render.json -o short.mp4
```

Images are sorted by filename. Script captions estimate timing from the text.
Use `--captions whisper` with the `whisper` extra for speech-derived timestamps,
`--captions none` to omit captions, or pass your own timestamps through Python.
An optional `--music` track loops under the narration. Run `bizbolt-short --help`
for all options. [Installation and CLI guide](docs/INSTALL.md)

```python
from bizbolt import CaptionStyle, RenderConfig, render_short

output = render_short(
    ["opening.jpg", "closing.png"], "narration.wav", "short.mp4",
    words=[{"word": "Welcome", "start": 0.15, "end": 0.9}],
    config=RenderConfig(caption=CaptionStyle(font="Noto Sans", size=78)),
)
```

[Python API, configuration and multilingual captions](docs/API.md)

## Run the optional cloud pipeline

The exported n8n workflows generate images, narration, and metadata into an
isolated Drive folder. GitHub Actions serializes rendering and publishing jobs.
YouTube uploads default to **private**. Drive cleanup requires an explicit opt-in
and moves eligible working files to Trash after a confirmed upload.

Provider accounts and quotas apply to the cloud workflow. Configure an isolated
project and check provider availability before enabling recurring runs.
[Cloud setup and recovery](docs/SETUP.md)

## Develop

```bash
python -m pip install -r requirements-dev.txt
ruff check .
python -m pytest -ra
python -m build
python -m twine check --strict dist/*
```

- [Architecture](docs/ARCHITECTURE.md)
- [Benchmarks](docs/BENCHMARKS.md)
- [Engineering review](docs/ENGINEERING_REVIEW.md)
- [Contributing](CONTRIBUTING.md)
- [Security](SECURITY.md)
- [Roadmap](ROADMAP.md)
- [Changelog](CHANGELOG.md)

BizBolt Engine is licensed under [MIT](LICENSE). Rights to input images, music, fonts,
and voices remain with their respective owners.
