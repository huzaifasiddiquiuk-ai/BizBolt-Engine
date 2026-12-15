# Rendering benchmark

Run on Linux with GNU time, FFmpeg, and FFprobe. The benchmark generates its
own images and WAV and measures the complete local CLI render with script captions.
It records elapsed wall time, the largest resident-set peak reported by GNU time
for the render command and its children, MP4 size and duration, and FFprobe audio
and video stream boundaries.

```bash
git worktree add --detach ../bizbolt-baseline 58382ac
python benchmarks/render.py --checkout ../bizbolt-baseline --iterations 2
python benchmarks/render.py --iterations 2
```

Use `--images` and `--seconds` to vary the workload. Run both checkouts with the
same Python, FFmpeg, system fonts, and host load for a meaningful comparison.

## Recorded development runs

Linux aarch64, 8 logical CPUs, Python 3.14.4, FFmpeg 8.0.1. Six generated
640×480 images, 4.137 seconds of PCM audio, and 1080×1920 output at 30 fps.
Each median below uses two trials. The upgraded trials were recorded during
development before the final still-image format validation change.

| Metric | Baseline `58382ac` | Upgraded renderer |
|---|---:|---:|
| Render times | 205.15 s, 223.42 s | 132.11 s, 149.76 s |
| Median wall time | 214.29 s | 140.94 s |
| Median peak RSS | 1,085,220 KiB | 793,644 KiB |
| MP4 size | 3,708,222 bytes | 4,441,467 bytes |
| Container duration | 4.138 s | 4.166667 s |
| Video stream duration | 4.133333 s | 4.166667 s |
| Audio stream duration | 4.138 s | 4.137 s |
| Video frames | 124 | 125 |
| Video start minus audio start | 0 ms | 0 ms |
| Video end minus audio end | −4.667 ms | +29.667 ms |

The upgraded build used about 34% less wall time and 27% less peak RSS in
these trials. It also produced a larger file. The comparison uses each build's
default preset, so the results include both the encoder preset change and the
rendering changes. This small benchmark measures stream boundaries. It does
not measure speech recognition accuracy, perceived sync, or visual quality.
