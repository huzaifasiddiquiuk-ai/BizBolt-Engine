from contextlib import nullcontext
from unittest.mock import MagicMock

import pytest
from googleapiclient.errors import HttpError
from httplib2 import Response

from bizbolt import assets
from bizbolt import publish as combine
from bizbolt.cloud import CloudConfig, pipeline_lock
from bizbolt.drive import Drive, _credentials, finish_upload


def test_cloud_defaults_and_explicit_opt_in():
    default = CloudConfig.from_env({})
    assert default.privacy == "private"
    assert not default.cleanup
    enabled = CloudConfig.from_env(
        {
            "YOUTUBE_PRIVACY": "unlisted",
            "BIZBOLT_CLEANUP": "true",
            "WHISPER_LANGUAGE": "auto",
            "YOUTUBE_MADE_FOR_KIDS": "true",
        }
    )
    assert enabled.cleanup and enabled.language is None and enabled.made_for_kids
    assert enabled.privacy == "unlisted"


@pytest.mark.parametrize(
    "env",
    [
        {"YOUTUBE_PRIVACY": "anyone"},
        {"BIZBOLT_CLEANUP": "maybe"},
        {"N8N_CLEANUP_WEBHOOK": "http://example.org/example"},
        {"YOUTUBE_MADE_FOR_KIDS": "0"},
    ],
)
def test_cloud_rejects_bad_settings(env):
    with pytest.raises(ValueError):
        CloudConfig.from_env(env)


def test_credentials_errors_do_not_echo_values():
    with pytest.raises(ValueError) as error:
        _credentials(
            {
                "DRIVE_CREDENTIALS": "invalid confidential document",
                "YOUTUBE_TOKEN": "invalid confidential token",
            }
        )
    assert "DRIVE_CREDENTIALS" in str(error.value)
    assert "confidential" not in str(error.value)
    assert error.value.__cause__ is None


def test_drive_upload_updates_without_deleting(tmp_path):
    video = tmp_path / "movie.mp4"
    video.write_bytes(b"media")
    service = MagicMock()
    files = service.files()
    item = {"id": "old", "mimeType": "video/mp4"}
    files.list.return_value.execute.return_value = {"files": [item]}
    request = files.update.return_value
    request.next_chunk.side_effect = [OSError("interrupted"), (None, {"id": "old"})]
    drive = Drive(lambda: nullcontext(service), "root")
    with pytest.raises(OSError):
        drive.upload(video, "movie.mp4", "video")
    files.create.assert_not_called()
    files.delete.assert_not_called()
    assert drive.upload(video, "movie.mp4", "video") == "old"
    assert files.update.call_args.kwargs["fileId"] == "old"
    assert files.update.call_args.kwargs["media_body"].stream().closed


def test_resumable_upload_uses_same_request_and_is_bounded():
    request = MagicMock()
    request.next_chunk.side_effect = [(None, None), (None, {"id": "ok"})]
    assert finish_upload(request) == {"id": "ok"}
    assert request.next_chunk.call_count == 2
    request.reset_mock(side_effect=True)
    request.next_chunk.return_value = (None, None)
    with pytest.raises(RuntimeError, match="chunk limit"):
        finish_upload(request)
    assert request.next_chunk.call_count == 128
    assert request.next_chunk.call_args.kwargs == {"num_retries": 2}


def test_drive_run_folder_must_be_under_project():
    service = MagicMock()
    run = {
        "parents": ["other"],
        "name": "bizbolt-run-1",
        "mimeType": "application/vnd.google-apps.folder",
    }
    service.files().get.return_value.execute.return_value = run
    drive = Drive(lambda: nullcontext(service), "project")
    with pytest.raises(ValueError, match="under MAIN_FOLDER_ID"):
        drive.select_run("drive-folder-id")
    run["parents"] = ["project"]
    scoped = drive.select_run("drive-folder-id")
    assert (scoped.root_id, scoped.project_id) == ("drive-folder-id", "project")


def test_drive_images_use_safe_local_names_and_deduplicate(tmp_path):
    drive = MagicMock()
    drive.list_files.return_value = [
        {"name": "../../voice.png", "id": "new"},
        {"name": "../../voice.png", "id": "old"},
        {"name": "'a .jpg", "id": "second"},
    ]
    assert assets.download_images(drive, "images", tmp_path) == [
        tmp_path / "source_000.jpg",
        tmp_path / "source_001.png",
    ]
    assert [call.args[0] for call in drive.download.call_args_list] == ["second", "new"]


def test_lock_releases_when_a_stage_fails(tmp_path):
    with pytest.raises(ValueError, match="stage failed"):
        with pipeline_lock("shared-project", tmp_path):
            with pytest.raises(RuntimeError, match="pipeline is active"):
                with pipeline_lock("shared-project", tmp_path):
                    pytest.fail("acquired overlapping lock")
            raise ValueError("stage failed")
    with pipeline_lock("shared-project", tmp_path):
        pass


def test_youtube_upload_body_is_private_by_default(tmp_path):
    path = tmp_path / "video.mp4"
    path.touch()
    youtube = MagicMock()
    insert = youtube.videos().insert
    insert.return_value.next_chunk.return_value = (None, {"id": "video-id"})
    assert combine.publish(youtube, path, {"title": "Title"}) == "video-id"
    assert insert.call_args.kwargs["body"]["status"] == {
        "privacyStatus": "private",
        "selfDeclaredMadeForKids": False,
    }


@pytest.mark.parametrize("cleanup", [False, True])
def test_pipeline_snapshots_cleanup_only_with_opt_in(monkeypatch, tmp_path, cleanup):
    drive = MagicMock(project_id="project", root_id="run")
    drive.find.return_value = []
    monkeypatch.setattr(combine, "fetch_inputs", lambda *a: ({}, {}))
    monkeypatch.setattr(combine, "render", lambda *a: tmp_path / "video.mp4")
    monkeypatch.setattr(combine, "publish", lambda *a: "video-id")
    candidates = MagicMock(return_value=["one", "two"])
    monkeypatch.setattr(combine, "cleanup_candidates", candidates)
    combine.run_pipeline(drive, nullcontext, CloudConfig(cleanup=cleanup), tmp_path)
    assert candidates.called == cleanup
    assert drive.trash.call_count == (2 if cleanup else 0)
    assert [call.args[1] for call in drive.upload.call_args_list] == [
        combine.ATTEMPT_NAME,
        combine.PUBLISHED_NAME,
    ]


def test_pipeline_keeps_output_and_does_not_retry_ambiguous_upload(monkeypatch, tmp_path):
    drive = MagicMock(project_id="project", root_id="run")
    stored = set()
    drive.find.side_effect = lambda name, _: [name] if name in stored else []
    drive.upload.side_effect = lambda path, name, *a, **k: stored.add(name)
    monkeypatch.setattr(combine, "fetch_inputs", lambda *a: ({}, {}))
    monkeypatch.setattr(combine, "render", lambda *a: tmp_path / "video.mp4")
    publish = MagicMock(side_effect=HttpError(Response({"status": "503"}), b"{}"))
    monkeypatch.setattr(combine, "publish", publish)
    with pytest.raises(HttpError):
        combine.run_pipeline(drive, nullcontext, CloudConfig(), tmp_path)
    assert stored == {combine.ATTEMPT_NAME, combine.PENDING_NAME}
    drive.trash.assert_not_called()
    with pytest.raises(RuntimeError, match="previous upload attempt"):
        combine.run_pipeline(drive, nullcontext, CloudConfig(), tmp_path)
    assert publish.call_count == 1
