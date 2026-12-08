# BizBolt Engine

[![Tests](https://github.com/huzaifasiddiquiuk-ai/BizBolt-Engine/actions/workflows/tests.yml/badge.svg)](https://github.com/huzaifasiddiquiuk-ai/BizBolt-Engine/actions/workflows/tests.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)
![Python 3.12](https://img.shields.io/badge/python-3.12-blue.svg)

A self-hosted pipeline that turns a topic into a published YouTube Short.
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

## Quick start

1. Fork this repository.
2. Follow the [setup guide](docs/SETUP.md): Google credentials, Drive folders,
   GitHub secrets and n8n.
3. Import the workflows from [`n8n/workflows`](n8n/workflows).
4. Trigger a run from Telegram or wait for the schedule.

> **Before you run it:** videos are uploaded as **public**, and after a successful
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
- [Changelog](CHANGELOG.md)

## License

[MIT](LICENSE). Music, generated images and voices are subject to the terms of
their own sources.
