"""Measure a repeatable local CLI render on Linux with GNU time and FFmpeg."""

import argparse
import json
import os
import platform
import statistics
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from examples.offline_demo import create_inputs  # noqa: E402


def probe(path):
    result = subprocess.run(
        [
            "ffprobe",
            "-v",
            "error",
            "-show_entries",
            "stream=codec_type,start_time,duration,nb_frames,width,height:format=duration",
            "-of",
            "json",
            str(path),
        ],
        capture_output=True,
        text=True,
        check=True,
        timeout=30,
    )
    return json.loads(result.stdout)


def measure(checkout, inputs, voice, script, work, iteration):
    mp4, timings = work / f"run-{iteration}.mp4", work / "time.txt"
    env = {**os.environ, "PYTHONPATH": str(checkout)}
    cmd = [
        "/usr/bin/time",
        "-f",
        "%e %M",
        "-o",
        str(timings),
        sys.executable,
        "-m",
        "bizbolt.cli",
        "--images",
        str(inputs),
        "--voice",
        str(voice),
        "--script",
        str(script),
        "-o",
        str(mp4),
    ]
    subprocess.run(cmd, env=env, cwd=checkout, check=True, stdout=sys.stderr, timeout=1800)
    seconds, rss = timings.read_text().split()
    info = probe(mp4)
    streams = {stream["codec_type"]: stream for stream in info["streams"]}
    audio, video = streams["audio"], streams["video"]
    start_gap = float(video["start_time"]) - float(audio["start_time"])
    duration_gap = float(video["duration"]) - float(audio["duration"])
    return {
        "wall_seconds": float(seconds),
        "peak_child_rss_kib": int(rss),
        "output_bytes": mp4.stat().st_size,
        "output_seconds": float(info["format"]["duration"]),
        "audio_seconds": float(audio["duration"]),
        "video_seconds": float(video["duration"]),
        "video_frames": int(video["nb_frames"]),
        "av_start_offset_ms": start_gap * 1000,
        "av_end_offset_ms": (start_gap + duration_gap) * 1000,
        "width": video["width"],
        "height": video["height"],
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--checkout", type=Path, default=ROOT, help="checkout containing bizbolt")
    parser.add_argument("--images", type=int, default=6)
    parser.add_argument("--seconds", type=float, default=4.137)
    parser.add_argument("--iterations", type=int, default=3)
    args = parser.parse_args()
    if not (1 <= args.images <= 60 and 0 < args.seconds <= 600 and 1 <= args.iterations <= 20):
        parser.error("provide 1–60 images, up to 600 seconds, and 1–20 iterations")
    with tempfile.TemporaryDirectory(prefix="bizbolt-benchmark-") as directory:
        work = Path(directory)
        images, voice = create_inputs(work, args.images, args.seconds)
        script = work / "script.txt"
        script.write_text("Six test patterns move across the frame with timed captions.", "utf-8")
        runs = [
            measure(args.checkout.resolve(), images, voice, script, work, i)
            for i in range(args.iterations)
        ]
    print(
        json.dumps(
            {
                "python": platform.python_version(),
                "platform": platform.machine(),
                "logical_cpus": os.cpu_count(),
                "ffmpeg": subprocess.check_output(["ffmpeg", "-version"], text=True).splitlines()[
                    0
                ],
                "inputs": {"images": args.images, "voice_seconds": args.seconds},
                "median_wall_seconds": statistics.median(r["wall_seconds"] for r in runs),
                "median_peak_child_rss_kib": statistics.median(
                    r["peak_child_rss_kib"] for r in runs
                ),
                "runs": runs,
            },
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
