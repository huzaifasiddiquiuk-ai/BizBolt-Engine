"""Fetch inputs from Drive using generated local filenames."""

from pathlib import Path

from bizbolt.drive import FOLDER_MIME
from bizbolt.media import IMAGE_TYPES


def download_images(drive, folder_name, work_dir):
    files = sorted(drive.list_files(drive.folder_id(folder_name)), key=lambda f: f["name"])
    images = {}
    for item in files:
        suffix = Path(item["name"]).suffix.lower()
        if suffix in IMAGE_TYPES and item.get("mimeType") != FOLDER_MIME:
            # Listing order is stable for duplicate names and puts the newest first.
            images.setdefault(item["name"], (suffix, item["id"]))
    if not images:
        raise FileNotFoundError(f"No supported images in Drive folder: {folder_name}")
    paths = []
    for i, (suffix, file_id) in enumerate(images.values()):
        path = Path(work_dir) / f"source_{i:03d}{suffix}"
        drive.download(file_id, path)
        paths.append(path)
    return paths


def download_audio(drive, keyword, work_dir):
    files = drive.list_files(drive.folder_id("audio"))
    matches = [
        item
        for item in files
        if keyword in item["name"].lower() and item.get("mimeType") != FOLDER_MIME
    ]
    if not matches:
        raise FileNotFoundError(f"No '{keyword}' audio file in Drive audio folder")
    path = Path(work_dir) / "voice.input"
    drive.download(matches[0]["id"], path)
    return path
