"""Karaoke-style ASS subtitles from estimated or supplied word timestamps."""

import math
import unicodedata
from typing import TypedDict

from bizbolt.config import DEFAULT_CONFIG


class WordTiming(TypedDict):
    word: str
    start: float
    end: float


def _groups(words, size):
    group = []
    for word in words:
        if group and (len(group) == size or word["start"] - group[-1]["end"] > 0.5):
            yield group
            group = []
        group.append(word)
    if group:
        yield group


def group_words(words, size=4):
    """Group timed words into (start, end, text) caption chunks."""
    if type(size) is not int or size < 1:
        raise ValueError("Caption group size must be a positive integer")
    return [
        (g[0]["start"], g[-1]["end"], " ".join(w["word"] for w in g)) for g in _groups(words, size)
    ]


def validate_words(words):
    """Validate timing type, order and values before starting FFmpeg."""
    previous = 0.0
    for i, word in enumerate(words, 1):
        try:
            text, start, end = word["word"], word["start"], word["end"]
            valid_times = all(type(t) in (float, int) and math.isfinite(t) for t in (start, end))
            if (
                not isinstance(text, str)
                or not text.strip()
                or not valid_times
                or start < previous
                or end <= start
            ):
                raise ValueError
        except (KeyError, TypeError, ValueError, OverflowError):
            raise ValueError(
                f"Invalid caption word {i}. Supply nonempty text and finite "
                "ascending start/end times in seconds"
            ) from None
        previous = end


def estimate_words(text, duration):
    """Estimate timings from text length when speech timestamps are unavailable."""
    if not math.isfinite(duration) or duration <= 0:
        raise ValueError("Caption duration must be positive and finite")
    tokens = text.split()
    if not tokens:
        return []
    weights = [sum(not unicodedata.combining(c) for c in word) + 2 for word in tokens]
    scale = duration / sum(weights)
    timed, count = [], 0
    for word, weight in zip(tokens, weights, strict=True):
        start = count * scale
        count += weight
        timed.append({"word": word, "start": start, "end": min(count * scale, duration)})
    return timed


def ass_time(seconds):
    total = round(seconds * 100)
    hours, total = divmod(total, 360000)
    minutes, total = divmod(total, 6000)
    secs, centis = divmod(total, 100)
    return f"{hours}:{minutes:02d}:{secs:02d}.{centis:02d}"


def _color(rgb):
    return f"&H00{rgb[5:7]}{rgb[3:5]}{rgb[1:3]}".upper()


def _header(style):
    return (
        "[Script Info]\nScriptType: v4.00+\nPlayResX: 1080\nPlayResY: 1920\nWrapStyle: 0\n\n"
        "[V4+ Styles]\n"
        "Format: Name,Fontname,Fontsize,PrimaryColour,SecondaryColour,OutlineColour,BackColour,"
        "Bold,Italic,Underline,Strikeout,ScaleX,ScaleY,Spacing,Angle,BorderStyle,Outline,Shadow,"
        "Alignment,MarginL,MarginR,MarginV,Encoding\n"
        f"Style: Default,{style.font},{style.size},{_color(style.highlight_color)},"
        f"{_color(style.text_color)},{_color(style.outline_color)},&HAA000000,"
        f"-1,0,0,0,100,100,0,0,1,{style.outline},2,2,60,60,120,1\n\n"
        "[Events]\nFormat: Layer,Start,End,Style,Name,MarginL,MarginR,MarginV,Effect,Text\n"
    )


def build_word_ass(words, style=DEFAULT_CONFIG.caption):
    """Use each word's real onset and duration, with centisecond ASS precision."""
    words = list(words)
    validate_words(words)
    lines = [_header(style)]
    for group in _groups(words, style.words_per_caption):
        start, end = group[0]["start"], group[-1]["end"]
        base = round(start * 100)
        if round(end * 100) <= base:
            end = (base + 1) / 100
        parts, previous = [], base
        for word in group:
            onset = round(word["start"] * 100)
            until = round(word["end"] * 100)
            # Keep line breaks and override syntax out of the ASS event.
            value = " ".join(word["word"].split()).translate(str.maketrans("{}\\", "()/"))
            jump = f"\\kt{onset - base}" if onset != previous else ""
            parts.append(f"{{{jump}\\k{until - onset}}}{value}")
            previous = until
        karaoke = " ".join(parts)
        lines.append(
            f"Dialogue: 0,{ass_time(start)},{ass_time(end)},Default,,0,0,0,,"
            f"{{\\an5\\pos(540,{style.position})}}{karaoke}\n"
        )
    return "".join(lines)


def build_ass(chunks):
    """Build ASS from legacy (start, end, text) caption chunks."""
    words = []
    for start, end, text in chunks:
        tokens = text.split()
        for i, token in enumerate(tokens):
            step = (end - start) / len(tokens)
            words.append(
                {
                    "word": token,
                    "start": start + i * step,
                    "end": end if i == len(tokens) - 1 else start + (i + 1) * step,
                }
            )
    return build_word_ass(words)
