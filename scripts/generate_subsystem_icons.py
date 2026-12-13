# -*- coding: utf-8 -*-
"""Generate 4 ultra-clean, minimalist, transparent-background subsystem PNG icons (4x supersampled)."""

from __future__ import annotations

import math
from pathlib import Path
from typing import Callable, List, Tuple

from PIL import Image, ImageDraw, ImageFilter

ROOT = Path(__file__).resolve().parents[1]
ICON_DIR = ROOT / "data" / "assets" / "icons"

S = 1024  # 4x supersampling for razor-sharp anti-aliased curves
OUT = 256

WHITE = (255, 255, 255, 255)
ICE = (224, 248, 255, 245)
CYAN = (102, 232, 255, 255)
CYAN_FILL = (120, 235, 255, 72)
WHITE_FILL = (255, 255, 255, 42)
GOLD = (255, 224, 118, 255)


def _rounded_line(d: ImageDraw.ImageDraw, p1: Tuple[float, float], p2: Tuple[float, float], fill, width: int) -> None:
    d.line([p1, p2], fill=fill, width=width)
    r = width / 2.0
    for x, y in (p1, p2):
        d.ellipse([x - r, y - r, x + r, y + r], fill=fill)


def _smooth_wave(
    d: ImageDraw.ImageDraw,
    x0: float,
    x1: float,
    y_mid: float,
    amp: float,
    cycles: float,
    fill,
    width: int,
    phase: float = 0.0,
) -> None:
    pts: List[Tuple[float, float]] = []
    steps = 80
    for i in range(steps + 1):
        t = i / steps
        x = x0 + (x1 - x0) * t
        y = y_mid + amp * math.sin(t * cycles * 2 * math.pi + phase)
        pts.append((x, y))
    d.line(pts, fill=fill, width=width, joint="curve")
    r = width / 2.0
    for x, y in (pts[0], pts[-1]):
        d.ellipse([x - r, y - r, x + r, y + r], fill=fill)


def _four_point_star(cx: float, cy: float, r_outer: float, r_inner: float) -> List[Tuple[float, float]]:
    pts: List[Tuple[float, float]] = []
    for i in range(8):
        ang = i * math.pi / 4.0 - math.pi / 2.0
        r = r_outer if i % 2 == 0 else r_inner
        pts.append((cx + r * math.cos(ang), cy + r * math.sin(ang)))
    return pts


def _render_icon(draw_fn: Callable[[ImageDraw.ImageDraw], None]) -> Image.Image:
    glyph = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    d = ImageDraw.Draw(glyph)
    draw_fn(d)

    # Soft dark contrast halo so pure white/cyan lines stay razor-sharp over bright water/sky video
    alpha = glyph.split()[3]
    shadow = Image.new("RGBA", (S, S), (4, 24, 48, 255))
    shadow.putalpha(alpha.point(lambda a: int(a * 0.42)))
    shadow_layer = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    shadow_layer.paste(shadow, (0, 18))
    shadow_layer = shadow_layer.filter(ImageFilter.GaussianBlur(28))

    # Subtle cyan outer glow
    glow = Image.new("RGBA", (S, S), (56, 212, 255, 255))
    glow.putalpha(alpha.point(lambda a: int(a * 0.24)))
    glow = glow.filter(ImageFilter.GaussianBlur(34))

    out = Image.alpha_composite(shadow_layer, glow)
    out = Image.alpha_composite(out, glyph)
    return out.resize((OUT, OUT), Image.Resampling.LANCZOS)


def draw_cockpit(d: ImageDraw.ImageDraw) -> None:
    """工程建设驾驶舱: Minimalist crisp dashboard gauge + rising bars + needle + clean water wave."""
    # Translucent half-dome fill
    d.pieslice([152, 192, 872, 912], start=180, end=360, fill=WHITE_FILL)
    # Outer crisp white arc + luminous cyan active arc
    d.arc([152, 192, 872, 912], start=180, end=360, fill=ICE, width=42)
    d.arc([152, 192, 872, 912], start=180, end=302, fill=CYAN, width=42)

    # 3 clean rising telemetry bars inside lower arc
    d.rounded_rectangle([324, 476, 378, 594], radius=24, fill=CYAN_FILL, outline=ICE, width=14)
    d.rounded_rectangle([422, 404, 476, 594], radius=24, fill=CYAN_FILL, outline=CYAN, width=14)
    d.rounded_rectangle([646, 444, 700, 594], radius=24, fill=CYAN_FILL, outline=ICE, width=14)

    # Bold luminous needle pointing up-right
    _rounded_line(d, (512, 576), (648, 356), GOLD, 40)
    d.ellipse([458, 522, 566, 630], fill=WHITE)
    d.ellipse([486, 550, 538, 602], fill=CYAN)

    # Clean single reservoir wave below dashboard
    _smooth_wave(d, 190, 834, 760, 34, 1.5, CYAN, 38)


def draw_eng_manage(d: ImageDraw.ImageDraw) -> None:
    """工程建设管理: Minimalist concrete reservoir dam + sleek tower crane + calm water line."""
    # Minimalist tower crane rising on upper-left
    _rounded_line(d, (316, 494), (316, 198), ICE, 36)  # Mast
    _rounded_line(d, (216, 250), (762, 250), WHITE, 36)  # Jib boom
    _rounded_line(d, (316, 198), (586, 250), CYAN, 24)  # Guy wire
    _rounded_line(d, (648, 250), (648, 376), GOLD, 26)  # Hook cable
    d.rounded_rectangle([594, 376, 702, 444], radius=18, fill=CYAN_FILL, outline=GOLD, width=24)  # Hoist block

    # Clean geometric concrete reservoir dam body (seamless closed strokes)
    dam = [(164, 728), (242, 496), (782, 496), (860, 728)]
    d.polygon(dam, fill=WHITE_FILL)
    for i in range(4):
        _rounded_line(d, dam[i], dam[(i + 1) % 4], WHITE, 38)

    # 2 sleek spillway arches grounded flush on dam base
    for cx in (422, 602):
        d.chord([cx - 50, 588, cx + 50, 688], start=180, end=360, fill=CYAN_FILL)
        d.rectangle([cx - 50, 638, cx + 50, 710], fill=CYAN_FILL)
        d.arc([cx - 50, 588, cx + 50, 688], start=180, end=360, fill=CYAN, width=28)
        _rounded_line(d, (cx - 36, 638), (cx - 36, 710), CYAN, 28)
        _rounded_line(d, (cx + 36, 638), (cx + 36, 710), CYAN, 28)

    # Calm water wave at dam base
    _smooth_wave(d, 146, 878, 826, 28, 1.5, CYAN, 36)


def draw_dispatch_ops(d: ImageDraw.ImageDraw) -> None:
    """调度运行管理: Minimalist hydro sluice gate + flowing water + circular dispatch control arc."""
    # Upper circular dispatch arcs (subtle control rhythm)
    d.arc([232, 134, 792, 694], start=212, end=328, fill=CYAN, width=32)

    # Twin sluice piers + top beam
    d.rounded_rectangle([226, 286, 314, 718], radius=24, fill=WHITE_FILL, outline=WHITE, width=36)
    d.rounded_rectangle([710, 286, 798, 718], radius=24, fill=WHITE_FILL, outline=WHITE, width=36)
    _rounded_line(d, (194, 304), (830, 304), WHITE, 40)

    # Movable center sluice gate panel + gold lifting screw
    _rounded_line(d, (512, 232), (512, 384), GOLD, 34)
    d.rounded_rectangle([356, 384, 668, 566], radius=28, fill=CYAN_FILL, outline=WHITE, width=36)
    _rounded_line(d, (426, 475), (598, 475), CYAN, 26)

    # Dual flowing water waves underneath gate
    _smooth_wave(d, 210, 814, 704, 30, 1.5, CYAN, 36)
    _smooth_wave(d, 266, 758, 804, 24, 1.5, WHITE, 32, phase=0.8)


def draw_ai_assistant(d: ImageDraw.ImageDraw) -> None:
    """AI助手: Unmistakable minimalist friendly AI robot assistant head + chat/sparkle stars."""
    # Top antenna stem + glowing gold signal node
    _rounded_line(d, (512, 294), (512, 198), WHITE, 34)
    d.ellipse([468, 134, 556, 222], fill=GOLD)

    # Subtle side ear-pods (assistant headset feel)
    d.rounded_rectangle([140, 444, 212, 608], radius=34, fill=CYAN_FILL, outline=CYAN, width=28)
    d.rounded_rectangle([812, 444, 884, 608], radius=34, fill=CYAN_FILL, outline=CYAN, width=28)

    # Main friendly AI robot head / chat-assistant frame (generous squircle)
    d.rounded_rectangle(
        [206, 298, 818, 764],
        radius=162,
        fill=WHITE_FILL,
        outline=WHITE,
        width=40,
    )

    # Inner sleek translucent visor band
    d.rounded_rectangle(
        [288, 396, 736, 580],
        radius=90,
        fill=CYAN_FILL,
        outline=ICE,
        width=22,
    )

    # Expressive luminous AI eyes (friendly pill/circle eyes)
    d.rounded_rectangle([376, 446, 442, 530], radius=33, fill=WHITE)
    d.rounded_rectangle([582, 446, 648, 530], radius=33, fill=WHITE)
    # Subtle cyan eye highlight dots
    d.ellipse([398, 464, 424, 490], fill=CYAN)
    d.ellipse([604, 464, 630, 490], fill=CYAN)

    # Warm friendly assistant smile arc below visor
    d.arc([424, 578, 600, 704], start=20, end=160, fill=CYAN, width=32)

    # Crisp universal 4-pointed AI sparkle stars at top-right & bottom-left
    d.polygon(_four_point_star(832, 228, 96, 28), fill=GOLD)
    d.polygon(_four_point_star(832, 228, 54, 15), fill=WHITE)
    d.polygon(_four_point_star(206, 242, 52, 15), fill=CYAN)

    # Subtle glowing base/floating shadow arc beneath robot assistant
    _smooth_wave(d, 286, 738, 856, 20, 1.0, CYAN, 30)


SUBSYSTEM_ICONS = [
    ("sub-eng-cockpit.png", draw_cockpit),
    ("sub-eng-manage.png", draw_eng_manage),
    ("sub-dispatch-ops.png", draw_dispatch_ops),
    ("sub-ai-assistant.png", draw_ai_assistant),
]


def main() -> None:
    ICON_DIR.mkdir(parents=True, exist_ok=True)
    for filename, fn in SUBSYSTEM_ICONS:
        img = _render_icon(fn)
        img.save(ICON_DIR / filename, format="PNG", optimize=True)
        print(f"Generated {filename} ({OUT}x{OUT})")


if __name__ == "__main__":
    main()
