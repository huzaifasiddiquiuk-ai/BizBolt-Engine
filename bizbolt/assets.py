"""Fetch the inputs that the n8n workflows leave in Drive."""

import os


def download_images(drive, folder_name, work_dir):
    files = drive.list_files(drive.folder_id(folder_name))
    images = [f for f in files if f["name"].lower().endswith(".jpg")]
    if not images:
        raise FileNotFoundError(f"No .jpg images in Drive folder: {folder_name}")
    paths = []
    for item in images:
        path = os.path.join(work_dir, os.path.basename(item["name"]))
        drive.download(item["id"], path)
        paths.append(path)
    print(f"Downloaded {len(paths)} images from {folder_name}/")
    return sorted(paths)


def download_audio(drive, keyword, work_dir):
    files = drive.list_files(drive.folder_id("audio"))
    match = next((f for f in files if keyword in f["name"].lower()), None)
    if match is None:
        names = [f["name"] for f in files]
        raise FileNotFoundError(f"No '{keyword}' audio file. Found: {names}")
    path = os.path.join(work_dir, f"{keyword}.mp3")
    drive.download(match["id"], path)
    return path
