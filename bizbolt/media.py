"""FFmpeg helpers and timeline maths."""

import subprocess

WIDTH, HEIGHT = 1080, 1920
FPS = 30

# Fill a 9:16 frame at 2x resolution by cropping, never by stretching.
COVER = (
    f"scale={WIDTH * 2}:{HEIGHT * 2}:force_original_aspect_ratio=increase:flags=lanczos,"
    f"crop={WIDTH * 2}:{HEIGHT * 2},setsar=1"
)
CENTER_X = "'(iw-iw/zoom)/2'"
CENTER_Y = "'(ih-ih/zoom)/2'"
X264 = ["-c:v", "libx264", "-crf", "15", "-preset", "slow"]


def run(cmd, label="", cwd=None):
    if label:
        print(f"> {label}")
    result = subprocess.run(cmd, capture_output=True, text=True, cwd=cwd)
    if result.returncode != 0:
        print(result.stderr[-3000:])
        raise RuntimeError(f"Command failed: {label or cmd[0]}")
    return result


def _probe(path, *args):
    return run(["ffprobe", "-v", "error", *args, path]).stdout.strip()


def get_duration(path):
    return float(_probe(
        path, "-show_entries", "format=duration",
        "-of", "default=noprint_wrappers=1:nokey=1",
    ))


def get_resolution(path):
    out = _probe(
        path, "-select_streams", "v:0",
        "-show_entries", "stream=width,height", "-of", "csv=p=0",
    )
    width, height = out.split(",")[:2]
    return int(width), int(height)


def clip_frames(audio_seconds, clips, overlap_frames=0, fps=FPS):
    """Frame count for each clip so the finished timeline matches the audio.

    With crossfades, each join hides `overlap_frames`, so every clip except the
    last is extended by that amount.
    """
    if clips < 1:
        raise ValueError("At least one image is required")
    total = round(audio_seconds * fps)
    base = max(total // clips, 1)
    frames = [base + overlap_frames] * (clips - 1)
    frames.append(max(total - base * (clips - 1), 1))
    return frames


def render_still(image, out, frames, zoom, x, y, grade):
    """Turn one still image into a moving 9:16 clip."""
    vf = (
        f"{COVER},zoompan=z={zoom}:x={x}:y={y}:d={frames}:s={WIDTH}x{HEIGHT}:fps={FPS},"
        f"{grade},format=yuv420p"
    )
    run(
        ["ffmpeg", "-y", "-loop", "1", "-i", image, "-vf", vf,
         "-frames:v", str(frames), *X264, "-an", out],
        f"Rendering {out.rsplit('/', 1)[-1]}",
    )


def mux_audio(video, audio, out):
    run(
        ["ffmpeg", "-y", "-i", video, "-i", audio, "-map", "0:v", "-map", "1:a",
         "-c:v", "copy", "-c:a", "aac", "-b:a", "320k", "-movflags", "+faststart", out],
        "Muxing audio",
    )
