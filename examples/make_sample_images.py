"""Draw a few abstract sample images (needs Pillow). Usage: python <this> OUT_DIR"""

import random
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter

PALETTES = [
    ("#0b132b", "#5bc0be", "#f4d35e"),
    ("#2d0a31", "#ee6c4d", "#f7b267"),
    ("#06251f", "#2a9d8f", "#e9c46a"),
    ("#1b1033", "#8e7dbe", "#f6bd60"),
]


def draw(palette, seed, size=1080):
    rng = random.Random(seed)
    background, *accents = palette
    image = Image.new("RGB", (size, size), background)
    for _ in range(14):
        layer = image.copy()
        pen = ImageDraw.Draw(layer)
        x, y = rng.randint(0, size), rng.randint(0, size)
        r = rng.randint(size // 12, size // 3)
        pen.ellipse((x - r, y - r, x + r, y + r), fill=rng.choice(accents))
        image = Image.blend(image, layer.filter(ImageFilter.GaussianBlur(6)), 0.45)
    return image


def main():
    out = Path(sys.argv[1] if len(sys.argv) > 1 else "sample_images")
    out.mkdir(parents=True, exist_ok=True)
    for i, palette in enumerate(PALETTES):
        draw(palette, seed=i).save(out / f"image_{i:02d}.jpg", quality=92)
    print(f"Wrote {len(PALETTES)} images to {out}/")


if __name__ == "__main__":
    main()
