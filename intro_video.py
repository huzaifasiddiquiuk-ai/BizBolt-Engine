"""Stage 1: render the hook segment from intro images and voiceover."""

import os
import tempfile

from bizbolt import assets, media
from bizbolt.drive import drive_from_env

ZOOM = "'min(zoom+0.0015,1.20)'"
GRADE = "eq=brightness=0.06:contrast=1.15:saturation=1.50,unsharp=5:5:0.8:5:5:0.0"


def main():
    drive = drive_from_env()
    with tempfile.TemporaryDirectory() as work:
        images = assets.download_images(drive, "input", work)
        audio = assets.download_audio(drive, "intro", work)
        frames = media.clip_frames(media.get_duration(audio), len(images))

        clips = []
        for i, (image, count) in enumerate(zip(images, frames, strict=True)):
            clip = os.path.join(work, f"clip_{i:03d}.mp4")
            media.render_still(image, clip, count, ZOOM, media.CENTER_X, media.CENTER_Y, GRADE)
            clips.append(clip)

        listing = os.path.join(work, "concat.txt")
        with open(listing, "w", encoding="utf-8") as handle:
            handle.writelines(f"file '{clip}'\n" for clip in clips)
        silent = os.path.join(work, "silent.mp4")
        media.run(
            ["ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", listing,
             *media.X264, "-pix_fmt", "yuv420p", silent],
            "Joining clips",
        )

        output = os.path.join(work, "intro_final_video.mp4")
        media.mux_audio(silent, audio, output)
        drive.upload(output, "intro_final_video.mp4", drive.folder_id("video"))


if __name__ == "__main__":
    main()
