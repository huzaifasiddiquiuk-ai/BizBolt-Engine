"""Stage 2: render the main segment with camera moves and crossfades."""

import os
import tempfile

from bizbolt import assets, media
from bizbolt.drive import drive_from_env

CROSSFADE_FRAMES = 12  # 0.4 s at 30 fps
GRADE = (
    "eq=brightness=0.03:contrast=1.10:saturation=1.40,"
    "unsharp=5:5:0.6:5:5:0.0,vignette=PI/6"
)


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


def crossfade(clips, frames, work):
    current, length = clips[0], frames[0]
    fade = CROSSFADE_FRAMES / media.FPS
    for i, clip in enumerate(clips[1:], start=1):
        merged = os.path.join(work, f"merged_{i:03d}.mp4")
        # Offsets come from frame counts: container durations drift by a few frames.
        offset = max(0, length - CROSSFADE_FRAMES) / media.FPS
        media.run(
            ["ffmpeg", "-y", "-i", current, "-i", clip, "-filter_complex",
             f"[0][1]xfade=transition=fade:duration={fade}:offset={offset:.4f},"
             "format=yuv420p[v]",
             "-map", "[v]", *media.X264, "-an", merged],
            f"Crossfade {i}/{len(clips) - 1}",
        )
        current, length = merged, length + frames[i] - CROSSFADE_FRAMES
    return current


def main():
    drive = drive_from_env()
    with tempfile.TemporaryDirectory() as work:
        images = assets.download_images(drive, "images", work)
        audio = assets.download_audio(drive, "main", work)
        frames = media.clip_frames(media.get_duration(audio), len(images), CROSSFADE_FRAMES)

        clips = []
        for i, (image, count) in enumerate(zip(images, frames, strict=True)):
            clip = os.path.join(work, f"clip_{i:03d}.mp4")
            moves = camera_moves(count)
            media.render_still(image, clip, count, *moves[i % len(moves)], GRADE)
            clips.append(clip)

        output = os.path.join(work, "final.mp4")
        media.mux_audio(crossfade(clips, frames, work), audio, output)
        drive.upload(output, "final.mp4", drive.folder_id("video"))


if __name__ == "__main__":
    main()
