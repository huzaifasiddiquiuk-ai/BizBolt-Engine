"""Run the whole render pipeline on sample inputs, without n8n, Drive or YouTube."""

import shutil
import subprocess
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import combine  # noqa: E402
import intro_video  # noqa: E402
import main_video  # noqa: E402
from tests.test_pipeline import FakeDrive  # noqa: E402

HOOK = "Your brain deletes most of what you see. And you never notice."
MAIN = (
    "Every second, your eyes collect far more detail than you can think about. "
    "So your brain keeps what seems useful, and quietly fills in the rest. "
    "That is why you can look straight at your keys and still miss them. "
    "Next time, slow down and look again."
)
COLORS = ["#1d3557", "#e63946", "#2a9d8f", "#6a4c93", "#f4a261", "#264653"]


def ffmpeg(*args):
    subprocess.run(["ffmpeg", "-v", "error", "-y", *args], check=True)


def speak(text, out):
    try:
        subprocess.run(
            ["edge-tts", "--voice", "en-US-AndrewNeural", "--text", text,
             "--write-media", str(out)],
            check=True, timeout=120,
        )
        print("Voice: edge-tts")
    except (subprocess.SubprocessError, OSError):
        wav = out.with_suffix(".wav")
        subprocess.run(["espeak-ng", "-s", "150", "-w", str(wav), text], check=True)
        ffmpeg("-i", str(wav), str(out))
        print("Voice: espeak-ng fallback")


def picture(number, out):
    image = Image.new("RGB", (1024, 1024), COLORS[number % len(COLORS)])
    draw = ImageDraw.Draw(image)
    draw.ellipse((262, 262, 762, 762), outline="white", width=24)
    draw.text((512, 512), f"SAMPLE {number + 1}", fill="white", anchor="mm",
              font=ImageFont.load_default(size=72))
    image.save(out, quality=95)


def main():
    work, out = ROOT / "dry_run_work", ROOT / "dry_run_output"
    work.mkdir(exist_ok=True)
    out.mkdir(exist_ok=True)
    drive = FakeDrive(work)

    for i in range(6):
        path = work / f"p{i}.jpg"
        picture(i, path)
        if i < 2:
            drive.put("input", f"intro_image_{i:02d}.jpg", source=path)
        else:
            drive.put("images", f"image_{i - 2:02d}.jpg", source=path)
    for name, text in (("intro", HOOK), ("main", MAIN)):
        path = work / f"{name}.mp3"
        speak(text, path)
        drive.put("audio", f"{name}.audio", source=path)
    music = work / "music.mp3"
    ffmpeg("-f", "lavfi", "-i", "sine=frequency=220:duration=90", str(music))
    drive.put("music/calm", "tone.mp3", source=music)
    drive.put("category", "category.txt", text="calm")
    for name, text in (("title", "Dry run"), ("description", "Sample"), ("tags", "test")):
        drive.put("metadata", f"{name}.txt", text=text)

    for module in (intro_video, main_video, combine):
        module.drive_from_env = lambda: drive
    combine.youtube_from_env = lambda: None

    def keep_instead_of_publishing(_, video, metadata):
        shutil.copy(video, out / "dry_run.mp4")
        return "dry-run-not-uploaded"

    combine.publish = keep_instead_of_publishing

    intro_video.main()
    main_video.main()
    combine.main()
    if not (out / "dry_run.mp4").exists():
        sys.exit("No video produced")
    print("DRY RUN PASSED")


if __name__ == "__main__":
    main()
