"""Stage 2: render the main segment with camera moves and crossfades."""

import os
import tempfile

from bizbolt import assets, timeline
from bizbolt.drive import drive_from_env


def main():
    drive = drive_from_env()
    with tempfile.TemporaryDirectory() as work:
        images = assets.download_images(drive, "images", work)
        audio = assets.download_audio(drive, "main", work)
        output = os.path.join(work, "final.mp4")
        os.replace(timeline.slideshow(images, audio, work), output)
        drive.upload(output, "final.mp4", drive.folder_id("video"))


if __name__ == "__main__":
    main()
