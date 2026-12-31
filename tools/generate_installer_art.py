#!/usr/bin/env python3
"""Generate branded Inno Setup wizard bitmaps from the shared LeagueHelper icon."""
from __future__ import annotations

import argparse
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

from generate_icon import make_icon

NAVY = (8, 15, 29)
PANEL = (18, 30, 48)
GOLD = (237, 184, 77)
BRIGHT_GOLD = (255, 205, 91)
TEAL = (23, 205, 166)
WHITE = (235, 242, 250)


def load_font(size: int, bold: bool = False) -> ImageFont.ImageFont:
    candidates = (
        [r"C:\Windows\Fonts\seguisb.ttf", r"C:\Windows\Fonts\arialbd.ttf"]
        if bold else
        [r"C:\Windows\Fonts\segoeui.ttf", r"C:\Windows\Fonts\arial.ttf"]
    )
    for path in candidates:
        try:
            return ImageFont.truetype(path, size=size)
        except OSError:
            pass
    return ImageFont.load_default()


def make_wizard_image() -> Image.Image:
    """Inno Setup's 164x314 left-side artwork, matching the desktop branding."""
    width, height = 164, 314
    image = Image.new("RGB", (width, height), NAVY)
    draw = ImageDraw.Draw(image)
    draw.polygon([(0, 0), (width, 0), (width, 118), (0, 174)], fill=PANEL)
    draw.line([(18, 230), (43, 252), (70, 257), (97, 283), (145, 290)],
              fill=TEAL, width=3)
    for x, y in ((18, 230), (145, 290)):
        draw.ellipse((x - 4, y - 4, x + 4, y + 4), fill=NAVY, outline=TEAL, width=2)

    emblem = make_icon(112).convert("RGBA")
    image_rgba = image.convert("RGBA")
    image_rgba.alpha_composite(emblem, (26, 30))
    image = image_rgba.convert("RGB")
    draw = ImageDraw.Draw(image)

    title_font = load_font(16, bold=True)
    subtitle_font = load_font(9, bold=True)
    small_font = load_font(8)
    for label, y, font, color in (
        ("LEAGUE", 164, title_font, BRIGHT_GOLD),
        ("HELPER", 185, title_font, WHITE),
        ("LIVE GAME COACH", 222, subtitle_font, TEAL),
    ):
        bounds = draw.textbbox((0, 0), label, font=font)
        x = (width - (bounds[2] - bounds[0])) // 2
        draw.text((x, y), label, font=font, fill=color)

    caption = "PLAY SMARTER"
    bounds = draw.textbbox((0, 0), caption, font=small_font)
    draw.text(((width - (bounds[2] - bounds[0])) // 2, 239), caption,
              font=small_font, fill=(157, 177, 198))
    draw.line((28, 269, 136, 269), fill=GOLD, width=1)
    return image


def make_wizard_small_image() -> Image.Image:
    """Inno Setup's 55x55 header image, reusing the exact app emblem."""
    return make_icon(55).convert("RGB")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--wizard-image", required=True)
    parser.add_argument("--wizard-small-image", required=True)
    args = parser.parse_args()

    wizard_path = Path(args.wizard_image)
    small_path = Path(args.wizard_small_image)
    wizard_path.parent.mkdir(parents=True, exist_ok=True)
    small_path.parent.mkdir(parents=True, exist_ok=True)
    make_wizard_image().save(wizard_path, format="BMP")
    make_wizard_small_image().save(small_path, format="BMP")
    print(f"Generated installer artwork: {wizard_path} and {small_path}")


if __name__ == "__main__":
    main()
