"""Karaoke-style ASS subtitles from word timestamps."""

HEADER = (
    "[Script Info]\n"
    "ScriptType: v4.00+\n"
    "PlayResX: 1080\n"
    "PlayResY: 1920\n"
    "WrapStyle: 0\n\n"
    "[V4+ Styles]\n"
    "Format: Name,Fontname,Fontsize,PrimaryColour,SecondaryColour,"
    "OutlineColour,BackColour,Bold,Italic,Underline,Strikeout,"
    "ScaleX,ScaleY,Spacing,Angle,BorderStyle,Outline,Shadow,"
    "Alignment,MarginL,MarginR,MarginV,Encoding\n"
    "Style: Default,Arial,72,&H00FFFFFF,&H0000FFFF,&H00000000,"
    "&HAA000000,-1,0,0,0,100,100,2,0,1,4,2,2,60,60,120,1\n\n"
    "[Events]\n"
    "Format: Layer,Start,End,Style,Name,MarginL,MarginR,MarginV,Effect,Text\n"
)


def group_words(words, size=4):
    """Group timed words into (start, end, text) caption chunks."""
    chunks = []
    for i in range(0, len(words), size):
        group = words[i:i + size]
        text = " ".join(w["word"] for w in group)
        chunks.append((group[0]["start"], group[-1]["end"], text))
    return chunks


def estimate_words(text, duration):
    """Approximate word timings from the script, weighted by word length.

    A lightweight alternative to Whisper when the script is already known.
    """
    words = text.split()
    if not words:
        return []
    weights = [len(w) + 2 for w in words]
    scale = duration / sum(weights)
    timed, clock = [], 0.0
    for word, weight in zip(words, weights, strict=True):
        timed.append({"word": word, "start": clock, "end": clock + weight * scale})
        clock += weight * scale
    return timed


def ass_time(seconds):
    total = round(seconds * 100)
    hours, total = divmod(total, 360000)
    minutes, total = divmod(total, 6000)
    secs, centis = divmod(total, 100)
    return f"{hours}:{minutes:02d}:{secs:02d}.{centis:02d}"


def build_ass(chunks):
    lines = [HEADER]
    for start, end, text in chunks:
        words = text.replace("{", "(").replace("}", ")").replace("\\", "/").split()
        if not words:
            continue
        duration = max(1, int((end - start) * 100))
        per_word = max(1, duration // len(words))
        timings = [per_word] * (len(words) - 1)
        timings.append(max(1, duration - sum(timings)))
        karaoke = " ".join(f"{{\\k{k}}}{w}" for k, w in zip(timings, words, strict=True))
        lines.append(
            f"Dialogue: 0,{ass_time(start)},{ass_time(end)},"
            f"Default,,0,0,0,,{{\\an5\\pos(540,1400)}}{karaoke}\n"
        )
    return "".join(lines)
