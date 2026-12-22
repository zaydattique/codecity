"""Optional art tool. Rasterise original direction signs with Urdu shaping (Pillow + RAQM)."""

import argparse
from io import BytesIO
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

from gullyshift.city_scene import SIGN_LABELS
from gullyshift.resources import font_bytes


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("naskh")
    args = parser.parse_args()
    ar = ImageFont.truetype(args.naskh, 46)
    en = ImageFont.truetype(BytesIO(font_bytes()), 39)
    titles = (
        "نہر",
        "باغات",
        "پل",
        "ساحل",
        "ساحلی راستہ",
        "ساحل",
        "مارگلہ",
        "شاہراہ",
        "پہاڑیاں",
        "پہاڑی راستہ",
        "موڑ ۱",
        "موڑ ۲",
    )
    board = Image.new("RGB", (256, len(titles) * 128), "#125643")
    draw = ImageDraw.Draw(board)
    for i, label in enumerate(x for row in SIGN_LABELS.values() for x in row):
        y = 128 * i
        draw.rectangle((4, y + 4, 251, y + 123), outline="#f8efda", width=4)
        draw.text(
            (128, y + 32),
            titles[i],
            font=ar,
            fill="white",
            anchor="mm",
            direction="rtl",
            language="ur",
        )
        draw.text((128, y + 94), label, font=en, fill="white", anchor="mm")
    board.save(Path(__file__).resolve().parents[1] / "assets/directions.png")


if __name__ == "__main__":
    main()
