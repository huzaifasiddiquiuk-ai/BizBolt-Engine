"""Local FFmpeg captions and music. Whisper is an optional adapter."""

import re
import shutil
from pathlib import Path

from bizbolt import media, subtitles
from bizbolt.config import DEFAULT_CONFIG


def load_whisper(name):
    try:
        import whisper
    except ImportError as error:
        raise RuntimeError(
            "Whisper is missing. Install bizbolt-engine[whisper] or choose another caption mode"
        ) from error
    if name not in whisper.available_models():
        raise ValueError(f"Unknown Whisper model: {name}")
    return whisper.load_model(name, device="cpu")


def transcribe(model, source, work, language="en", config=DEFAULT_CONFIG):
    """Transcribe audio with word times, using PCM to avoid extra MP3 padding."""
    audio = Path(work) / "speech.wav"
    media.ffmpeg(
        [
            *media.local_input(source, media.AUDIO_FORMATS),
            "-map",
            "0:a:0",
            "-ar",
            "16000",
            "-ac",
            "1",
            "-c:a",
            "pcm_s16le",
            str(audio),
        ],
        "Extracting speech",
        config,
    )
    try:
        result = model.transcribe(str(audio), word_timestamps=True, language=language, fp16=False)
    except (ValueError, RuntimeError) as error:
        raise RuntimeError(f"Whisper transcription failed: {error}") from error
    duration = media.get_duration(audio, stream="a:0", config=config)
    words, end = [], 0.0
    for segment in result["segments"]:
        for word in segment.get("words", []):
            value = word["word"].strip()
            start, stop = max(end, word["start"]), min(duration, word["end"])
            if value and stop > start:
                words.append({"word": value, "start": start, "end": stop})
                end = stop
    return words


def burn_captions(video, words, work, name="captions", config=DEFAULT_CONFIG, *, scale=False):
    if not re.fullmatch(r"[a-zA-Z0-9_]+", name):
        raise ValueError("Caption filename must contain only letters, numbers or underscores")
    work = Path(work).resolve()
    filters = []
    if scale:
        w, h = config.width, config.height
        filters.append(
            f"scale={w}:{h}:force_original_aspect_ratio=increase:flags=lanczos,"
            f"crop={w}:{h},setsar=1,fps={media.FPS}"
        )
    if words:
        ass = work / f"{name}.ass"
        ass.write_text(subtitles.build_word_ass(words, config.caption), encoding="utf-8")
        # Use a generated relative path inside the filter to avoid filter escaping.
        caption_filter = f"ass={ass.name}"
        if config.caption.fonts_dir is not None:
            fonts = work / "caption_fonts"
            fonts.mkdir(exist_ok=True)
            for i, file in enumerate(Path(config.caption.fonts_dir).iterdir()):
                if file.is_file() and file.suffix.lower() in {".ttf", ".otf", ".ttc"}:
                    shutil.copyfile(file, fonts / f"font_{i}{file.suffix.lower()}")
            caption_filter += ":fontsdir=caption_fonts"
        filters.append(caption_filter)
    if not filters:
        return video
    output = work / f"{name}_subbed.mp4"
    media.ffmpeg(
        [
            *media.local_input(video, media.AUDIO_FORMATS),
            "-vf",
            ",".join(filters),
            *media.x264(config),
            "-map",
            "0:v:0",
            "-map",
            "0:a:0",
            "-c:a",
            "copy",
            "-pix_fmt",
            "yuv420p",
            "-movflags",
            "+faststart",
            str(output),
        ],
        f"Rendering {name} captions",
        config,
        cwd=work,
    )
    return str(output)


def mix_music(video, music, output, start=0, config=DEFAULT_CONFIG):
    """Loop quiet background music and preserve the duration and level of narration."""
    music_path = Path(music).resolve()
    source = [*media.local_input(video, media.AUDIO_FORMATS), "-stream_loop", "-1"]
    if start:
        start %= media.get_duration(music_path, config=config)
        source.extend(["-ss", str(start)])
    mix = (
        "[0:a:0]volume=0.90[voice];[1:a:0]volume=0.10[music];"
        "[voice][music]amix=inputs=2:duration=first:normalize=0[aout]"
    )
    media.ffmpeg(
        [
            *source,
            *media.local_input(music_path, media.AUDIO_FORMATS),
            "-filter_complex",
            mix,
            "-map",
            "0:v:0",
            "-map",
            "[aout]",
            "-c:v",
            "copy",
            "-c:a",
            "aac",
            "-b:a",
            "320k",
            "-movflags",
            "+faststart",
            str(output),
        ],
        "Mixing music",
        config,
    )
    return output
