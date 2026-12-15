"""Validated settings shared by the Python API and the CLI."""

import json
import re
from dataclasses import dataclass
from pathlib import Path

PRESETS = (
    "ultrafast",
    "superfast",
    "veryfast",
    "faster",
    "fast",
    "medium",
    "slow",
    "slower",
    "veryslow",
    "placebo",
)


def integer(name, value, minimum, maximum):
    if type(value) is not int or not minimum <= value <= maximum:
        raise ValueError(f"{name} must be an integer from {minimum} to {maximum}")


@dataclass(frozen=True)
class CaptionStyle:
    """Caption appearance at a reference resolution of 1080 by 1920."""

    font: str = "Arial"
    size: int = 72
    text_color: str = "#FFFFFF"
    highlight_color: str = "#FFFF00"
    outline_color: str = "#000000"
    outline: int = 4
    position: int = 1400
    words_per_caption: int = 4
    fonts_dir: str | Path | None = None

    def __post_init__(self):
        if (
            not isinstance(self.font, str)
            or not self.font.strip()
            or any(c in self.font for c in ",{}\\")
            or not self.font.isprintable()
        ):
            raise ValueError("caption font must be a printable family name without ASS delimiters")
        for name in ("text_color", "highlight_color", "outline_color"):
            value = getattr(self, name)
            if not isinstance(value, str) or not re.fullmatch(r"#[0-9a-fA-F]{6}", value):
                raise ValueError(f"caption {name} must use #RRGGBB")
        integer("caption size", self.size, 12, 300)
        integer("caption outline", self.outline, 0, 30)
        integer("caption position", self.position, 1, 1919)
        integer("words_per_caption", self.words_per_caption, 1, 20)
        if self.fonts_dir is not None:
            if not isinstance(self.fonts_dir, (str, Path)) or not Path(self.fonts_dir).is_dir():
                raise ValueError("caption fonts_dir must be an existing directory")


@dataclass(frozen=True)
class RenderConfig:
    """Vertical video settings. FFmpeg and x264 run on the CPU."""

    height: int = 1920
    preset: str = "fast"
    crf: int = 15
    threads: int = 4
    timeout: int = 600
    caption: CaptionStyle = CaptionStyle()

    def __post_init__(self):
        integer("height", self.height, 160, 1920)
        if self.height % 32:
            raise ValueError("height must be a multiple of 32 for even 9:16 dimensions")
        if self.preset not in PRESETS:
            raise ValueError(f"preset must be one of {', '.join(PRESETS)}")
        integer("crf", self.crf, 0, 51)
        integer("threads", self.threads, 1, 32)
        integer("timeout", self.timeout, 1, 7200)
        if not isinstance(self.caption, CaptionStyle):
            raise ValueError("caption must be a CaptionStyle")

    @property
    def width(self):
        return self.height * 9 // 16

    @classmethod
    def from_file(cls, path):
        """Read JSON configuration. Relative font directories are relative to the file."""
        path = Path(path)
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
            if not isinstance(data, dict):
                raise ValueError("expected a JSON object")
            style = data.pop("caption", {})
            if not isinstance(style, dict):
                raise ValueError("caption must be a JSON object")
            if isinstance(style.get("fonts_dir"), str) and style["fonts_dir"]:
                style["fonts_dir"] = path.parent / style["fonts_dir"]
            return cls(**data, caption=CaptionStyle(**style))
        except (OSError, TypeError, ValueError) as error:
            raise ValueError(f"Invalid render configuration {path}: {error}") from error


DEFAULT_CONFIG = RenderConfig()
