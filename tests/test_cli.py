import shutil
import subprocess
import sys

import pytest

from bizbolt import cli, media, subtitles

needs_ffmpeg = pytest.mark.skipif(
    not (shutil.which("ffmpeg") and shutil.which("ffprobe")), reason="FFmpeg not installed"
)


def test_estimated_words_cover_the_whole_voiceover():
    words = subtitles.estimate_words("one two three", 6.0)
    assert [w["word"] for w in words] == ["one", "two", "three"]
    assert words[0]["start"] == 0
    assert words[-1]["end"] == pytest.approx(6.0)
    assert subtitles.estimate_words("  ", 6.0) == []


def test_caption_text_cannot_inject_ass_markup():
    ass = subtitles.build_ass([(0, 1, "{\\b1}hi")])
    assert "{\\b1}" not in ass


@pytest.mark.parametrize("argv", [[], ["--images", "."], ["--images", ".", "--voice", "no.mp3"]])
def test_bad_arguments_are_rejected(argv):
    with pytest.raises(SystemExit):
        cli.parse_args(argv)


def test_missing_whisper_fails_before_rendering(tmp_path, monkeypatch):
    (tmp_path / "a.png").write_bytes(b"x")
    voice = tmp_path / "v.mp3"
    voice.write_bytes(b"x")
    monkeypatch.setitem(sys.modules, "whisper", None)
    monkeypatch.setattr(cli, "render_short", lambda *a, **k: pytest.fail("rendered"))
    args = cli.parse_args(["--images", str(tmp_path), "--voice", str(voice)])
    with pytest.raises(RuntimeError, match="Whisper"):
        cli.make_short(args)


@needs_ffmpeg
def test_makes_a_short_without_any_account(tmp_path):
    images = tmp_path / "images"
    images.mkdir()
    for i, size in enumerate(["640x360", "300x900"]):
        subprocess.run(
            [
                "ffmpeg",
                "-v",
                "error",
                "-f",
                "lavfi",
                "-i",
                f"testsrc=s={size}",
                "-frames:v",
                "1",
                str(images / f"{i}.png"),
            ],
            check=True,
        )
    voice, music = tmp_path / "voice.mp3", tmp_path / "music.mp3"
    for path, seconds in ((voice, 3), (music, 1)):  # music shorter than the voice loops
        subprocess.run(
            ["ffmpeg", "-v", "error", "-f", "lavfi", "-i", f"sine=duration={seconds}", str(path)],
            check=True,
        )
    script = tmp_path / "script.txt"
    script.write_text("A short test of the command line tool.", encoding="utf-8")
    output = tmp_path / "out" / "short.mp4"

    cli.main(
        [
            "--images",
            str(images),
            "--voice",
            str(voice),
            "--script",
            str(script),
            "--music",
            str(music),
            "-o",
            str(output),
        ]
    )

    assert media.get_resolution(str(output)) == (1080, 1920)
    assert media.get_duration(str(output)) == pytest.approx(3.0, abs=0.2)
