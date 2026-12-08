# BizBolt Engine

[![Tests](https://github.com/huzaifasiddiquiuk-ai/BizBolt-Engine/actions/workflows/tests.yml/badge.svg)](https://github.com/huzaifasiddiquiuk-ai/BizBolt-Engine/actions/workflows/tests.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)
![Python 3.12](https://img.shields.io/badge/python-3.12-blue.svg)

Turn images and a script into a captioned vertical video on your own machine, or
run the full self-hosted pipeline that researches, writes, renders and publishes
YouTube Shorts.

<p align="center">
  <img src="docs/assets/demo.gif" width="270" alt="Sample video with word-timed captions">
</p>

<p align="center"><sub>Rendered by <code>bizbolt-short</code> from the sample images and script in
<a href="examples">examples</a>.</sub></p>

## Try it without any account

Needs [FFmpeg](https://ffmpeg.org) and Python 3.10 or newer.

```bash
git clone https://github.com/huzaifasiddiquiuk-ai/BizBolt-Engine
cd BizBolt-Engine
pip install ".[tts]" pillow
python examples/make_sample_images.py sample_images
bizbolt-short --images sample_images --script examples/script.txt -o short.mp4
```

No install at all? Fork the repository, then run **Actions > Demo (no accounts
needed) > Run workflow** and download the video.

| Option | Use |
|---|---|
| `--images DIR` | Your pictures, used in name order |
| `--script FILE` | Voiceover text, read by Edge TTS and used for captions |
| `--voice FILE` | Your own recording instead of text to speech. Without `--script`, this needs Whisper |
| `--music FILE` | Background music, looped under the voice |
| `--captions whisper` | Time captions from the audio (`pip install ".[whisper]"`) |

Captions made from `--script` use estimated timings. Use `--captions whisper` for
accurate ones. Edge TTS needs an internet connection but no API key.

# The full pipeline

[n8n](https://n8n.io) workflows research, write, illustrate and voice the video.
GitHub Actions renders it with FFmpeg, adds word-timed captions and uploads it.

## How it works

```mermaid
flowchart LR
    T[Schedule or Telegram] --> R[Topic research<br/>Tavily + LLM]
    R --> S[Hook and script agents]
    S --> A[Images: FLUX<br/>Voice: Edge TTS]
    A --> D[(Google Drive)]
    D --> G[GitHub Actions]
    G --> I[intro_video.py] --> M[main_video.py] --> C[combine.py]
    C --> Y[YouTube]
    C --> X[Drive cleanup]
```

## Features

- Separate agents for topic research, hook, script, image prompts and metadata
- 1080x1920 output with camera moves and crossfades
- Karaoke-style captions timed with Whisper
- Background music chosen by mood from your own library
- Keeps the render in Drive if YouTube's upload limit is reached
- Lock file that stops a second run while one is publishing

## Pipeline setup

1. Fork this repository.
2. Follow the [setup guide](docs/SETUP.md): Google credentials, Drive folders,
   GitHub secrets and n8n.
3. Import the workflows from [`n8n/workflows`](n8n/workflows).
4. Trigger a run from Telegram or wait for the schedule.

> **Before you run it:** videos are uploaded as **public** by default, and after a successful
> upload the working Drive folders are **permanently deleted**. Use a dedicated
> Drive folder.

## Cost

The code is free. The services it calls (OpenRouter, Tavily, Mistral, Hugging Face,
GitHub Actions) have their own quotas and prices, and some model calls are paid.
Check each provider before scheduling runs.

## Development

```bash
pip install -r requirements-dev.txt
ruff check .
pytest
```

The tests render all three stages with real FFmpeg against an in-memory Drive and
YouTube, so they need no credentials. They do not exercise the n8n workflows or
the live APIs.

## Documentation

- [Setup guide](docs/SETUP.md)
- [Architecture](docs/ARCHITECTURE.md)
- [Contributing](CONTRIBUTING.md)
- [Security policy](SECURITY.md)
- [Roadmap](ROADMAP.md)
- [Changelog](CHANGELOG.md)

## License

[MIT](LICENSE). Music, generated images and voices are subject to the terms of
their own sources.
