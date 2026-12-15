# Python API

`bizbolt.render_short(images, voice, output, *, script=None, words=None,
music=None, config=RenderConfig()) -> pathlib.Path` renders local media and returns
the requested output path. The core uses Python's standard library and FFmpeg.

```python
from bizbolt import CaptionStyle, RenderConfig, WordTiming, render_short

words: list[WordTiming] = [
    {"word": "नमस्ते", "start": 0.2, "end": 0.9},
    {"word": "दोस्तों", "start": 1.0, "end": 1.6},
]

result = render_short(
    ["cover.webp", "example.jpg"],
    "hindi-narration.wav",
    "renders/short.mp4",
    words=words,
    music="music.flac",
    config=RenderConfig(
        height=640,
        caption=CaptionStyle(font="Noto Sans Devanagari", fonts_dir="fonts"),
    ),
)
```

Supply images in playback order and a recorded voiceover. Use `script` to estimate
caption timing, `words` for actual timestamps, or omit both to render without
captions. Word timestamps are measured in seconds from the beginning of decoded
narration. Each word needs nonempty Unicode text and an ascending, non-overlapping
interval. ASS output has centisecond precision. Use
`python examples/offline_demo.py` for a runnable API example with generated inputs.

The renderer uses 30 fps. It distributes frames across the images, shortens transitions
to fit short clips, and rounds up to cover the decoded narration. The final audio uses
AAC and the picture uses H.264/yuv420p. Multi-image jobs need at least one video frame
per image. For a non-multiple-of-30 sample duration, the video can end fractionally
later than the audio.

Expected failure types include `ValueError` for invalid arguments or configuration,
`OSError` for filesystem failures, and `RuntimeError` for missing FFmpeg, decoder errors,
or timeouts. Work files live in a temporary directory under the output directory.
A successful render atomically replaces an existing MP4. On a normal failure the
previous MP4 remains available and temporary files are removed. An abrupt process
termination can leave an abandoned `.bizbolt-*` directory. For progress events,
configure Python logging for the `bizbolt` logger.

## Configuration

Use the two immutable dataclasses, or load the equivalent JSON with
`RenderConfig.from_file("render.json")`. See [render.json](../examples/render.json).

| Render setting | Default | Valid values |
|---|---|---|
| `height` | 1920 | Multiples of 32 from 160 to 1920. Width follows 9:16. |
| `preset` | `fast` | x264 presets from `ultrafast` to `placebo`. |
| `crf` | 15 | Integer 0–51. Lower values target higher quality. |
| `threads` | 4 | Integer 1–32 for x264. Still-image decoders and filter pools are additionally bounded. |
| `timeout` | 600 | Integer seconds per FFmpeg or FFprobe invocation, up to 7200. |
| `caption` | Default style | Nested caption settings. |

| Caption setting | Default | Meaning |
|---|---|---|
| `font` | `Arial` | Installed or supplied font family. |
| `size` | 72 | Size in the ASS 1080×1920 reference frame. |
| `text_color` | `#FFFFFF` | Color of upcoming words. |
| `highlight_color` | `#FFFF00` | Color of a word after its onset. |
| `outline_color` | `#000000` | Glyph outline color. |
| `outline` | 4 | Reference-frame outline thickness, 0–30. |
| `position` | 1400 | Vertical center in the reference frame, 1–1919. |
| `words_per_caption` | 4 | Maximum timed words per event, 1–20. |
| `fonts_dir` | unset | Load TTF, OTF, and TTC files from a local directory. JSON paths are resolved relative to the config file. |

For multilingual rendering, pick a font family with the required glyphs. Noto Sans
Devanagari and Noto Sans Arabic are examples. FFmpeg's libass and installed fonts
handle shaping, bidirectional text, and fallback. For scripts that do not separate
words with spaces, supply timed tokens through `words` for granular highlighting.
