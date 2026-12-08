# Architecture

n8n produces the raw material, Google Drive passes it along, and GitHub Actions
renders and publishes.

## n8n workflows

| File | Role |
|---|---|
| `youtube-automation.json` | Entry point. Researches a topic, then triggers GitHub |
| `intro-creation.json` | Hook script, hook images and voiceover |
| `main-video-creation.json` | Main script, images, voiceover, mood and metadata |
| `image-generation.json` | Generates images with FLUX |
| `drive-cleanup.json` | Removes leftovers when a marker appears in `check/` |

## Render stages

| Script | Reads | Writes |
|---|---|---|
| `intro_video.py` | `input/`, intro audio | `video/intro_final_video.mp4` |
| `main_video.py` | `images/`, main audio | `video/final.mp4` |
| `combine.py` | both videos, `category/`, `music/`, `metadata/` | YouTube upload |

The hand-off to GitHub is a `repository_dispatch` event of type `make_video`.

## Code layout

| Module | Contents |
|---|---|
| `bizbolt/drive.py` | Authentication and Drive operations |
| `bizbolt/assets.py` | Downloading images and audio |
| `bizbolt/media.py` | FFmpeg helpers and timeline maths |
| `bizbolt/timeline.py` | Camera moves and crossfades |
| `bizbolt/render.py` | Whisper captions and music mixing |
| `bizbolt/cli.py` | The `bizbolt-short` command |
| `bizbolt/subtitles.py` | ASS caption generation |

## Design notes

- Images are cropped to 9:16, never stretched.
- Each crossfade hides 12 frames, so clips are extended to keep the video as long
  as the voiceover.
- Topic memory in n8n is held in memory and resets when n8n restarts.
