"""Camera moves, clips and crossfades."""

import os

from bizbolt import media
from bizbolt.config import DEFAULT_CONFIG

CROSSFADE_FRAMES = 12  # 0.4 s at 30 fps
GRADE = "eq=brightness=0.03:contrast=1.10:saturation=1.40,unsharp=5:5:0.6:5:5:0.0,vignette=PI/6"


def camera_moves(frames):
    """(zoom, x, y) expressions, cycled across the images."""
    zoom_in = "'min(zoom+0.0008,1.15)'"
    return [
        (zoom_in, media.CENTER_X, media.CENTER_Y),
        (zoom_in, "'0'", "'ih-ih/zoom'"),
        (zoom_in, "'iw-iw/zoom'", "'0'"),
        ("'1.10'", f"'(iw-iw/zoom)*(on/{frames})'", media.CENTER_Y),
        ("'1.10'", f"'(iw-iw/zoom)*(1-on/{frames})'", media.CENTER_Y),
        ("'if(eq(on,1),1.15,max(zoom-0.0008,1.00))'", media.CENTER_X, media.CENTER_Y),
    ]


def crossfade(clips, frames, work, overlap, config):
    # Merge up to four neighbors at once. Long projects never reopen every
    # previous frame for each new image or feed every decoder at once.
    parts = list(zip(clips, frames, strict=True))
    generation = 0
    while len(parts) > 1:
        merged = []
        for start in range(0, len(parts), 4):
            batch = parts[start : start + 4]
            if len(batch) == 1:
                merged.extend(batch)
                continue
            args, filters, length = [], [], 0
            for i, (path, count) in enumerate(batch):
                args.extend(["-threads", "1", *media.local_input(path, media.AUDIO_FORMATS)])
                filters.append(f"[{i}:v]settb=1/{media.FPS}[in{i}]")
                if i:
                    offset = (length - overlap) / media.FPS
                    fade = overlap / media.FPS
                    left = f"v{i - 1}" if i > 1 else "in0"
                    filters.append(
                        f"[{left}][in{i}]xfade=duration={fade:.6f}:offset={offset:.6f}[v{i}]"
                    )
                length += count - (overlap if i else 0)
            label = f"v{len(batch) - 1}"
            filters.append(f"[{label}]format=yuv420p[out]")
            output = os.path.join(work, f"merge_{generation}_{start}.mp4")
            media.ffmpeg(
                [
                    *args,
                    "-filter_complex",
                    ";".join(filters),
                    "-map",
                    "[out]",
                    *media.x264(config),
                    "-an",
                    output,
                ],
                "Crossfading images",
                config,
            )
            for path, _ in batch:
                os.remove(path)
            merged.append((output, length))
        parts = merged
        generation += 1
    return parts[0][0]


def slideshow(images, audio, work, config=DEFAULT_CONFIG):
    """Render a portrait slideshow whose decoded narration determines its duration."""
    normalized = os.path.join(work, "narration.wav")
    seconds = media.normalize_audio(audio, normalized, config)
    return render_slideshow(images, normalized, seconds, work, config)


def render_slideshow(images, narration, seconds, work, config):
    base_frames = media.clip_frames(seconds, len(images), cover=True)
    overlap = min(CROSSFADE_FRAMES, min(base_frames) - 1) if len(images) > 1 else 0
    frames = media.clip_frames(seconds, len(images), overlap, cover=True)
    clips = []
    for i, (image, count) in enumerate(zip(images, frames, strict=True)):
        clip = os.path.join(work, f"clip_{i:03d}.mp4")
        moves = camera_moves(count)
        media.render_still(image, clip, count, *moves[i % len(moves)], GRADE, config)
        clips.append(clip)
    if overlap:
        silent = crossfade(clips, frames, work, overlap, config)
    elif len(clips) == 1:
        silent = clips[0]
    else:
        silent = os.path.join(work, "silent.mp4")
        media.concat(clips, silent, work, config)
    output = os.path.join(work, "slideshow.mp4")
    media.mux_audio(silent, narration, output, config)
    return output
