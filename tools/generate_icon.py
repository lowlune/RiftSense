#!/usr/bin/env python3
"""Generate the LeagueHelper Windows icon using Pillow only."""
from __future__ import annotations

import argparse
from pathlib import Path
from PIL import Image, ImageDraw, ImageFilter


def make_icon(size: int = 512) -> Image.Image:
    scale = size / 512
    def p(value):
        return int(round(value * scale))

    image = Image.new("RGBA", (size, size), (8, 15, 29, 255))
    draw = ImageDraw.Draw(image)

    # Soft navy inset and gold hexagonal shield.
    outer = [(256, 20), (470, 143), (470, 369), (256, 492), (42, 369), (42, 143)]
    inner = [(256, 43), (448, 154), (448, 358), (256, 469), (64, 358), (64, 154)]
    draw.polygon([(p(x), p(y)) for x, y in outer], fill=(18, 30, 48, 255))
    draw.line([(p(x), p(y)) for x, y in outer + [outer[0]]],
              fill=(237, 184, 77, 255), width=p(13), joint="curve")
    draw.line([(p(x), p(y)) for x, y in inner + [inner[0]]],
              fill=(23, 205, 166, 255), width=p(7), joint="curve")

    # Tactical route arc and nodes.
    route = [(105, 300), (112, 355), (160, 405), (226, 426), (290, 420)]
    draw.line([(p(x), p(y)) for x, y in route], fill=(0, 224, 185, 255),
              width=p(15), joint="curve")
    for x, y in [(112, 300), (290, 420)]:
        r = p(13)
        draw.ellipse((p(x)-r, p(y)-r, p(x)+r, p(y)+r),
                     fill=(7, 24, 39, 255), outline=(0, 235, 190, 255), width=p(7))

    # Strong L glyph with a rising arrow integrated into its upper arm.
    gold = (255, 205, 91, 255)
    shadow = (116, 71, 23, 255)
    glyph = [(151, 145), (210, 145), (210, 318), (355, 318),
             (355, 377), (151, 377)]
    draw.polygon([(p(x), p(y)) for x, y in glyph], fill=gold)
    draw.line([(p(x), p(y)) for x, y in glyph + [glyph[0]]],
              fill=shadow, width=p(8), joint="curve")
    arrow = [(211, 245), (310, 154), (310, 198), (379, 130),
             (379, 235), (345, 201), (249, 288)]
    draw.polygon([(p(x), p(y)) for x, y in arrow], fill=(255, 219, 124, 255))
    draw.line([(p(x), p(y)) for x, y in arrow + [arrow[0]]],
              fill=(132, 85, 29, 255), width=p(5), joint="curve")

    # Compass star.
    cx, cy = 397, 270
    star = [(cx, cy-43), (cx+12, cy-12), (cx+43, cy),
            (cx+12, cy+12), (cx, cy+43), (cx-12, cy+12),
            (cx-43, cy), (cx-12, cy-12)]
    draw.polygon([(p(x), p(y)) for x, y in star], fill=(255, 221, 130, 255))
    draw.ellipse((p(cx-7), p(cy-7), p(cx+7), p(cy+7)), fill=(255, 249, 220, 255))

    # Small bottom direction marker.
    draw.polygon([(p(256),p(420)),(p(277),p(454)),(p(256),p(475)),(p(235),p(454))],
                 fill=(237,184,77,255))
    image = image.resize((size, size), Image.Resampling.LANCZOS)
    return image


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", default="LeagueHelper.ico")
    args = parser.parse_args()
    icon = make_icon(512)
    icon.save(args.output, format="ICO",
              sizes=[(16,16),(24,24),(32,32),(48,48),(64,64),(128,128),(256,256)])
    print("Generated %s" % Path(args.output).resolve())


if __name__ == "__main__":
    main()
