# Architecture

```mermaid
flowchart LR
    PY[Python render_short] --> R[Local renderer]
    CLI[bizbolt-short] --> R
    IN[Images, narration and timing] --> R
    R --> OUT[Atomic MP4 output]
    N[n8n] --> D[(Per-run Drive folder)]
    D --> A[GitHub Actions pipeline]
    A --> F[Local FFmpeg stages]
    F --> Y[YouTube]
    Y --> P[Upload record in Drive]
```

## Local rendering

The public API validates paths, settings, and caption timings. The CLI wraps it
with directory scanning and optional Edge TTS or Whisper transcription.
`media.py` controls subprocess limits, local media access, and frame accounting.
`timeline.py` renders image motion and combines up to four neighboring clips
per crossfade pass. `subtitles.py` produces ASS using actual word boundaries
when supplied. `render.py` burns captions, extracts speech for Whisper, and mixes
audio. The final output is staged on the same filesystem as the destination.

Narration is decoded to PCM before frame allocation. The video covers the complete
audio sample timeline. Caption passes copy the audio stream. The optional music
pass preserves the narration's length, and the cloud join concatenates audio
independently of video frame rounding.

## Optional cloud rendering

| Component | Responsibility |
|---|---|
| `youtube-automation.json` | Authorize Telegram chat, research a topic, create a per-run Drive folder, dispatch one GitHub job. |
| `intro-creation.json`, `main-video-creation.json` | Generate and upload narration, scripts, images, and metadata under that run. |
| `image-generation.json` | Request and decode images using the configured provider. |
| `drive-cleanup.json` | Disabled legacy manual helper for older shared-folder installations. |
| `pipeline.py` | Hold one project lock across intro, main and final stages, reusing local stage outputs. |
| `intro_video.py`, `main_video.py`, `combine.py` | Legacy entry points for individual stages. |
| `bizbolt.drive` | Google authentication, scoped Drive paths, resumable transfers, and request limits. |

GitHub Actions queues the whole cloud job per repository. The worker also uses an
OS lock keyed to the Drive project for CLI launches on the same host and lock
directory. n8n assigns separate Drive folders before generating assets so queued
jobs read the correct inputs. [Deployment and isolation details](SETUP.md)
