"""Render a captioned short with FFmpeg and a generated tone."""

import argparse
import subprocess
import tempfile
from pathlib import Path

from bizbolt import CaptionStyle, RenderConfig, render_short
from bizbolt.media import IMAGE_TYPES


def create_inputs(folder, count=3, duration=3):
    images = folder / "images"
    images.mkdir()
    for i in range(count):
        angle = i * 17
        subprocess.run(
            [
                "ffmpeg",
                "-nostdin",
                "-loglevel",
                "error",
                "-f",
                "lavfi",
                "-i",
                "testsrc2=size=640x480:rate=1",
                "-vf",
                f"hue=h={angle}",
                "-frames:v",
                "1",
                "-threads",
                "1",
                str(images / f"{i:02d}.png"),
            ],
            check=True,
            timeout=30,
        )
    return images, create_tone(folder, duration)


def create_tone(folder, duration=3):
    voice = folder / "tone.wav"
    subprocess.run(
        [
            "ffmpeg",
            "-nostdin",
            "-loglevel",
            "error",
            "-f",
            "lavfi",
            "-i",
            f"sine=frequency=440:sample_rate=48000:duration={duration}",
            str(voice),
        ],
        check=True,
        timeout=30,
    )
    return voice


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("-o", "--output", type=Path, default=Path("demo.mp4"))
    parser.add_argument(
        "--images", type=Path, help="use this image directory instead of test patterns"
    )
    args = parser.parse_args()
    if args.images is not None and not args.images.is_dir():
        parser.error(f"image directory not found: {args.images}")
    with tempfile.TemporaryDirectory(prefix="bizbolt-demo-") as work:
        if args.images is None:
            images, voice = create_inputs(Path(work))
        else:
            images, voice = args.images, create_tone(Path(work))
        output = render_short(
            sorted(p for p in images.iterdir() if p.is_file() and p.suffix.lower() in IMAGE_TYPES),
            voice,
            args.output,
            words=[
                {"word": "Camera", "start": 0.10, "end": 0.42},
                {"word": "motion", "start": 0.42, "end": 0.90},
                {"word": "Soft", "start": 1.04, "end": 1.30},
                {"word": "crossfades", "start": 1.30, "end": 1.87},
                {"word": "Timed", "start": 2.02, "end": 2.35},
                {"word": "captions", "start": 2.35, "end": 2.94},
            ],
            config=RenderConfig(
                height=640,
                caption=CaptionStyle(
                    font="DejaVu Sans", size=100, words_per_caption=2, highlight_color="#62FFE0"
                ),
            ),
        )
    print(f"Saved {output}")


if __name__ == "__main__":
    main()
