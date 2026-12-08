"""bizbolt-short: make a captioned 9:16 video on your own machine.

Needs only FFmpeg. No n8n, Google account or API key.
"""

import argparse
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

from bizbolt import media, render, subtitles, timeline

IMAGE_TYPES = {".jpg", ".jpeg", ".png", ".webp"}


def parse_args(argv=None):
    parser = argparse.ArgumentParser(prog="bizbolt-short", description=__doc__.split("\n")[0])
    parser.add_argument("--images", required=True, type=Path, help="folder of images, used by name")
    parser.add_argument("--voice", type=Path, help="voiceover audio file")
    parser.add_argument("--script", type=Path, help="text of the voiceover")
    parser.add_argument("--music", type=Path, help="background music")
    parser.add_argument("-o", "--output", type=Path, default=Path("short.mp4"))
    parser.add_argument(
        "--captions", choices=["script", "whisper", "none"],
        help="default: 'script' if --script is given, otherwise 'whisper'",
    )
    parser.add_argument("--tts-voice", default="en-US-AndrewNeural", help="Edge TTS voice")
    parser.add_argument("--language", default="en", help="Whisper language code")
    parser.add_argument("--whisper-model", default="small")
    args = parser.parse_args(argv)

    if not args.voice and not args.script:
        parser.error("give --voice, or --script to have it read aloud")
    args.captions = args.captions or ("script" if args.script else "whisper")
    if args.captions == "script" and not args.script:
        parser.error("--captions script needs --script")
    for path in (args.voice, args.script, args.music):
        if path and not path.is_file():
            parser.error(f"file not found: {path}")
    if not args.images.is_dir():
        parser.error(f"folder not found: {args.images}")
    return args


def synthesize(script_file, voice, out):
    """Read the script aloud with Edge TTS (needs internet, no key)."""
    if not shutil.which("edge-tts"):
        raise RuntimeError("edge-tts is not installed. Run: pip install edge-tts, or pass --voice")
    command = ["edge-tts", "--voice", voice, "--file", str(script_file), "--write-media", out]
    for attempt in range(3):
        try:
            subprocess.run(command, check=True, timeout=300)
            return out
        except subprocess.SubprocessError:
            if attempt == 2:
                raise RuntimeError("Edge TTS failed three times. Try again or pass --voice") \
                    from None


def make_short(args):
    images = sorted(
        str(p.resolve()) for p in args.images.iterdir() if p.suffix.lower() in IMAGE_TYPES
    )
    if not images:
        raise RuntimeError(f"No images in {args.images}")

    # Load before rendering so a missing install fails in seconds, not minutes.
    model = render.load_whisper(args.whisper_model) if args.captions == "whisper" else None

    with tempfile.TemporaryDirectory() as work:
        if args.voice:
            voice = str(args.voice.resolve())
        else:
            voice = synthesize(args.script, args.tts_voice, f"{work}/voice.mp3")
        video = timeline.slideshow(images, voice, work)

        words = []
        if args.captions == "script":
            text = args.script.read_text(encoding="utf-8")
            words = subtitles.estimate_words(text, media.get_duration(voice))
        elif args.captions == "whisper":
            words = render.transcribe(model, video, work, args.language)
        if words:
            video = render.burn_captions(video, words, work)

        args.output.parent.mkdir(parents=True, exist_ok=True)
        if args.music:
            render.mix_music(video, str(args.music.resolve()), str(args.output.resolve()))
        else:
            shutil.copy(video, args.output)
    return args.output


def main(argv=None):
    args = parse_args(argv)
    if not shutil.which("ffmpeg"):
        sys.exit("FFmpeg is not installed")
    try:
        output = make_short(args)
    except RuntimeError as error:
        sys.exit(str(error))
    print(f"Saved {output}")


if __name__ == "__main__":
    main()
