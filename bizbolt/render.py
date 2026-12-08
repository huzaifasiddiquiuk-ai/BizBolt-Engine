"""Captions and music."""

import os

from bizbolt import media, subtitles


def load_whisper(name):
    try:
        import whisper  # imported late: it is large and optional
    except ImportError as error:
        raise RuntimeError(
            "Whisper is not installed. Run: pip install openai-whisper"
        ) from error
    return whisper.load_model(name)


def transcribe(model, video, work, language="en"):
    """Word timestamps for the speech in a video."""
    audio = os.path.join(work, "speech.mp3")
    media.run(["ffmpeg", "-y", "-i", video, "-vn", "-q:a", "0", audio], "Extracting audio")
    result = model.transcribe(audio, word_timestamps=True, language=language)
    return [
        {"word": w["word"].strip(), "start": w["start"], "end": w["end"]}
        for segment in result["segments"]
        for w in segment.get("words", [])
        if w["word"].strip()
    ]


def burn_captions(video, words, work, name="captions"):
    ass = os.path.join(work, f"{name}.ass")
    with open(ass, "w", encoding="utf-8") as handle:
        handle.write(subtitles.build_ass(subtitles.group_words(words)))
    output = os.path.join(work, f"{name}_subbed.mp4")
    # A bare file name avoids escaping problems with drive letters and colons.
    media.run(
        ["ffmpeg", "-y", "-i", os.path.abspath(video), "-vf", f"ass={name}.ass", *media.X264,
         "-c:a", "aac", "-b:a", "320k", "-pix_fmt", "yuv420p", os.path.abspath(output)],
        f"Burning {name}",
        cwd=work,
    )
    return output


def mix_music(video, music, output, start=0):
    """Put looping background music under the voice at low volume."""
    mix = (
        f"[1:a]volume=0.10,atrim=0:{media.get_duration(video)},asetpts=PTS-STARTPTS[music];"
        "[0:a][music]amix=inputs=2:duration=first:dropout_transition=3[aout]"
    )
    media.run(
        ["ffmpeg", "-y", "-i", video, "-stream_loop", "-1", "-ss", str(start), "-i", music,
         "-filter_complex", mix, "-map", "0:v", "-map", "[aout]", "-c:v", "copy",
         "-c:a", "aac", "-b:a", "320k", "-movflags", "+faststart", output],
        "Mixing music",
    )
    return output
