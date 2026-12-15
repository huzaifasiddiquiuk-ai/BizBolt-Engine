"""Stage 3: subtitle, join, add music and upload to YouTube."""

import json
import logging
import random
import tempfile
from pathlib import Path

from bizbolt import media
from bizbolt import render as captions
from bizbolt.cloud import CloudConfig, pipeline_lock
from bizbolt.drive import CHUNK_BYTES, FOLDER_MIME, drive_from_env, finish_upload, youtube_from_env

PENDING_NAME = "PENDING_YOUTUBE_UPLOAD.mp4"
ATTEMPT_NAME = "BIZBOLT_YOUTUBE_ATTEMPTED.txt"
PUBLISHED_NAME = "BIZBOLT_YOUTUBE_PUBLISHED.txt"
CLEANUP_FOLDERS = ("input", "images", "audio", "script", "category", "video", "metadata", "temp")
AUDIO_EXTENSIONS = (".mp3", ".wav", ".m4a", ".aac", ".flac", ".ogg")
LOG = logging.getLogger(__name__)


def notify(config, status, message):
    if not config.webhook:
        return
    import requests

    try:
        response = requests.post(
            config.webhook,
            json={"status": status, "message": message},
            timeout=(5, 10),
            allow_redirects=False,
        )
        if not 200 <= response.status_code < 300:
            LOG.warning("Status webhook returned HTTP %s", response.status_code)
    except requests.RequestException:
        LOG.warning("Status webhook could not be reached")


def fetch_inputs(drive, work, paths=None):
    work = Path(work)
    if paths is None:
        video_folder = drive.folder_id("video")
        paths = {}
        for key, name in (("intro", "intro_final_video.mp4"), ("main", "final.mp4")):
            paths[key] = work / name
            drive.download(drive.file_named(name, video_folder)["id"], paths[key])

    def text(folder, name):
        folder_id = drive.folder_id(folder)
        return drive.read_text(drive.file_named(name, folder_id)["id"])

    category = text("category", "category.txt").lower()
    if not category or len(category) > 100 or not category.isprintable():
        raise ValueError("category.txt must contain a music folder name")
    mood_folder = drive.folder_id(category, parent_id=drive.folder_id("music", drive.project_id))
    tracks = [
        f
        for f in drive.list_files(mood_folder)
        if f["name"].lower().endswith(AUDIO_EXTENSIONS) and f.get("mimeType") != FOLDER_MIME
    ]
    if not tracks:
        raise FileNotFoundError(f"No supported audio tracks in music/{category}/")
    paths["music"] = work / "music.input"
    drive.download(random.choice(tracks)["id"], paths["music"])

    raw_tags = text("metadata", "tags.txt").split(",")
    tags = list(dict.fromkeys(tag.strip() for tag in raw_tags if tag.strip()))
    if not any(t.lower() == "shorts" for t in tags):
        tags.append("Shorts")
    description = text("metadata", "description.txt")
    if "#shorts" not in description.lower():
        description += "\n\n#Shorts"
    title = text("metadata", "title.txt")
    if not title or len(title) > 100 or any(c in title for c in "<>\r\n"):
        raise ValueError("title.txt must contain a single YouTube title of 1–100 characters")
    if len(description.encode("utf-8")) > 5000 or any(c in description for c in "<>"):
        raise ValueError("description.txt must fit within 5000 UTF-8 bytes without angle brackets")
    tag_length = sum(len(t) + (2 if " " in t else 0) for t in tags) + len(tags) - 1
    if tag_length > 500:
        raise ValueError("tags.txt exceeds YouTube's 500-character tags limit")
    return paths, {"title": title, "description": description, "tags": tags, "categoryId": "22"}


def render(paths, work, config):
    model = captions.load_whisper(config.whisper_model)
    segments = []
    for name in ("intro", "main"):
        words = captions.transcribe(model, paths[name], work, config.language)
        segments.append(captions.burn_captions(paths[name], words, work, name, scale=True))
    # Join picture and narration independently. The video frame grid may
    # round each segment up, but that rounding must not pad the narration.
    joined = Path(work) / "joined.mp4"
    durations = [media.get_duration(path, stream="a:0") for path in segments]
    graph = (
        "[0:v:0][1:v:0]concat=n=2:v=1:a=0[v];"
        f"[0:a:0]atrim=duration={durations[0]},asetpts=PTS-STARTPTS[a0];"
        f"[1:a:0]atrim=duration={durations[1]},asetpts=PTS-STARTPTS[a1];"
        "[a0][a1]concat=n=2:v=0:a=1[a]"
    )
    inputs = [arg for path in segments for arg in media.local_input(path, media.AUDIO_FORMATS)]
    media.ffmpeg(
        [
            *inputs,
            "-filter_complex",
            graph,
            "-map",
            "[v]",
            "-map",
            "[a]",
            *media.x264(media.DEFAULT_CONFIG),
            "-c:a",
            "aac",
            "-b:a",
            "320k",
            str(joined),
        ],
        "Joining captioned segments",
    )
    output = Path(work) / "output_final.mp4"
    return captions.mix_music(joined, paths["music"], output, start=5)


def publish(youtube, video, metadata, privacy="private", made_for_kids=False):
    from googleapiclient.http import MediaIoBaseUpload

    with open(video, "rb") as handle:
        request = youtube.videos().insert(
            part="snippet,status",
            body={
                "snippet": metadata,
                "status": {"privacyStatus": privacy, "selfDeclaredMadeForKids": made_for_kids},
            },
            media_body=MediaIoBaseUpload(
                handle, mimetype="video/mp4", chunksize=CHUNK_BYTES, resumable=True
            ),
        )
        return finish_upload(request)["id"]


def _quota_exceeded(error):
    try:
        details = json.loads(error.content)["error"]["errors"]
        return any(item.get("reason") == "uploadLimitExceeded" for item in details)
    except (AttributeError, KeyError, TypeError, ValueError):
        return False


def cleanup_candidates(drive):
    result = []
    for name in CLEANUP_FOLDERS:
        try:
            folder = drive.folder_id(name)
        except FileNotFoundError:
            continue
        result.extend(
            item["id"] for item in drive.list_files(folder) if item.get("mimeType") != FOLDER_MIME
        )
    return result


def check_run_state(drive):
    if drive.root_id != drive.project_id and drive.find(PUBLISHED_NAME, drive.root_id):
        LOG.info("This run already has a YouTube upload record")
        return False
    video_folder = drive.folder_id("video")
    if drive.find(PENDING_NAME, video_folder) or (
        drive.root_id != drive.project_id and drive.find(ATTEMPT_NAME, drive.root_id)
    ):
        raise RuntimeError(
            "A previous upload attempt needs review. Check YouTube Studio and "
            "Drive before retrying this run"
        )
    return True


def run_pipeline(drive, youtube_context, config, work, paths=None):
    from google.auth.exceptions import GoogleAuthError
    from googleapiclient.errors import HttpError

    if not check_run_state(drive):
        return
    video_folder = drive.folder_id("video")
    staged = drive.root_id != drive.project_id
    candidates = cleanup_candidates(drive) if config.cleanup else []
    paths, metadata = fetch_inputs(drive, work, paths)
    video = render(paths, work, config)
    if staged:
        attempt = Path(work) / ATTEMPT_NAME
        attempt.write_text("Check YouTube Studio before retrying this run.\n", encoding="utf-8")
        drive.upload(attempt, ATTEMPT_NAME, drive.root_id, mime="text/plain")
    try:
        with youtube_context() as youtube:
            video_id = publish(youtube, video, metadata, config.privacy, config.made_for_kids)
    except (HttpError, GoogleAuthError, RuntimeError, OSError) as error:
        try:
            drive.upload(video, PENDING_NAME, video_folder)
        except (HttpError, GoogleAuthError, RuntimeError, OSError):
            LOG.error("Could not save the rendered video in Drive")
            notify(config, "error", "Upload failed and Drive recovery failed")
            raise RuntimeError("YouTube upload and Drive recovery both failed") from None
        quota = _quota_exceeded(error)
        message = f"YouTube upload {'limit reached' if quota else 'failed'}. Saved {PENDING_NAME}"
        LOG.warning("%s", message)
        notify(config, "quota_exceeded" if quota else "error", message)
        if quota:
            return
        raise
    LOG.info("YouTube upload %s (%s)", video_id, config.privacy)
    if staged:
        record = Path(work) / PUBLISHED_NAME
        record.write_text(f"{video_id}\n", encoding="utf-8")
        drive.upload(record, PUBLISHED_NAME, drive.root_id, mime="text/plain")
    if config.cleanup:
        failures = 0
        for file_id in candidates:
            try:
                drive.trash(file_id)
            except (HttpError, GoogleAuthError, RuntimeError, OSError):
                failures += 1
        if failures:
            LOG.warning("Upload %s succeeded. Drive trash failed for %s files", video_id, failures)
            notify(config, "cleanup_failed", f"Upload {video_id} succeeded with cleanup errors")
            return
    notify(config, "success", f"Video uploaded: {video_id} ({config.privacy})")


def main():
    config = CloudConfig.from_env()
    drive = drive_from_env()
    with pipeline_lock(drive.project_id), tempfile.TemporaryDirectory() as work:
        run_pipeline(drive, youtube_from_env, config, work)
