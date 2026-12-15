"""Make a captioned 9:16 video on your own machine."""

import argparse
import json
import logging
import shutil
import subprocess
import tempfile
import time
from pathlib import Path

from bizbolt import media, render, render_short
from bizbolt.config import DEFAULT_CONFIG, RenderConfig


def parse_args(argv=None):
    parser = argparse.ArgumentParser(prog="bizbolt-short", description=__doc__)
    parser.add_argument("--images", required=True, type=Path, help="folder of images, used by name")
    parser.add_argument("--voice", type=Path, help="voiceover audio file")
    parser.add_argument("--script", type=Path, help="UTF-8 text of the voiceover")
    parser.add_argument("--music", type=Path, help="background music")
    parser.add_argument("-o", "--output", type=Path, default=Path("short.mp4"), help="output MP4")
    parser.add_argument(
        "--captions",
        choices=["script", "whisper", "none"],
        help="defaults to script when --script is present, otherwise whisper",
    )
    parser.add_argument(
        "--tts-voice",
        default="en-US-AndrewNeural",
        help="Edge TTS voice when no recording is provided",
    )
    parser.add_argument("--language", default="en", help="Whisper language code or auto")
    parser.add_argument("--whisper-model", default="small", help="Whisper model name")
    parser.add_argument("--config", type=Path, help="JSON file with render and caption settings")
    parser.add_argument(
        "--log-format",
        choices=["text", "json"],
        default="text",
        help="format of progress and error logs on stderr",
    )
    args = parser.parse_args(argv)
    if not args.voice and not args.script:
        parser.error("give --voice, or --script to have it read aloud")
    args.captions = args.captions or ("script" if args.script else "whisper")
    if args.captions == "script" and not args.script:
        parser.error("--captions script needs --script")
    for path in (args.voice, args.script, args.music, args.config):
        if path and not path.is_file():
            parser.error(f"file not found: {path}")
    if not args.images.is_dir():
        parser.error(f"folder not found: {args.images}")
    return args


def synthesize(script_file, voice, out):
    """Read a UTF-8 script aloud through Edge TTS."""
    if not shutil.which("edge-tts"):
        raise RuntimeError("Edge TTS is missing. Install bizbolt-engine[tts] or pass --voice")
    command = [
        "edge-tts",
        f"--voice={voice}",
        "--file",
        str(script_file),
        "--write-media",
        str(out),
    ]
    for attempt in range(3):
        try:
            subprocess.run(
                command,
                check=True,
                timeout=120,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )
            return out
        except subprocess.SubprocessError:
            if attempt == 2:
                raise RuntimeError(
                    "Edge TTS failed three times. Check the connection and voice "
                    "name or pass --voice"
                ) from None
            time.sleep(2**attempt)


def make_short(args):
    images = sorted(
        p for p in args.images.iterdir() if p.is_file() and p.suffix.lower() in media.IMAGE_TYPES
    )
    if not images:
        raise ValueError(f"No supported images in {args.images}")
    config = RenderConfig.from_file(args.config) if args.config else DEFAULT_CONFIG
    script = args.script.read_text(encoding="utf-8") if args.script else None
    if script is not None and not script.strip() and (not args.voice or args.captions == "script"):
        raise ValueError("The script file is empty")
    model = render.load_whisper(args.whisper_model) if args.captions == "whisper" else None
    with tempfile.TemporaryDirectory(prefix="bizbolt-voice-") as work:
        voice = args.voice or synthesize(args.script, args.tts_voice, Path(work) / "voice.mp3")
        language = None if args.language == "auto" else args.language
        words = render.transcribe(model, voice, work, language, config) if model else None
        return render_short(
            images,
            voice,
            args.output,
            music=args.music,
            config=config,
            script=script if args.captions == "script" else None,
            words=words,
        )


class JsonFormatter(logging.Formatter):
    def format(self, record):
        data = {"level": record.levelname, "logger": record.name, "message": record.getMessage()}
        if hasattr(record, "stage"):
            data["stage"] = record.stage
        return json.dumps(data, ensure_ascii=False)


def main(argv=None):
    args = parse_args(argv)
    handler = logging.StreamHandler()
    if args.log_format == "json":
        handler.setFormatter(JsonFormatter())
    logger = logging.getLogger("bizbolt")
    previous_level = logger.level
    logger.addHandler(handler)
    logger.setLevel(logging.INFO)
    try:
        if not shutil.which("ffmpeg") or not shutil.which("ffprobe"):
            raise RuntimeError("Install FFmpeg with ffprobe and add both programs to PATH")
        output = make_short(args)
    except (RuntimeError, ValueError, OSError) as error:
        logger.error("%s", error)
        raise SystemExit(1) from None
    finally:
        logger.removeHandler(handler)
        logger.setLevel(previous_level)
    print(f"Saved {output}")


if __name__ == "__main__":
    main()
