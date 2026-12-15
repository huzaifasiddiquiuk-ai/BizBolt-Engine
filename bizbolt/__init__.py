"""Render captioned vertical videos with FFmpeg."""

from bizbolt.api import render_short
from bizbolt.config import CaptionStyle, RenderConfig
from bizbolt.subtitles import WordTiming

__version__ = "1.1.0"
__all__ = ["CaptionStyle", "RenderConfig", "WordTiming", "render_short"]
