"""Stage 3: subtitle, join, add music, publish to YouTube and clean up Drive."""

import os
import random
import tempfile

import requests

from bizbolt import media
from bizbolt import render as captions
from bizbolt.drive import drive_from_env, youtube_from_env

LOCK_NAME = "PIPELINE_RUNNING.lock"
PENDING_NAME = "PENDING_YOUTUBE_UPLOAD.mp4"
CLEANUP_FOLDERS = ["input", "images", "audio", "script", "category", "video", "metadata"]
AUDIO_EXTENSIONS = (".mp3", ".wav", ".m4a", ".aac")


def notify(status, message):
    url = os.environ.get("N8N_CLEANUP_WEBHOOK")
    if not url:
        return
    try:
        requests.post(url, json={"status": status, "message": message}, timeout=10)
    except requests.RequestException as error:
        print(f"Webhook failed: {error}")


def fetch_inputs(drive, work):
    video_folder = drive.folder_id("video")
    paths = {}
    for key, name in (("intro", "intro_final_video.mp4"), ("main", "final.mp4")):
        paths[key] = os.path.join(work, name)
        drive.download(drive.file_named(name, video_folder)["id"], paths[key])

    def text(folder, name):
        folder_id = drive.folder_id(folder)
        return drive.read_text(drive.file_named(name, folder_id)["id"])

    category = text("category", "category.txt").lower()
    mood_folder = drive.folder_id(category, parent_id=drive.folder_id("music"))
    tracks = [
        f for f in drive.list_files(mood_folder)
        if f["name"].lower().endswith(AUDIO_EXTENSIONS)
    ]
    if not tracks:
        raise FileNotFoundError(f"No music in music/{category}/")
    paths["music"] = os.path.join(work, "music")
    drive.download(random.choice(tracks)["id"], paths["music"])

    tags = [t.strip() for t in text("metadata", "tags.txt").split(",") if t.strip()]
    if "shorts" not in [t.lower() for t in tags]:
        tags.append("Shorts")
    description = text("metadata", "description.txt")
    if "#shorts" not in description.lower():
        description += "\n\n#Shorts"
    metadata = {
        "title": text("metadata", "title.txt"),
        "description": description,
        "tags": tags,
        "categoryId": "22",
    }
    return paths, metadata


def subtitle_segment(model, source, name, work):
    vertical = os.path.join(work, f"{name}_916.mp4")
    scale = (
        f"scale={media.WIDTH}:{media.HEIGHT}:force_original_aspect_ratio=increase:flags=lanczos,"
        f"crop={media.WIDTH}:{media.HEIGHT},setsar=1"
    )
    media.run(
        ["ffmpeg", "-y", "-i", source, "-vf", scale, *media.X264, "-pix_fmt", "yuv420p",
         "-c:a", "aac", "-b:a", "320k", vertical],
        f"Converting {name} to 9:16",
    )
    language = os.environ.get("WHISPER_LANGUAGE") or "en"
    words = captions.transcribe(model, vertical, work, language)
    return captions.burn_captions(vertical, words, work, name)


def render(paths, work):
    model = captions.load_whisper(os.environ.get("WHISPER_MODEL") or "medium")
    segments = [subtitle_segment(model, paths[n], n, work) for n in ("intro", "main")]

    listing = os.path.join(work, "concat.txt")
    with open(listing, "w", encoding="utf-8") as handle:
        handle.writelines(f"file '{s}'\n" for s in segments)
    joined = os.path.join(work, "joined.mp4")
    media.run(
        ["ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", listing, *media.X264,
         "-pix_fmt", "yuv420p", joined],
        "Joining segments",
    )
    output = os.path.join(work, "output_final.mp4")
    return captions.mix_music(joined, paths["music"], output, start=5)


def publish(youtube, video, metadata):
    from googleapiclient.http import MediaFileUpload

    request = youtube.videos().insert(
        part="snippet,status",
        body={
            "snippet": metadata,
            "status": {
                "privacyStatus": os.environ.get("YOUTUBE_PRIVACY") or "public",
                "selfDeclaredMadeForKids": False,
            },
        },
        media_body=MediaFileUpload(video, mimetype="video/mp4", resumable=True),
    )
    response = None
    while response is None:
        _, response = request.next_chunk()
    return response["id"]


def clean_up(drive):
    for name in CLEANUP_FOLDERS:
        try:
            drive.clear(drive.folder_id(name))
        except Exception as error:
            print(f"Could not clear {name}/: {error}")
    try:
        check = drive.folder_id("check")
        drive.clear(check)
        drive.create_empty("delete", check)  # triggers the n8n cleanup workflow
    except Exception as error:
        print(f"Could not write the check/ marker: {error}")


def run_pipeline(drive, youtube):
    with tempfile.TemporaryDirectory() as work:
        paths, metadata = fetch_inputs(drive, work)
        video = render(paths, work)
        try:
            video_id = publish(youtube, video, metadata)
        except Exception as error:
            if "uploadLimitExceeded" not in str(error):
                raise
            # Keep the render and all inputs so the upload can be retried.
            try:
                drive.upload(video, PENDING_NAME, drive.folder_id("video"))
                message = f"Upload limit reached. Saved as video/{PENDING_NAME}"
            except Exception as save_error:
                message = f"Upload limit reached and the video was not saved: {save_error}"
            print(message)
            notify("quota_exceeded", message)
            return
        print(f"Published: https://youtube.com/shorts/{video_id}")
        notify("success", f"Video live: {video_id} | {metadata['title']}")
        clean_up(drive)


def main():
    drive = drive_from_env()
    youtube = youtube_from_env()

    existing = drive.find(LOCK_NAME, drive.root_id)
    if existing:
        print(f"Another run holds the lock since {existing[0].get('createdTime')}. Exiting.")
        return
    lock = drive.create_empty(LOCK_NAME, drive.root_id)
    try:
        run_pipeline(drive, youtube)
    finally:
        drive.delete(lock)


if __name__ == "__main__":
    main()
