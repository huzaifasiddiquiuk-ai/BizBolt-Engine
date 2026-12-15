"""Public, credential-free rendering API."""

import os
import tempfile
from collections.abc import Iterable
from pathlib import Path

from bizbolt import media, render, subtitles, timeline
from bizbolt.config import DEFAULT_CONFIG, RenderConfig
from bizbolt.subtitles import WordTiming


def _input(path, name):
    try:
        source = Path(path)
    except TypeError:
        raise ValueError(f"{name} must be a file path") from None
    if not source.is_file():
        raise ValueError(f"{name} file does not exist or is not a regular file: {source}")
    return source.resolve()


def render_short(
    images: Iterable[str | Path],
    voice: str | Path,
    output: str | Path,
    *,
    script: str | None = None,
    words: Iterable[WordTiming] | None = None,
    music: str | Path | None = None,
    config: RenderConfig = DEFAULT_CONFIG,
) -> Path:
    """Render ordered images and recorded narration to an MP4 and return its path.

    Supply script text to estimate caption times, or ordered word timings in seconds
    to use exact caption boundaries. Existing output is replaced after success.
    """
    if not isinstance(config, RenderConfig):
        raise ValueError("config must be a RenderConfig")
    if images is None or isinstance(images, (str, Path)):
        raise ValueError("images must be an iterable of ordered local image paths")
    try:
        sources = [_input(image, "Image") for image in images]
    except TypeError:
        raise ValueError("images must be an iterable of ordered local image paths") from None
    if not sources or any(path.suffix.lower() not in media.IMAGE_TYPES for path in sources):
        raise ValueError("Supply at least one image. Accepted extensions are JPG, PNG and WebP")
    narration = _input(voice, "Voiceover")
    soundtrack = _input(music, "Music") if music is not None else None
    if script is not None and (
        words is not None or not isinstance(script, str) or not script.strip()
    ):
        raise ValueError("Supply a nonempty script or word timings")
    try:
        timed = list(words) if words is not None else []
    except TypeError:
        raise ValueError("words must be an iterable of timed caption mappings") from None
    subtitles.validate_words(timed)
    try:
        destination = Path(output)
    except TypeError:
        raise ValueError("output must be an MP4 file path") from None
    if destination.suffix.lower() != ".mp4":
        raise ValueError("Output must have an .mp4 extension")
    if destination.resolve() in {*sources, narration, soundtrack}:
        raise ValueError("Output cannot replace an input file")
    if destination.is_symlink() or (destination.exists() and not destination.is_file()):
        raise ValueError("Output must be a regular file path")
    destination.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix=".bizbolt-", dir=destination.parent) as work:
        pcm = Path(work) / "narration.wav"
        seconds = media.normalize_audio(narration, pcm, config)
        if script is not None:
            timed = subtitles.estimate_words(script, seconds)
        elif timed and timed[-1]["end"] > seconds + 0.01:
            raise ValueError("Caption timings extend past the decoded voiceover")
        video = timeline.render_slideshow(sources, pcm, seconds, work, config)
        if timed:
            video = render.burn_captions(video, timed, work, config=config)
        if soundtrack is not None:
            video = render.mix_music(video, soundtrack, Path(work) / "mixed.mp4", config=config)
        os.replace(video, destination)
    return destination
