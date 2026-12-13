# -*- coding: utf-8 -*-
"""Generate 17 bespoke, 4x-supersampled liquid-glass PNG icons for all Zitonggou portal shortcut menus."""

from __future__ import annotations

import math
from pathlib import Path
from typing import Callable, Tuple

from PIL import Image, ImageDraw, ImageFilter

ROOT = Path(__file__).resolve().parents[1]
ICON_DIR = ROOT / "data" / "assets" / "icons"

SIZE = 512  # Render at 512x512, downsample with LANCZOS to 128x128 for razor-sharp edges
OUT_SIZE = 128


def _lerp(a: int, b: int, t: float) -> int:
    return int(round(a + (b - a) * t))


def _make_glass_badge(
    c_top: Tuple[int, int, int],
    c_bot: Tuple[int, int, int],
    accent_glow: Tuple[int, int, int],
) -> Image.Image:
    """Create a luminous liquid-glass circular/squircle badge with depth, inner glow, and top specular rim."""
    img = Image.new("RGBA", (SIZE, SIZE), (0, 0, 0, 0))

    # Diagonal gradient background
    grad = Image.new("RGBA", (SIZE, SIZE), (0, 0, 0, 0))
    px = grad.load()
    for y in range(SIZE):
        ty = y / (SIZE - 1)
        for x in range(SIZE):
            tx = x / (SIZE - 1)
            t = 0.65 * ty + 0.35 * tx
            r = _lerp(c_top[0], c_bot[0], t)
            g = _lerp(c_top[1], c_bot[1], t)
            b = _lerp(c_top[2], c_bot[2], t)
            px[x, y] = (r, g, b, 255)

    # Squircle mask (super-rounded rectangle with padding)
    pad = 22
    radius = 126
    mask = Image.new("L", (SIZE, SIZE), 0)
    md = ImageDraw.Draw(mask)
    md.rounded_rectangle([pad, pad, SIZE - pad, SIZE - pad], radius=radius, fill=255)
    img.paste(grad, (0, 0), mask)

    # Soft bottom-right inner cyan/accent glow
    glow = Image.new("RGBA", (SIZE, SIZE), (0, 0, 0, 0))
    gd = ImageDraw.Draw(glow)
    gd.ellipse([SIZE * 0.25, SIZE * 0.35, SIZE * 1.1, SIZE * 1.15], fill=(*accent_glow, 95))
    glow = glow.filter(ImageFilter.GaussianBlur(72))
    img = Image.alpha_composite(img, Image.composite(glow, Image.new("RGBA", (SIZE, SIZE), (0, 0, 0, 0)), mask))

    # Top-left liquid glass specular crescent sheen
    sheen = Image.new("RGBA", (SIZE, SIZE), (0, 0, 0, 0))
    sd = ImageDraw.Draw(sheen)
    sd.ellipse([pad - 40, pad - 120, SIZE - pad + 40, int(SIZE * 0.56)], fill=(255, 255, 255, 58))
    sheen = sheen.filter(ImageFilter.GaussianBlur(24))
    img = Image.alpha_composite(img, Image.composite(sheen, Image.new("RGBA", (SIZE, SIZE), (0, 0, 0, 0)), mask))

    # Crisp glass rim highlight border
    rim = Image.new("RGBA", (SIZE, SIZE), (0, 0, 0, 0))
    rd = ImageDraw.Draw(rim)
    rd.rounded_rectangle(
        [pad + 4, pad + 4, SIZE - pad - 4, SIZE - pad - 4],
        radius=radius - 4,
        outline=(210, 246, 255, 165),
        width=8,
    )
    img = Image.alpha_composite(img, rim)
    return img


def _with_shadow(base: Image.Image, draw_fn: Callable[[ImageDraw.ImageDraw], None]) -> Image.Image:
    """Render glyph with soft dark drop shadow + crisp ice-white/cyan vector strokes."""
    glyph = Image.new("RGBA", (SIZE, SIZE), (0, 0, 0, 0))
    gd = ImageDraw.Draw(glyph)
    draw_fn(gd)

    # Drop shadow
    alpha = glyph.split()[3]
    shadow = Image.new("RGBA", (SIZE, SIZE), (4, 18, 36, 130))
    shadow.putalpha(alpha.point(lambda a: int(a * 0.55)))
    shadow_layer = Image.new("RGBA", (SIZE, SIZE), (0, 0, 0, 0))
    shadow_layer.paste(shadow, (0, 14))
    shadow_layer = shadow_layer.filter(ImageFilter.GaussianBlur(14))

    out = Image.alpha_composite(base, shadow_layer)
    out = Image.alpha_composite(out, glyph)
    return out


W = (242, 252, 255, 255)
CYAN = (125, 236, 255, 255)
GOLD = (255, 214, 102, 255)
MINT = (110, 245, 200, 255)
CORAL = (255, 138, 128, 255)
SOFT = (205, 242, 255, 150)


# ---- 17 domain-specific glyphs ----

def draw_project(d: ImageDraw.ImageDraw) -> None:
    # Blueprint clipboard + progress bars + check badge
    d.rounded_rectangle([126, 136, 356, 396], radius=28, outline=W, width=22, fill=(255, 255, 255, 28))
    d.rounded_rectangle([190, 106, 292, 158], radius=18, fill=CYAN)
    d.line([172, 214, 308, 214], fill=W, width=20)
    d.line([172, 266, 286, 266], fill=SOFT, width=20)
    d.line([172, 318, 254, 318], fill=SOFT, width=20)
    # Check circle badge
    d.ellipse([292, 290, 404, 402], fill=GOLD)
    d.line([(322, 348), (342, 370), (378, 326)], fill=(12, 36, 66, 255), width=20, joint="curve")


def draw_cockpit(d: ImageDraw.ImageDraw) -> None:
    # Telemetry gauge arc + rising bars + needle
    d.arc([102, 134, 410, 442], start=180, end=360, fill=SOFT, width=26)
    d.arc([102, 134, 410, 442], start=180, end=308, fill=CYAN, width=26)
    # Center needle
    d.line([(256, 304), (336, 206)], fill=GOLD, width=22)
    d.ellipse([228, 276, 284, 332], fill=W)
    # Bottom data bars
    d.rounded_rectangle([136, 356, 174, 398], radius=8, fill=SOFT)
    d.rounded_rectangle([196, 340, 234, 398], radius=8, fill=CYAN)
    d.rounded_rectangle([256, 350, 294, 398], radius=8, fill=W)
    d.rounded_rectangle([316, 330, 354, 398], radius=8, fill=GOLD)


def draw_bim(d: ImageDraw.ImageDraw) -> None:
    # Isometric 3D architectural BIM cube
    top = (256, 102)
    left = (124, 178)
    right = (388, 178)
    mid = (256, 254)
    bleft = (124, 334)
    bright = (388, 334)
    bot = (256, 410)
    d.polygon([top, right, mid, left], fill=(125, 236, 255, 85))
    d.polygon([left, mid, bot, bleft], fill=(255, 255, 255, 45))
    d.polygon([right, bright, bot, mid], fill=(125, 236, 255, 40))
    for a, b in [(top, left), (top, right), (left, mid), (right, mid), (left, bleft), (right, bright), (mid, bot), (bleft, bot), (bright, bot)]:
        d.line([a, b], fill=W, width=20)
    for pt in (top, left, right, mid, bleft, bright, bot):
        d.ellipse([pt[0] - 14, pt[1] - 14, pt[0] + 14, pt[1] + 14], fill=CYAN)


def draw_dam_rolling(d: ImageDraw.ImageDraw) -> None:
    # Dam roller compactor drum + layered dam foundation bands
    # Drum roller
    d.ellipse([120, 140, 268, 288], fill=(255, 214, 102, 70), outline=GOLD, width=24)
    d.ellipse([172, 192, 216, 236], fill=W)
    # Cab & arm
    d.rounded_rectangle([264, 146, 386, 246], radius=22, outline=W, width=20, fill=(255, 255, 255, 36))
    d.line([(238, 214), (272, 214)], fill=W, width=22)
    # Rear wheel
    d.ellipse([306, 226, 386, 306], outline=CYAN, width=20, fill=(10, 35, 65, 200))
    # Layered compacted dam strata
    d.line([(106, 334), (406, 334)], fill=W, width=20)
    d.line([(126, 376), (386, 376)], fill=CYAN, width=18)


def draw_video_eng(d: ImageDraw.ImageDraw) -> None:
    # Bullet CCTV camera + mount + live indicator
    d.polygon([(112, 180), (316, 148), (336, 256), (132, 288)], fill=(255, 255, 255, 42), outline=W, width=20)
    # Lens hood
    d.polygon([(316, 152), (392, 166), (402, 238), (332, 252)], fill=CYAN)
    # Mount bracket
    d.line([(186, 282), (186, 366), (120, 366)], fill=W, width=22, joint="curve")
    d.line([(120, 326), (120, 404)], fill=W, width=22)
    # Live recording dot
    d.ellipse([156, 204, 194, 242], fill=CORAL)


def draw_disaster(d: ImageDraw.ImageDraw) -> None:
    # Radar arcs + warning triangle + exclamation
    d.arc([94, 92, 418, 416], start=210, end=330, fill=CYAN, width=14)
    tri = [(256, 134), (116, 378), (396, 378)]
    d.polygon(tri, fill=(255, 214, 102, 58), outline=GOLD, width=24)
    d.line([(256, 218), (256, 298)], fill=W, width=26)
    d.ellipse([241, 322, 271, 352], fill=W)


def draw_immigration(d: ImageDraw.ImageDraw) -> None:
    # Resettlement new house + family shelter silhouettes
    # House roof
    d.line([(114, 234), (256, 118), (398, 234)], fill=W, width=24, joint="curve")
    d.line([(152, 212), (152, 376), (360, 376), (360, 212)], fill=W, width=20, joint="curve")
    # People inside warm home
    d.ellipse([226, 216, 286, 276], fill=MINT)
    d.arc([196, 282, 316, 392], start=180, end=360, fill=MINT, width=26)
    d.ellipse([172, 242, 212, 282], fill=SOFT)
    d.ellipse([300, 242, 340, 282], fill=SOFT)


def draw_system(d: ImageDraw.ImageDraw) -> None:
    # Crisp 8-tooth gear + glowing core
    cx, cy = 256, 256
    pts = []
    for i in range(16):
        ang = i * math.pi / 8
        r = 148 if i % 2 == 0 else 112
        pts.append((cx + r * math.cos(ang), cy + r * math.sin(ang)))
    d.polygon(pts, fill=(255, 255, 255, 42), outline=W, width=20)
    d.ellipse([cx - 58, cy - 58, cx + 58, cy + 58], outline=CYAN, width=24, fill=(10, 36, 68, 200))
    d.ellipse([cx - 20, cy - 20, cx + 20, cy + 20], fill=W)


def draw_irrigation_intro(d: ImageDraw.ImageDraw) -> None:
    # Open book / brochure + flowing irrigation wave
    d.rounded_rectangle([112, 132, 256, 372], radius=22, outline=W, width=20, fill=(255, 255, 255, 32))
    d.rounded_rectangle([256, 132, 400, 372], radius=22, outline=W, width=20, fill=(255, 255, 255, 22))
    # Info lines on left
    d.line([(148, 196), (222, 196)], fill=CYAN, width=18)
    d.line([(148, 244), (222, 244)], fill=SOFT, width=16)
    d.line([(148, 292), (210, 292)], fill=SOFT, width=16)
    # Water droplet + wave on right
    d.polygon([(328, 178), (294, 242), (362, 242)], fill=MINT)
    d.ellipse([294, 220, 362, 284], fill=MINT)
    d.arc([284, 296, 372, 344], start=0, end=180, fill=CYAN, width=16)


def draw_onemap(d: ImageDraw.ImageDraw) -> None:
    # Folded 3-panel GIS map + glowing pin
    p1 = [(106, 198), (206, 168), (206, 362), (106, 392)]
    p2 = [(206, 168), (306, 202), (306, 396), (206, 362)]
    p3 = [(306, 202), (406, 172), (406, 366), (306, 396)]
    d.polygon(p1, fill=(255, 255, 255, 35), outline=W, width=18)
    d.polygon(p2, fill=(125, 236, 255, 45), outline=W, width=18)
    d.polygon(p3, fill=(255, 255, 255, 28), outline=W, width=18)
    # Map pin
    d.ellipse([212, 102, 300, 190], fill=GOLD)
    d.polygon([(220, 164), (292, 164), (256, 248)], fill=GOLD)
    d.ellipse([238, 128, 274, 164], fill=(12, 42, 74, 255))


def draw_flood(d: ImageDraw.ImageDraw) -> None:
    # Flood control shield + surging water waves
    shield = [(256, 104), (384, 154), (372, 284), (256, 404), (140, 284), (128, 154)]
    d.polygon(shield, fill=(255, 255, 255, 34), outline=W, width=22)
    # Waves inside shield
    for y_off, col in [(254, CYAN), (300, W)]:
        pts = []
        for x in range(162, 352, 8):
            y = y_off + int(14 * math.sin((x - 162) * 0.065))
            pts.append((x, y))
        d.line(pts, fill=col, width=20, joint="curve")
    # Alert raindrop at top
    d.polygon([(256, 150), (232, 198), (280, 198)], fill=GOLD)
    d.ellipse([232, 182, 280, 224], fill=GOLD)


def draw_dam_safety(d: ImageDraw.ImageDraw) -> None:
    # Concrete dam trapezoid + safety pulse line
    dam = [(118, 376), (174, 156), (296, 156), (394, 376)]
    d.polygon(dam, fill=(255, 255, 255, 38), outline=W, width=22)
    # Reservoir water on left
    d.line([(100, 228), (154, 228)], fill=CYAN, width=18)
    d.line([(100, 274), (142, 274)], fill=SOFT, width=16)
    # Safety heartbeat pulse across dam
    pulse = [(154, 284), (206, 284), (228, 224), (258, 332), (288, 254), (312, 284), (366, 284)]
    d.line(pulse, fill=MINT, width=22, joint="curve")


def draw_inspection(d: ImageDraw.ImageDraw) -> None:
    # Inspection checklist + magnifying glass
    d.rounded_rectangle([120, 118, 326, 374], radius=24, outline=W, width=20, fill=(255, 255, 255, 30))
    d.line([(160, 186), (274, 186)], fill=CYAN, width=18)
    d.line([(160, 240), (252, 240)], fill=SOFT, width=18)
    d.line([(160, 294), (228, 294)], fill=SOFT, width=18)
    # Magnifying glass
    d.ellipse([246, 232, 366, 352], fill=(10, 44, 78, 220), outline=GOLD, width=22)
    d.line([(348, 336), (398, 388)], fill=GOLD, width=26)


def draw_water_usage(d: ImageDraw.ImageDraw) -> None:
    # Precision water meter ring + luminous droplet
    d.arc([110, 110, 402, 402], start=135, end=405, fill=CYAN, width=22)
    # Droplet
    d.polygon([(256, 146), (192, 266), (320, 266)], fill=W)
    d.ellipse([192, 222, 320, 348], fill=W)
    # Specular highlight inside drop
    d.arc([212, 248, 282, 320], start=110, end=195, fill=(14, 116, 180, 255), width=14)


def draw_water_quality(d: ImageDraw.ImageDraw) -> None:
    # Laboratory flask with cyan water & bubbles
    d.line([(212, 118), (300, 118)], fill=W, width=22)
    flask = [(224, 122), (224, 210), (132, 358), (150, 386), (362, 386), (380, 358), (288, 210), (288, 122)]
    d.polygon(flask, fill=(255, 255, 255, 24), outline=W, width=20)
    # Liquid fill in lower flask
    liquid = [(174, 292), (338, 292), (366, 358), (350, 374), (162, 374), (146, 358)]
    d.polygon(liquid, fill=(110, 245, 200, 180))
    # Sparkling test bubbles
    d.ellipse([214, 242, 242, 270], fill=CYAN)
    d.ellipse([268, 220, 290, 242], fill=W)
    d.ellipse([246, 316, 276, 346], fill=W)


def draw_gate_control(d: ImageDraw.ImageDraw) -> None:
    # Sluice gate twin piers + shutter + flowing water arrows
    d.rounded_rectangle([118, 134, 166, 374], radius=12, fill=W)
    d.rounded_rectangle([346, 134, 394, 374], radius=12, fill=W)
    d.line([(106, 146), (406, 146)], fill=CYAN, width=22)
    # Movable gate shutter
    d.rounded_rectangle([176, 178, 336, 276], radius=14, fill=(125, 236, 255, 110), outline=W, width=16)
    d.line([(256, 146), (256, 178)], fill=GOLD, width=20)
    # Water flow under gate
    for y_off in (316, 354):
        pts = [(x, y_off + int(10 * math.sin((x - 166) * 0.08))) for x in range(170, 344, 8)]
        d.line(pts, fill=CYAN, width=18, joint="curve")


def draw_video_ops(d: ImageDraw.ImageDraw) -> None:
    # PTZ Dome camera (distinct from bullet camera)
    # Ceiling mount base
    d.rounded_rectangle([140, 116, 372, 168], radius=18, fill=W)
    # Translucent dome hemisphere
    d.pieslice([148, 96, 364, 312], start=0, end=180, fill=(125, 236, 255, 75), outline=W, width=20)
    # Optical lens eye
    d.ellipse([212, 188, 300, 276], fill=(10, 36, 68, 240), outline=CYAN, width=16)
    d.ellipse([238, 214, 274, 250], fill=GOLD)
    # Scanning signal arcs below dome
    d.arc([168, 256, 344, 394], start=35, end=145, fill=CYAN, width=16)
    d.arc([124, 286, 388, 434], start=42, end=138, fill=SOFT, width=14)


ICONS = [
    ("sc-project.png", (18, 72, 152), (8, 34, 82), (56, 189, 248), draw_project),
    ("sc-cockpit.png", (14, 96, 178), (8, 42, 92), (34, 211, 238), draw_cockpit),
    ("sc-bim.png", (38, 68, 168), (15, 32, 88), (96, 165, 250), draw_bim),
    ("sc-dam-rolling.png", (16, 98, 134), (10, 44, 68), (250, 204, 21), draw_dam_rolling),
    ("sc-video-eng.png", (20, 82, 162), (9, 36, 82), (56, 189, 248), draw_video_eng),
    ("sc-disaster.png", (156, 78, 28), (74, 30, 16), (251, 191, 36), draw_disaster),
    ("sc-immigration.png", (16, 118, 112), (8, 56, 58), (52, 211, 153), draw_immigration),
    ("sc-system.png", (36, 84, 138), (15, 38, 72), (125, 211, 252), draw_system),
    ("sc-irrigation-intro.png", (14, 124, 136), (8, 56, 70), (45, 212, 191), draw_irrigation_intro),
    ("sc-onemap.png", (16, 106, 172), (8, 46, 88), (56, 189, 248), draw_onemap),
    ("sc-flood.png", (12, 94, 152), (6, 40, 78), (34, 211, 238), draw_flood),
    ("sc-dam-safety.png", (14, 112, 146), (7, 50, 76), (52, 211, 153), draw_dam_safety),
    ("sc-inspection.png", (18, 108, 148), (9, 48, 76), (250, 204, 21), draw_inspection),
    ("sc-water-usage.png", (12, 116, 186), (6, 52, 98), (56, 189, 248), draw_water_usage),
    ("sc-water-quality.png", (12, 128, 132), (6, 58, 68), (110, 245, 200), draw_water_quality),
    ("sc-gate-control.png", (16, 92, 164), (8, 40, 86), (34, 211, 238), draw_gate_control),
    ("sc-video-ops.png", (28, 78, 172), (12, 34, 88), (56, 189, 248), draw_video_ops),
]


def main() -> None:
    ICON_DIR.mkdir(parents=True, exist_ok=True)
    for filename, c_top, c_bot, glow, fn in ICONS:
        badge = _make_glass_badge(c_top, c_bot, glow)
        composed = _with_shadow(badge, fn)
        out = composed.resize((OUT_SIZE, OUT_SIZE), Image.Resampling.LANCZOS)
        out.save(ICON_DIR / filename, format="PNG", optimize=True)
    print(f"Generated {len(ICONS)} shortcut icons in {ICON_DIR}")


if __name__ == "__main__":
    main()
