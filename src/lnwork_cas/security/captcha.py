# -*- coding: utf-8 -*-
"""Graphic captcha image generator using Pillow."""

from __future__ import annotations

import base64
import random
import secrets
from io import BytesIO
from typing import Tuple

from PIL import Image, ImageDraw, ImageFilter, ImageFont

# Unambiguous alphanumeric alphabet (excludes 0/O/o/1/l/I)
_CAPTCHA_ALPHABET = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"


def _load_font(size: int) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    candidates = [
        "arial.ttf",
        "DejaVuSans-Bold.ttf",
        "LiberationSans-Bold.ttf",
        "C:/Windows/Fonts/arialbd.ttf",
        "C:/Windows/Fonts/consolab.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
    ]
    for candidate in candidates:
        try:
            return ImageFont.truetype(candidate, size)
        except Exception:
            continue
    return ImageFont.load_default()


def generate_captcha(length: int = 4, width: int = 136, height: int = 44) -> Tuple[str, str]:
    """Generate captcha answer and data-URI PNG image string."""
    code = "".join(secrets.choice(_CAPTCHA_ALPHABET) for _ in range(length))
    rng = random.SystemRandom()

    bg = (15, 23, 42)  # Dark slate matching the UI theme
    img = Image.new("RGB", (width, height), bg)
    draw = ImageDraw.Draw(img)

    # Subtle noise dots
    for _ in range(90):
        x = rng.randint(0, width - 1)
        y = rng.randint(0, height - 1)
        c = (rng.randint(45, 95), rng.randint(60, 120), rng.randint(95, 165))
        draw.point((x, y), fill=c)

    # Interference lines
    for _ in range(5):
        p1 = (rng.randint(0, width // 3), rng.randint(0, height))
        p2 = (rng.randint(width * 2 // 3, width), rng.randint(0, height))
        c = (rng.randint(55, 110), rng.randint(95, 165), rng.randint(170, 235))
        draw.line([p1, p2], fill=c, width=1)

    font = _load_font(26)
    char_step = (width - 20) // length
    for idx, ch in enumerate(code):
        char_img = Image.new("RGBA", (36, 40), (0, 0, 0, 0))
        char_draw = ImageDraw.Draw(char_img)
        color = (rng.randint(185, 245), rng.randint(215, 255), rng.randint(235, 255), 255)
        char_draw.text((6, 4), ch, font=font, fill=color)
        rotated = char_img.rotate(rng.randint(-18, 18), expand=1)
        px = 10 + idx * char_step + rng.randint(-2, 3)
        py = rng.randint(1, 5)
        img.paste(rotated, (px, py), rotated)

    img = img.filter(ImageFilter.SMOOTH)
    buf = BytesIO()
    img.save(buf, format="PNG")
    b64 = base64.b64encode(buf.getvalue()).decode("ascii")
    return code, f"data:image/png;base64,{b64}"
