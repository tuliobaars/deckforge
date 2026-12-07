"""Generate the Acme Corp brand images used by the sample deck and the Acme looks.

``python -m deckforge brand`` (re)creates, deterministically:

* ``Acme-logo-color.png`` — mark + dark wordmark on transparent (for light backgrounds)
* ``Acme-logo-white.png`` — mark + white wordmark on transparent (for dark backgrounds)
* ``Acme-cover.jpg``       — 1920×1080 abstract sunrise cover (pale sky top-left for the
  logo, darker ground at the bottom where the white title sits)
* ``Acme-agenda-bar.jpg``  — 900×1600 orange rail behind the agenda heading

They are written to ``deck/assets/brand`` (the handcrafted deck) and ``app/assets/brand``
(the Acme looks of the web player).
"""

from __future__ import annotations

import math
import random
from pathlib import Path

from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageFont

from .paths import app_dir, deck_path

ORANGE, RED, AMBER, INK, AUBERGINE = "#ff671f", "#eb3300", "#ff9e1b", "#101820", "#6c1d45"
FILES = ("Acme-logo-color.png", "Acme-logo-white.png", "Acme-cover.jpg", "Acme-agenda-bar.jpg")

_BOLD_CANDIDATES = (
    "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
    "/Library/Fonts/Arial Bold.ttf",
    "/System/Library/Fonts/Supplemental/Arial Bold.ttf",
    "C:/Windows/Fonts/arialbd.ttf",
)


def _font(size: int, bold: bool = True) -> ImageFont.FreeTypeFont:
    if bold:
        for candidate in _BOLD_CANDIDATES:
            if Path(candidate).is_file():
                return ImageFont.truetype(candidate, size)
    return ImageFont.load_default(size=size)


def _rgb(hex_color: str) -> tuple[int, int, int]:
    h = hex_color.lstrip("#")
    return int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16)


def _mix(a: str, b: str, t: float) -> tuple[int, int, int]:
    ca, cb = _rgb(a), _rgb(b)
    return tuple(round(x + (y - x) * t) for x, y in zip(ca, cb))  # type: ignore[return-value]


def _vertical_gradient(size: tuple[int, int], stops: list[tuple[float, str]]) -> Image.Image:
    w, h = size
    im = Image.new("RGB", (1, h))
    px = im.load()
    for y in range(h):
        t = y / max(1, h - 1)
        for (p0, c0), (p1, c1) in zip(stops, stops[1:]):
            if p0 <= t <= p1:
                px[0, y] = _mix(c0, c1, (t - p0) / max(1e-9, p1 - p0))
                break
    return im.resize((w, h))


def _mark(size: int) -> Image.Image:
    """Rounded-square orange mark with a white stylised 'A' (peak + crossbar)."""
    scale = 4
    s = size * scale
    grad = _vertical_gradient((s, s), [(0, AMBER), (0.55, ORANGE), (1, RED)])
    mask = Image.new("L", (s, s), 0)
    ImageDraw.Draw(mask).rounded_rectangle((0, 0, s - 1, s - 1), radius=int(s * 0.24), fill=255)
    mark = Image.new("RGBA", (s, s), (0, 0, 0, 0))
    mark.paste(grad, (0, 0), mask)
    d = ImageDraw.Draw(mark)
    stroke = int(s * 0.13)
    top, base = (s * 0.5, s * 0.2), s * 0.8
    left, right = (s * 0.22, base), (s * 0.78, base)
    d.line([left, top, right], fill="white", width=stroke, joint="curve")
    d.line([(s * 0.36, s * 0.6), (s * 0.64, s * 0.6)], fill="white", width=int(stroke * 0.8))
    return mark.resize((size, size), Image.LANCZOS)


def logo(ink: str, height: int = 160) -> Image.Image:
    """Horizontal logo: mark + 'Acme' wordmark + small 'CORP'."""
    word_font, corp_font = _font(int(height * 0.62)), _font(int(height * 0.2))
    probe = ImageDraw.Draw(Image.new("RGBA", (1, 1)))
    word_box = probe.textbbox((0, 0), "Acme", font=word_font)
    corp_box = probe.textbbox((0, 0), "CORP", font=corp_font)
    gap = int(height * 0.18)
    width = height + gap + (word_box[2] - word_box[0]) + gap // 2 + (corp_box[2] - corp_box[0]) + gap // 2
    im = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    im.alpha_composite(_mark(height), (0, 0))
    d = ImageDraw.Draw(im)
    x = height + gap
    word_y = (height - (word_box[3] - word_box[1])) // 2 - word_box[1]
    d.text((x, word_y), "Acme", font=word_font, fill=ink)
    x += word_box[2] - word_box[0] + gap // 2
    corp_y = word_y + word_box[3] - (corp_box[3] - corp_box[1]) - corp_box[1] - int(height * 0.04)
    d.text((x, corp_y), "CORP", font=corp_font, fill=ORANGE)
    return im


def cover(size: tuple[int, int] = (1920, 1080), seed: int = 7) -> Image.Image:
    """Abstract sunrise: pale sky, low sun, layered orange ridges, dark ground."""
    rng = random.Random(seed)
    w, h = size
    sky = _vertical_gradient(size, [(0, "#fbf7f2"), (0.35, "#ffe6d4"), (0.58, "#ffb98c"), (1, "#ff8a4c")]).convert("RGBA")
    glow = Image.new("RGBA", size, (255, 214, 150, 0))
    gd = ImageDraw.Draw(glow)
    cx, cy = int(w * 0.68), int(h * 0.5)
    for r in range(520, 0, -8):
        alpha = int(120 * (1 - r / 520) ** 1.6)
        gd.ellipse((cx - r, cy - r, cx + r, cy + r), fill=(255, 214, 150, alpha))
    gd.ellipse((cx - 95, cy - 95, cx + 95, cy + 95), fill=(255, 246, 224, 255))
    sky.alpha_composite(glow.filter(ImageFilter.GaussianBlur(6)))

    layers = [("#ff9e1b", 0.56, 0.09), ("#ff671f", 0.63, 0.11), ("#eb3300", 0.71, 0.12),
              (AUBERGINE, 0.8, 0.1), ("#2a1a2e", 0.88, 0.08), (INK, 0.95, 0.05)]
    for i, (color, base, amp) in enumerate(layers):
        pts = [(0, h)]
        phase, freq = rng.uniform(0, math.tau), rng.uniform(1.2, 2.4)
        for x in range(0, w + 40, 40):
            t = x / w
            y = h * (base - amp * (0.55 * math.sin(t * math.pi * freq + phase) + 0.45 * math.sin(t * math.pi * freq * 2.3 + phase * 1.7)))
            pts.append((x, y))
        pts.append((w, h))
        # Transparent pixels carry the layer colour so blurring leaves no dark halo.
        layer = Image.new("RGBA", size, _rgb(color) + (0,))
        ImageDraw.Draw(layer).polygon(pts, fill=_rgb(color) + (240,))
        sky.alpha_composite(layer.filter(ImageFilter.GaussianBlur(2 + (5 - i))))

    beams = Image.new("RGBA", size, (255, 255, 255, 0))
    bd = ImageDraw.Draw(beams)
    for k in range(7):
        angle = -0.9 + k * 0.28
        x2, y2 = cx + math.cos(angle) * w, cy + math.sin(angle) * w
        bd.line([(cx, cy), (x2, y2)], fill=(255, 255, 255, 26), width=60)
    sky.alpha_composite(beams.filter(ImageFilter.GaussianBlur(30)))

    noise = Image.effect_noise(size, 18)  # mode "L"
    out = ImageChops.overlay(sky.convert("RGB"), Image.merge("RGB", [noise] * 3).point(lambda v: 118 + (v - 128) // 6))
    return out


def agenda_bar(size: tuple[int, int] = (900, 1600)) -> Image.Image:
    """Portrait orange rail with soft diagonal light bands and arcs."""
    w, h = size
    im = _vertical_gradient(size, [(0, AMBER), (0.45, ORANGE), (1, RED)]).convert("RGBA")
    over = Image.new("RGBA", size, (0, 0, 0, 0))
    d = ImageDraw.Draw(over)
    for k in range(5):
        off = -h // 2 + k * h // 3
        d.polygon([(0, off), (w, off - w * 0.6), (w, off - w * 0.6 + 90), (0, off + 90)], fill=(255, 255, 255, 20))
    for r in (w * 0.9, w * 1.25, w * 1.6):
        d.ellipse((w - r, h * 0.72 - r, w + r, h * 0.72 + r), outline=(255, 255, 255, 38), width=6)
    im.alpha_composite(over.filter(ImageFilter.GaussianBlur(3)))
    return im.convert("RGB")


def build_brand(targets: list[Path] | None = None) -> list[Path]:
    """Write the four brand images into every target folder; returns written paths."""
    if targets is None:
        targets = [deck_path("assets", "brand"), app_dir() / "assets" / "brand"]
    images = {
        "Acme-logo-color.png": logo(INK),
        "Acme-logo-white.png": logo("#ffffff"),
        "Acme-cover.jpg": cover(),
        "Acme-agenda-bar.jpg": agenda_bar(),
    }
    written = []
    for folder in targets:
        folder.mkdir(parents=True, exist_ok=True)
        for name, im in images.items():
            path = folder / name
            if name.endswith(".png"):
                im.save(path, "PNG", optimize=True)
            else:
                im.save(path, "JPEG", quality=86, optimize=True, progressive=True)
            written.append(path)
    return written
