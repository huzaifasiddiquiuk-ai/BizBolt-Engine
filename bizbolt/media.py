"""FFmpeg helpers and timeline maths."""

import logging
import math
import subprocess
import tempfile
from pathlib import Path

from bizbolt.config import DEFAULT_CONFIG

WIDTH, HEIGHT = 1080, 1920
FPS = 30
CENTER_X = "'(iw-iw/zoom)/2'"
CENTER_Y = "'(ih-ih/zoom)/2'"
AUDIO_FORMATS = "aac,aiff,alac,flac,m4a,matroska,mp3,mp4,ogg,wav,webm,mov,3gp,3g2,mj2"
IMAGE_TYPES = {".jpg", ".jpeg", ".png", ".webp"}
LOG = logging.getLogger(__name__)


def run(cmd, label="", cwd=None, *, timeout=600, threads=4):
    if label:
        LOG.info("%s", label, extra={"stage": label})
    args = list(cmd)
    if args[0] == "ffmpeg":
        args[1:1] = [
            "-nostdin",
            "-hide_banner",
            "-loglevel",
            "error",
            "-filter_threads",
            str(min(threads, 2)),
            "-filter_complex_threads",
            str(min(threads, 2)),
        ]
    elif args[0] == "ffprobe":
        args[1:1] = ["-hide_banner"]
    try:
        # Keep only a diagnostic tail in memory, even for a noisy failed encode.
        with tempfile.TemporaryFile() as diagnostics:
            result = subprocess.run(
                args,
                stdout=subprocess.PIPE,
                stderr=diagnostics,
                text=True,
                errors="replace",
                cwd=cwd,
                timeout=timeout,
            )
            if result.returncode:
                diagnostics.seek(max(0, diagnostics.tell() - 2500))
                details = diagnostics.read().decode(errors="replace").strip()
                status = f"exit {result.returncode}"
                raise RuntimeError(f"{label or args[0]} failed ({status}): {details}")
    except FileNotFoundError as error:
        raise RuntimeError(
            f"{args[0]} is missing. Install FFmpeg and FFprobe. Add both to PATH"
        ) from error
    except subprocess.TimeoutExpired as error:
        raise RuntimeError(f"{label or args[0]} timed out after {timeout} seconds") from error
    return result


def ffmpeg(cmd, label, config=DEFAULT_CONFIG, cwd=None):
    return run(["ffmpeg", "-y", *cmd], label, cwd, timeout=config.timeout, threads=config.threads)


def local_input(path, formats=None):
    args = ["-protocol_whitelist", "file"]
    if formats:
        args += ["-format_whitelist", formats]
    return [*args, "-i", str(Path(path).resolve())]


def _probe(path, *args, config=DEFAULT_CONFIG):
    return run(
        ["ffprobe", "-v", "error", *args, *local_input(path, AUDIO_FORMATS)], timeout=config.timeout
    ).stdout.strip()


def get_duration(path, *, stream=None, config=DEFAULT_CONFIG):
    selection = ["-select_streams", stream] if stream else []
    entity = "stream" if stream else "format"
    result = _probe(
        path,
        *selection,
        "-show_entries",
        f"{entity}=duration",
        "-of",
        "default=noprint_wrappers=1:nokey=1",
        config=config,
    )
    try:
        seconds = float(result)
        if math.isfinite(seconds) and seconds > 0:
            return seconds
    except ValueError:
        pass
    raise ValueError(f"No positive duration found for {stream or 'media'} in {Path(path).name}")


def get_resolution(path):
    out = _probe(
        path, "-select_streams", "v:0", "-show_entries", "stream=width,height", "-of", "csv=p=0"
    )
    try:
        width, height = out.split(",")[:2]
        return int(width), int(height)
    except ValueError as error:
        raise ValueError(f"No video stream in {Path(path).name}") from error


def clip_frames(audio_seconds, clips, overlap_frames=0, fps=FPS, *, cover=False):
    """Distribute an integer frame budget, including any overlap between clips."""
    if clips < 1:
        raise ValueError("At least one image is required")
    if not math.isfinite(audio_seconds) or audio_seconds <= 0 or fps <= 0 or overlap_frames < 0:
        raise ValueError("Expected positive audio duration and frame rate, and nonnegative overlap")
    total = math.ceil(audio_seconds * fps - 1e-6) if cover else round(audio_seconds * fps)
    if total < clips:
        raise ValueError(
            f"Voiceover is too short for {clips} images at {fps} fps. "
            "Use fewer images or a longer voiceover"
        )
    base, remainder = divmod(total, clips)
    return [base + (i < remainder) + (overlap_frames if i < clips - 1 else 0) for i in range(clips)]


def x264(config):
    return [
        "-c:v",
        "libx264",
        "-crf",
        str(config.crf),
        "-preset",
        config.preset,
        "-threads",
        str(config.threads),
    ]


def _still_format(path):
    # Drive producers can give PNG content a JPEG filename. Select a still
    # demuxer from the bytes and keep media playlists out of the image path.
    with Path(path).open("rb") as handle:
        header = handle.read(12)
    if header.startswith(b"\xff\xd8\xff"):
        return "jpeg_pipe"
    if header.startswith(b"\x89PNG\r\n\x1a\n"):
        return "png_pipe"
    if header[:4] == b"RIFF" and header[8:12] == b"WEBP":
        return "webp_pipe"
    raise ValueError(f"Unsupported image contents in {Path(path).name}. Expected JPG, PNG or WebP")


def render_still(image, out, frames, zoom, x, y, grade, config=DEFAULT_CONFIG):
    """Decode the first image once and animate that frame."""
    w, h = config.width, config.height
    vf = (
        f"scale={w * 2}:{h * 2}:force_original_aspect_ratio=increase:flags=lanczos,"
        f"crop={w * 2}:{h * 2},setsar=1,"
        f"zoompan=z={zoom}:x={x}:y={y}:d={frames}:s={w}x{h}:fps={FPS},"
        f"{grade},format=yuv420p"
    )
    ffmpeg(
        [
            "-threads",
            "1",
            "-f",
            _still_format(image),
            *local_input(image),
            "-vf",
            vf,
            "-frames:v",
            str(frames),
            *x264(config),
            "-an",
            str(out),
        ],
        f"Rendering image {Path(image).name}",
        config,
    )


def normalize_audio(source, output, config=DEFAULT_CONFIG):
    """Decode to PCM so timeline duration excludes compressed audio encoder padding."""
    ffmpeg(
        [
            *local_input(source, AUDIO_FORMATS),
            "-map",
            "0:a:0",
            "-vn",
            "-ar",
            "48000",
            "-c:a",
            "pcm_s16le",
            str(output),
        ],
        f"Decoding audio {Path(source).name}",
        config,
    )
    return get_duration(output, stream="a:0", config=config)


def mux_audio(video, audio, out, config=DEFAULT_CONFIG):
    ffmpeg(
        [
            *local_input(video, AUDIO_FORMATS),
            *local_input(audio, AUDIO_FORMATS),
            "-map",
            "0:v:0",
            "-map",
            "1:a:0",
            "-c:v",
            "copy",
            "-c:a",
            "aac",
            "-b:a",
            "320k",
            "-movflags",
            "+faststart",
            str(out),
        ],
        "Muxing audio",
        config,
    )


def concat(clips, output, work, config=DEFAULT_CONFIG):
    # Filenames are generated by the caller and all files share a working directory.
    listing = Path(work) / "concat.txt"
    listing.write_text("".join(f"file {Path(clip).name}\n" for clip in clips), encoding="utf-8")
    ffmpeg(
        ["-f", "concat", "-safe", "1", *local_input(listing), "-c", "copy", str(output)],
        "Joining clips",
        config,
    )
