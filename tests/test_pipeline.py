"""Run all three stages with real FFmpeg and in-memory Drive and YouTube."""

import shutil
import subprocess
import sys
import types
from contextlib import nullcontext

import pytest
from googleapiclient.errors import HttpError
from httplib2 import Response

import intro_video
import main_video
from bizbolt import media, pipeline, stages
from bizbolt import publish as combine

pytestmark = pytest.mark.skipif(
    not (shutil.which("ffmpeg") and shutil.which("ffprobe")), reason="FFmpeg not installed"
)


class FakeDrive:
    project_id = root_id = "root"

    def __init__(self, store):
        self.store = store
        self.files = {}  # folder -> {name: local path}

    def put(self, folder, name, source=None, text=None):
        path = self.store / f"{folder.replace('/', '_')}__{name}"
        if source:
            shutil.copy(source, path)
        else:
            path.write_text(text or "", encoding="utf-8")
        self.files.setdefault(folder, {})[name] = str(path)

    def folder_id(self, name, parent_id=None):
        return f"{parent_id}/{name}" if parent_id and parent_id != self.root_id else name

    def list_files(self, folder):
        return [{"id": f"{folder}|{n}", "name": n} for n in sorted(self.files.get(folder, {}))]

    def find(self, name, folder):
        return [f for f in self.list_files(folder) if f["name"] == name]

    def file_named(self, name, folder):
        return self.find(name, folder)[0]

    def _path(self, file_id):
        folder, name = file_id.split("|")
        return self.files[folder][name]

    def download(self, file_id, path):
        shutil.copy(self._path(file_id), path)

    def read_text(self, file_id):
        with open(self._path(file_id), encoding="utf-8") as handle:
            return handle.read().strip()

    def upload(self, path, name, folder, **_):
        self.put(folder, name, source=path)

    def trash(self, file_id):
        folder, name = file_id.split("|")
        del self.files[folder][name]


def ffmpeg(*args):
    subprocess.run(["ffmpeg", "-v", "error", "-y", *args], check=True)


@pytest.fixture
def drive(tmp_path):
    image, audio = tmp_path / "a.jpg", tmp_path / "a.mp3"
    ffmpeg("-f", "lavfi", "-i", "testsrc=s=512x512", "-frames:v", "1", str(image))
    ffmpeg("-f", "lavfi", "-i", "sine=duration=2", str(audio))
    store = tmp_path / "store"
    store.mkdir()
    fake = FakeDrive(store)
    for i in range(3):
        fake.put("images", f"image_{i:02d}.jpg", source=image)
    fake.put("input", "intro_image_00.jpg", source=image)
    fake.put("audio", "intro.audio", source=audio)
    fake.put("audio", "main.audio", source=audio)
    fake.put("category", "category.txt", text="calm")
    fake.put("music/calm", "track.mp3", source=audio)
    for name, text in [("title", "T"), ("description", "D"), ("tags", "a,b")]:
        fake.put("metadata", f"{name}.txt", text=text)
    return fake


@pytest.mark.parametrize("quota_hit", [False, True])
def test_full_pipeline(drive, monkeypatch, quota_hit):
    word = {"word": "hello", "start": 0.0, "end": 1.0}
    model = types.SimpleNamespace(transcribe=lambda *a, **k: {"segments": [{"words": [word]}]})
    monkeypatch.setitem(
        sys.modules,
        "whisper",
        types.SimpleNamespace(
            load_model=lambda *a, **k: model, available_models=lambda: ["medium"]
        ),
    )
    for module in (stages, combine, pipeline):
        monkeypatch.setattr(module, "drive_from_env", lambda: drive)
    for module in (combine, pipeline):
        monkeypatch.setattr(module, "youtube_from_env", lambda: nullcontext(None))
    for key in (
        "BIZBOLT_CLEANUP",
        "YOUTUBE_PRIVACY",
        "YOUTUBE_MADE_FOR_KIDS",
        "WHISPER_MODEL",
        "N8N_CLEANUP_WEBHOOK",
    ):
        monkeypatch.delenv(key, raising=False)
    published = []

    def publish(_, video, metadata, privacy, made_for_kids):
        if quota_hit:
            raise HttpError(
                Response({"status": "403"}),
                b'{"error":{"errors":[{"reason":"uploadLimitExceeded"}]}}',
            )
        published.append((media.get_resolution(video), metadata, privacy))
        assert not made_for_kids
        assert (
            abs(media.get_duration(video, stream="v:0") - media.get_duration(video, stream="a:0"))
            <= 2 / media.FPS
        )
        return "abc"

    monkeypatch.setattr(combine, "publish", publish)

    if quota_hit:
        pipeline.main()
    else:
        intro_video.main()
        main_video.main()
        combine.main()
    for name in ("intro_final_video.mp4", "final.mp4"):
        path = drive.files["video"][name]
        assert media.get_resolution(path) == (1080, 1920)
        video_seconds = float(
            media.run(
                [
                    "ffprobe",
                    "-v",
                    "error",
                    "-select_streams",
                    "v:0",
                    "-show_entries",
                    "stream=duration",
                    "-of",
                    "csv=p=0",
                    path,
                ]
            ).stdout.strip()
        )
        # The input's two seconds are measured after decoding away MP3 padding.
        assert video_seconds == pytest.approx(2.0, abs=1 / media.FPS)

    if quota_hit:
        assert combine.PENDING_NAME in drive.files["video"]
        assert drive.files["images"]
    else:
        assert published[0][0] == (1080, 1920)
        assert published[0][1]["tags"] == ["a", "b", "Shorts"]
        assert published[0][2] == "private"
        assert drive.files["images"]
        assert drive.files["video"]
