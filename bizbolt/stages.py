"""Drive-backed intro and main rendering stages."""

import os
import tempfile
from pathlib import Path

from bizbolt import assets, media, timeline
from bizbolt.cloud import pipeline_lock
from bizbolt.drive import drive_from_env

ZOOM = "'min(zoom+0.0015,1.20)'"
GRADE = "eq=brightness=0.06:contrast=1.15:saturation=1.50,unsharp=5:5:0.8:5:5:0.0"
INTRO_VIDEO = "intro_final_video.mp4"

MAIN_VIDEO = "final.mp4"


def render_intro(drive, work):
    work = Path(work)
    images = assets.download_images(drive, "input", work)
    audio = assets.download_audio(drive, "intro", work)
    narration = work / "narration.wav"
    duration = media.normalize_audio(audio, narration)
    frames = media.clip_frames(duration, len(images), cover=True)
    clips = []
    for i, (image, count) in enumerate(zip(images, frames, strict=True)):
        clip = work / f"clip_{i:03d}.mp4"
        media.render_still(image, clip, count, ZOOM, media.CENTER_X, media.CENTER_Y, GRADE)
        clips.append(clip)
    silent = clips[0]
    if len(clips) > 1:
        silent = work / "silent.mp4"
        media.concat(clips, silent, work)
    output = work / INTRO_VIDEO
    media.mux_audio(silent, narration, output)
    drive.upload(output, INTRO_VIDEO, drive.folder_id("video"))
    return output


def render_main(drive, work):
    images = assets.download_images(drive, "images", work)
    audio = assets.download_audio(drive, "main", work)
    output = Path(work) / MAIN_VIDEO
    os.replace(timeline.slideshow(images, audio, work), output)
    drive.upload(output, MAIN_VIDEO, drive.folder_id("video"))
    return output


def run_standalone(stage):
    drive = drive_from_env()
    with pipeline_lock(drive.project_id), tempfile.TemporaryDirectory() as work:
        stage(drive, work)
