"""Render generated test images and tones on a machine with FFmpeg."""

import argparse
import subprocess
import tempfile
from pathlib import Path

from bizbolt import CaptionStyle, RenderConfig, render_short


def create_inputs(folder, count=3, duration=3):
    images = folder / "images"
    images.mkdir()
    voice = folder / "tone.wav"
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
    return images, voice


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("-o", "--output", type=Path, default=Path("demo.mp4"))
    args = parser.parse_args()
    with tempfile.TemporaryDirectory(prefix="bizbolt-demo-") as work:
        images, voice = create_inputs(Path(work))
        output = render_short(
            sorted(images.glob("*.png")),
            voice,
            args.output,
            words=[
                {"word": "Three", "start": 0.15, "end": 0.8},
                {"word": "test", "start": 0.8, "end": 1.1},
                {"word": "patterns", "start": 1.1, "end": 1.7},
                {"word": "One", "start": 2.25, "end": 2.5},
                {"word": "tone", "start": 2.5, "end": 2.9},
            ],
            config=RenderConfig(height=640, caption=CaptionStyle(highlight_color="#62FFE0")),
        )
    print(f"Saved {output}")


if __name__ == "__main__":
    main()
