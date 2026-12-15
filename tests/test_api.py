import json
import shutil
import subprocess
from pathlib import Path

import pytest

from bizbolt import CaptionStyle, RenderConfig, media, render_short, subtitles

FFMPEG = pytest.mark.skipif(
    not (shutil.which("ffmpeg") and shutil.which("ffprobe")), reason="FFmpeg not installed"
)
LOW = RenderConfig(height=320, preset="veryfast", threads=2)


@pytest.fixture
def inputs(tmp_path):
    # Keep a literal percent pattern in the source path.
    folder = tmp_path / "entrée ' %d"
    folder.mkdir()
    image, voice = folder / "noir %d.png", folder / "voice.wav"
    media.run(
        [
            "ffmpeg",
            "-f",
            "lavfi",
            "-i",
            "color=c=black:s=80x120",
            "-frames:v",
            "1",
            "-update",
            "1",
            str(image),
        ]
    )
    media.run(["ffmpeg", "-f", "lavfi", "-i", "sine=sample_rate=48000:duration=0.737", str(voice)])
    return image, voice


@FFMPEG
@pytest.mark.parametrize("count", [1, 5, 12, 20])
def test_render_preserves_stream_timing_with_short_clips(tmp_path, inputs, count):
    image, voice = inputs
    if count == 1:
        # The cloud producer can store PNG bytes under a JPEG name.
        image = image.rename(image.with_suffix(".jpg"))
    output = tmp_path / f"result-{count}.mp4"
    assert render_short([image] * count, voice, output, config=LOW) == output
    assert media.get_resolution(output) == (180, 320)
    frames = media.get_duration(output, stream="v:0")
    audio = media.get_duration(output, stream="a:0")
    assert audio == pytest.approx(0.737, abs=0.001)
    assert frames == pytest.approx(23 / 30, abs=0.0001)
    assert 0 <= frames - audio <= 1 / media.FPS


@FFMPEG
@pytest.mark.parametrize(
    ("family", "text"), [("Noto Sans Devanagari", "नमस्ते"), ("Noto Sans Arabic", "مَرْحَبًا")]
)
def test_multilingual_captions_have_visible_glyphs(tmp_path, inputs, family, text):
    if not shutil.which("fc-match"):
        pytest.skip("Fontconfig CLI is unavailable")
    match = subprocess.check_output(["fc-match", "-f", "%{family}\n", family], text=True)
    if family not in match:
        pytest.skip(f"{family} is unavailable")
    font = subprocess.check_output(["fc-match", "-f", "%{file}", family], text=True)
    directory = tmp_path / "fonts ' [custom]"
    directory.mkdir()
    shutil.copyfile(font, directory / Path(font).name)
    style = CaptionStyle(font=family, size=120, fonts_dir=directory)
    config = RenderConfig(height=320, caption=style)
    output = tmp_path / "text.mp4"
    image, voice = inputs
    render_short(
        [image], voice, output, words=[{"word": text, "start": 0.2, "end": 0.6}], config=config
    )
    frames = {}
    for time in ("0.1", "0.4", "0.7"):
        args = [
            "ffmpeg",
            "-v",
            "error",
            "-ss",
            time,
            "-i",
            str(output),
            "-frames:v",
            "1",
            "-threads",
            "1",
            "-f",
            "rawvideo",
            "-pix_fmt",
            "gray",
            "pipe:1",
        ]
        frames[time] = subprocess.check_output(args)
    assert len(frames["0.4"]) == 180 * 320
    assert sum(pixel > 175 for pixel in frames["0.4"]) > 20
    assert max(frames["0.1"]) < 175
    assert max(frames["0.7"]) < 175


@FFMPEG
@pytest.mark.parametrize("bad_input", ["voice", "image", "music", "long-caption"])
def test_failed_render_preserves_existing_output(tmp_path, inputs, bad_input):
    image, voice = inputs
    output = tmp_path / "existing.mp4"
    output.write_bytes(b"existing output")
    invalid = tmp_path / "bad.wav"
    invalid.write_text("unusable media", encoding="utf-8")
    music, words = None, None
    if bad_input == "music":
        music = invalid
    elif bad_input == "voice":
        voice = invalid
    elif bad_input == "image":
        image = invalid.with_suffix(".png")
        image.write_bytes(b"invalid PNG")
    else:
        words = [{"word": "past end", "start": 0, "end": 5}]
    with pytest.raises((ValueError, RuntimeError), match="failed|extend past|Unsupported image"):
        render_short([image], voice, output, music=music, words=words, config=LOW)
    assert output.read_bytes() == b"existing output"
    assert not list(tmp_path.glob(".bizbolt-*"))


@pytest.mark.parametrize(
    "words",
    [
        [{"word": "{x}", "start": 1, "end": 0}],
        [{"word": "word", "start": False, "end": 1}],
        [{"word": "word", "start": 0, "end": float("inf")}],
        [{"word": "word", "start": 0, "end": 1}, {"word": "next", "start": 0.7, "end": 2}],
        [{"word": "word", "start": 0}],
        [{"word": "  ", "start": 0, "end": 1}],
    ],
)
def test_malformed_word_timings_are_rejected(words):
    with pytest.raises(ValueError, match="Invalid caption word"):
        subtitles.build_word_ass(words)


def test_caption_timing_and_ass_injection():
    words = [
        {"word": "नमस्ते", "start": 0.1, "end": 0.23},
        {"word": "مرحبا", "start": 0.30, "end": 0.73},
        {"word": "{\\pos(0,0)}\nnext", "start": 2, "end": 2.5},
    ]
    ass = subtitles.build_word_ass(words, CaptionStyle(font="Noto Sans", highlight_color="#112233"))
    assert r"{\k13}नमस्ते {\kt20\k43}مرحبا" in ass
    assert ass.count("Dialogue: ") == 2
    assert "0:00:00.10,0:00:00.73" in ass
    assert "&H00332211" in ass
    assert r"\pos(0,0)" not in ass
    assert ass.endswith("(/pos(0,0)) next\n")


@pytest.mark.parametrize(
    "settings",
    [
        {"height": 319},
        {"threads": True},
        {"timeout": 0},
        {"preset": "gpu"},
        {"crf": 52},
        {"unknown": True},
        {"caption": []},
        {"caption": {"font": "Sans,Inj"}},
        {"caption": {"text_color": "#BAD"}},
        {"caption": {"fonts_dir": "missing"}},
    ],
)
def test_invalid_render_configuration(tmp_path, settings):
    path = tmp_path / "settings.json"
    path.write_text(json.dumps(settings), "utf-8")
    with pytest.raises(ValueError, match="Invalid render configuration"):
        RenderConfig.from_file(path)


def test_configuration_resolves_relative_fonts(tmp_path):
    path = tmp_path / "settings.json"
    fonts = tmp_path / "type"
    fonts.mkdir()
    path.write_text('{"height": 640, "caption": {"fonts_dir": "type"}}', "utf-8")
    config = RenderConfig.from_file(path)
    assert config.caption.fonts_dir == fonts
    assert config.width == 360


def test_media_timeout_and_too_many_images(monkeypatch):
    def timeout(*args, **kwargs):
        raise subprocess.TimeoutExpired(args[0], kwargs["timeout"])

    monkeypatch.setattr(media.subprocess, "run", timeout)
    with pytest.raises(RuntimeError, match="timed out after 2 seconds"):
        media.run(["ffmpeg"], "Test encode", timeout=2)
    with pytest.raises(ValueError, match="too short"):
        media.clip_frames(0.01, 3, cover=True)
