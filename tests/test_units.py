from contextlib import nullcontext
from unittest.mock import MagicMock

import pytest

from bizbolt import media, subtitles
from bizbolt.drive import Drive


@pytest.mark.parametrize("seconds,clips", [(6.0, 1), (31.37, 7), (75.0, 24)])
@pytest.mark.parametrize("overlap", [0, 12])
def test_timeline_matches_audio(seconds, clips, overlap):
    frames = media.clip_frames(seconds, clips, overlap)
    assert len(frames) == clips
    assert sum(frames) - overlap * (clips - 1) == round(seconds * media.FPS)


def test_timeline_needs_an_image():
    with pytest.raises(ValueError):
        media.clip_frames(5, 0)


def test_ass_time_rolls_over_cleanly():
    assert subtitles.ass_time(59.999) == "0:01:00.00"
    assert subtitles.ass_time(3661.5) == "1:01:01.50"


def test_words_are_grouped_and_timed():
    words = [{"word": f"w{i}", "start": i, "end": i + 1} for i in range(6)]
    chunks = subtitles.group_words(words)
    assert chunks == [(0, 4, "w0 w1 w2 w3"), (4, 6, "w4 w5")]
    assert "{\\k100}w0 {\\k100}w1" in subtitles.build_ass(chunks)


def test_drive_escapes_quotes_in_names():
    service = MagicMock()
    service.files().list().execute.return_value = {"files": []}
    drive = Drive(lambda: nullcontext(service), "root")
    drive.find("it's", "root")
    assert "name='it\\'s'" in service.files().list.call_args.kwargs["q"]
    with pytest.raises(FileNotFoundError):
        drive.folder_id("missing")
