#!/usr/bin/env python3
"""Generate JUKI brand assets from the ring-cluster mark.

The mark is the same one used as the favicon and nav logo: a small cluster of
ink rings with a single vermilion ring breaking away from it — the one skill
that steps outside what the pack declared. Everything here is reproducible;
re-run to regenerate.

    python3 scripts/make_assets.py

Outputs (into site/assets/):
    x-avatar.png      400x400    X / profile avatar
    x-banner.png      1500x500   X header banner
    token-logo.png    1024x1024  square token / app icon
    og.png            1200x630   Open Graph / link preview

No system fonts are assumed; fonts are loaded from a known local path.
"""

from __future__ import annotations

import math
import os
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

# ---- palette (locked to site/index.html) ---------------------------------
PAPER = (7, 21, 18)         # --paper   #071512
PAPER2 = (13, 33, 28)       # --paper-2 #0D211C
PANEL = (4, 16, 13)         # --panel   #04100D
INK = (226, 244, 236)       # --ink     #E2F4EC
INK_SOFT = (150, 190, 176)  # --ink-soft (muted teal)
INK_FAINT = (92, 128, 116)  # --ink-faint
STAMP = (255, 107, 53)      # --stamp   #FF6B35 (contraband orange)
TEAL = (69, 214, 164)       # --ok      #45D6A4 (scanner screen)
LINE = (22, 48, 40)         # --line

HERE = Path(__file__).resolve().parent
OUT = HERE.parent / "assets"
# Spline Sans Mono / IBM Plex Mono .ttf files live here.
# Override with JUKI_FONT_DIR, else drop them in site/scripts/fonts/.
FONT_DIR = Path(os.environ.get("JUKI_FONT_DIR", HERE / "fonts"))
SS = 4  # supersample factor

# The mark, in the favicon's 40x40 coordinate space.
# (cx, cy, r) ink rings, then the single breakout ring drawn in vermilion.
_INK_RINGS = [
    (20.0, 25.0, 6.4),   # face
    (9.5, 22.0, 3.4),
    (11.0, 17.0, 4.3),
    (16.0, 12.0, 4.6),
    (22.0, 11.0, 4.8),
    (28.0, 13.0, 4.4),
    (30.5, 18.5, 3.9),
]
_BREAK_RING = (33.5, 10.5, 3.2)
_MARK_W = 40.0


def _font(name: str, size: int) -> ImageFont.FreeTypeFont:
    return ImageFont.truetype(str(FONT_DIR / name), size)


def _ring(draw: ImageDraw.ImageDraw, cx: float, cy: float, r: float,
          color: tuple[int, int, int], width: float) -> None:
    """Stroked circle (ring outline) centred at (cx, cy)."""
    bbox = (cx - r, cy - r, cx + r, cy + r)
    draw.ellipse(bbox, outline=color, width=max(1, round(width)))


def draw_mark(size: int, cx: float, cy: float, scale: float,
              stroke: float, ink: tuple[int, int, int] = INK,
              stamp: tuple[int, int, int] = STAMP,
              img: Image.Image | None = None) -> Image.Image:
    """Render the ring-cluster mark onto a transparent (or given) layer.

    `cx, cy` is where the centre of the 40x40 mark box lands, `scale` maps one
    mark unit to pixels. Supersampled for clean rings, then downsampled.
    """
    big = size * SS
    layer = Image.new("RGBA", (big, big), (0, 0, 0, 0)) if img is None else img
    d = ImageDraw.Draw(layer)

    def place(mx: float, my: float) -> tuple[float, float]:
        # centre the 40x40 box on (cx, cy)
        px = (cx + (mx - _MARK_W / 2) * scale) * SS
        py = (cy + (my - _MARK_W / 2) * scale) * SS
        return px, py

    w = stroke * scale * SS
    for mx, my, mr in _INK_RINGS:
        px, py = place(mx, my)
        _ring(d, px, py, mr * scale * SS, ink, w)


    bx, by, br = _BREAK_RING
    px, py = place(bx, by)
    _ring(d, px, py, br * scale * SS, stamp, w * 1.18)

    if img is None:
        return layer.resize((size, size), Image.LANCZOS)
    return layer


def _paper(size_wh: tuple[int, int]) -> Image.Image:
    """Dark x-ray-scanner background: teal screen with faint horizontal scanlines."""
    w, h = size_wh
    img = Image.new("RGB", (w, h), PAPER)
    big = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(big)

    # faint horizontal scanlines (the x-ray screen)
    for y in range(0, h, 4):
        d.line([(0, y), (w, y)], fill=(69, 214, 164, 9), width=1)

    img = Image.alpha_composite(img.convert("RGBA"), big).convert("RGB")
    return img


def _vignette(img: Image.Image, strength: float = 0.5) -> Image.Image:
    w, h = img.size
    mask = Image.new("L", (w, h), 0)
    md = ImageDraw.Draw(mask)
    limit = min(w, h) // 2
    for i in range(0, limit, 2):
        a = int(255 * strength * (i / limit) ** 2)
        md.rectangle((i, i, w - i, h - i), outline=a)
    dark = Image.new("RGB", (w, h), (0, 0, 0))
    return Image.composite(dark, img, mask)


# --------------------------------------------------------------------------
def make_avatar() -> None:
    s = 400
    img = _paper((s, s))
    mark = draw_mark(s, s / 2, s / 2, scale=7.2, stroke=2.3)
    # nudge the optical centre: the cluster leans up-right, so drop it slightly
    img.paste(mark, (0, int(s * 0.02)), mark)
    img = _vignette(img, 0.45)
    img.save(OUT / "x-avatar.png")


def make_token_logo() -> None:
    s = 1024
    img = _paper((s, s))
    mark = draw_mark(s, s / 2, s / 2, scale=18.0, stroke=2.25)
    img.paste(mark, (0, int(s * 0.015)), mark)
    img = _vignette(img, 0.5)
    img.save(OUT / "token-logo.png")


def make_banner() -> None:
    w, h = 1500, 500
    img = _paper((w, h))
    d = ImageDraw.Draw(img)

    # X puts a round avatar at the lower-left (~roughly x<340, lower half) and
    # crops the top/bottom on some viewports. Keep the lockup centred and clear
    # of that corner: text block starts well right of the avatar zone.
    x = 430
    word = _font("IBMPlexMono.ttf", 118)
    sub = _font("IBMPlexMono.ttf", 29)
    tiny = _font("IBMPlexMono.ttf", 22)

    d.text((x, 168), "juki", font=word, fill=INK)
    # orange contraband tick under the word
    d.line([(x + 6, 300), (x + 250, 300)], fill=STAMP, width=5)
    d.text((x + 4, 322), "you declared read-only. let's check the bag.",
           font=sub, fill=INK_SOFT)
    d.text((x + 4, 364), "X-RAY LANE · DECLARED vs OBSERVED",
           font=tiny, fill=INK_FAINT)

    # mark on the right, vertically centred and clear of the text
    mx = int(w * 0.90)
    mark = draw_mark(h, mx, int(h * 0.5), scale=8.4, stroke=2.3)
    img.paste(mark, (0, 0), mark)

    img = _vignette(img, 0.42)
    img.save(OUT / "x-banner.png")


def make_og() -> None:
    w, h = 1200, 630
    img = _paper((w, h))
    d = ImageDraw.Draw(img)

    # form code, top-left
    tiny = _font("IBMPlexMono.ttf", 24)
    d.text((80, 74), "X-RAY LANE 01 · CARRY-ON INSPECTION",
           font=tiny, fill=INK_FAINT)

    word = _font("IBMPlexMono.ttf", 150)
    d.text((76, 150), "juki", font=word, fill=INK)
    d.line([(84, 330), (360, 330)], fill=STAMP, width=6)

    sub = _font("IBMPlexMono.ttf", 34)
    d.text((80, 372), "you declared read-only.", font=sub, fill=INK_SOFT)
    d.text((80, 418), "let's check the bag.", font=sub, fill=INK_SOFT)

    foot = _font("IBMPlexMono.ttf", 23)
    d.text((80, 520), "static triage · evidence-backed · zero dependencies",
           font=foot, fill=INK_FAINT)

    # mark, right side
    mark = draw_mark(h, int(w * 0.82), int(h * 0.46), scale=11.0, stroke=2.3)
    img.paste(mark, (0, 0), mark)

    img = _vignette(img, 0.5)
    img.save(OUT / "og.png")


# --------------------------------------------------------------------------
# Contract-address announcement card, styled as a JUKI x-ray scanner readout.
# Override the address with JUKI_CA; chain/ticker with JUKI_CHAIN / JUKI_TICKER.
CA = os.environ.get("JUKI_CA", "0x8850bf76dbecca26dbf08c5ba7d6a3ac5cba0094")
CHAIN = os.environ.get("JUKI_CHAIN", "Robinhood Chain")
TICKER = os.environ.get("JUKI_TICKER", "$JUKI")


def _rounded(d: ImageDraw.ImageDraw, box, radius, **kw) -> None:
    d.rounded_rectangle(box, radius=radius, **kw)


def make_ca_card() -> None:
    """1600x900 'dex scanner' card: scanner chrome framing the live CA."""
    w, h = 1600, 900
    img = _paper((w, h))
    d = ImageDraw.Draw(img)

    f_code = _font("IBMPlexMono.ttf", 26)
    f_word = _font("IBMPlexMono.ttf", 96)
    f_tick = _font("IBMPlexMono.ttf", 40)
    f_lab = _font("IBMPlexMono.ttf", 28)
    f_ca = _font("IBMPlexMono.ttf", 52)
    f_meta = _font("IBMPlexMono.ttf", 28)
    f_tag = _font("IBMPlexMono.ttf", 24)

    # ---- top lane strip ----
    d.text((80, 66), "X-RAY LANE 01 · CONTRACT ON THE BELT", font=f_code, fill=INK_FAINT)
    # small mark top-right
    mark = draw_mark(150, w - 150, 118, scale=3.1, stroke=2.4)
    img.paste(mark, (0, 0), mark)

    # ---- wordmark + ticker ----
    d.text((78, 118), "juki", font=f_word, fill=INK)
    d.line([(84, 232), (300, 232)], fill=STAMP, width=6)
    tw = d.textlength(TICKER, font=f_tick)
    d.text((310, 158), TICKER, font=f_tick, fill=TEAL)
    d.text((310 + tw + 24, 170), "IS LIVE", font=f_lab, fill=INK_SOFT)

    # ---- scanner window holding the CA ----
    panel = (70, 300, w - 70, 640)
    _rounded(d, panel, 10, fill=PANEL, outline=LINE, width=2)

    # chrome bar
    chrome_h = 56
    _rounded(d, (panel[0], panel[1], panel[2], panel[1] + chrome_h), 10,
             fill=PAPER2)
    d.rectangle((panel[0], panel[1] + chrome_h - 10, panel[2], panel[1] + chrome_h),
                fill=PAPER2)
    # three lamps
    ly = panel[1] + chrome_h // 2
    for i, col in enumerate([STAMP, INK_FAINT, INK_FAINT]):
        d.ellipse((panel[0] + 26 + i * 26 - 7, ly - 7,
                   panel[0] + 26 + i * 26 + 7, ly + 7), fill=col)
    d.text((panel[0] + 120, ly - 14), "DECLARED  vs  OBSERVED",
           font=f_tag, fill=INK_FAINT)
    d.text((panel[2] - 190, ly - 14), "chain: " + "4663", font=f_tag, fill=INK_FAINT)

    # scanline beam across the window body
    body_top = panel[1] + chrome_h
    for y in range(body_top, panel[3], 3):
        d.line([(panel[0] + 2, y), (panel[2] - 2, y)], fill=(69, 214, 164, 0))
    beam_y = body_top + 70
    for off in range(-18, 19):
        a = max(0, 60 - abs(off) * 3)
        if a <= 0:
            continue
        line = Image.new("RGBA", (panel[2] - panel[0] - 4, 1), (69, 214, 164, a))
        img.paste(Image.alpha_composite(
            img.convert("RGBA").crop((panel[0] + 2, beam_y + off,
                                      panel[2] - 2, beam_y + off + 1)), line).convert("RGB"),
            (panel[0] + 2, beam_y + off))
    d = ImageDraw.Draw(img)

    # CA label + value
    d.text((panel[0] + 40, body_top + 34), "CONTRACT ADDRESS", font=f_lab, fill=STAMP)
    d.text((panel[0] + 40, body_top + 92), CA, font=f_ca, fill=INK)
    d.text((panel[0] + 40, body_top + 170), CHAIN + "  ·  " + TICKER + "  ·  1,000,000,000 supply",
           font=f_meta, fill=INK_SOFT)

    # ---- verdict stamp, lower-right ----
    sx, sy = w - 470, 690
    sw, sh = 400, 128
    d.rectangle((sx, sy, sx + sw, sy + sh), outline=TEAL, width=4)
    d.text((sx + 24, sy + 16), "VERIFIED", font=f_tick, fill=TEAL)
    d.text((sx + 24, sy + 74), "on-chain · code present · symbol JUKI",
           font=f_tag, fill=INK_SOFT)

    # ---- footer line ----
    d.text((80, 760), "scan every skill pack  ·  declared vs observed  ·  evidence-backed",
           font=f_meta, fill=INK_FAINT)
    d.text((80, 806), "juki.tools  ·  @jukitools", font=f_meta, fill=INK_SOFT)

    img = _vignette(img, 0.5)
    img.save(OUT / "ca-card.png")


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    make_avatar()
    make_token_logo()
    make_banner()
    make_og()
    make_ca_card()
    for p in sorted(OUT.glob("*.png")):
        print(f"wrote {p.relative_to(HERE.parent)}  ({p.stat().st_size // 1024} KiB)")


if __name__ == "__main__":
    main()
