"""Images for LinkedIn Posts: one ready-to-upload picture per post, drawn on the server with Pillow.

1080 × 1350 (4:5 portrait, the size LinkedIn shows largest in the feed). Six designs, one per kind of post:

    photo      a library photo with the headline over a dark fade        (the problem, the view on a change)
    myth       Myth / Fact, two blocks                                    (busting a belief)
    steps      a title and 3-5 numbered points                            (a checklist, a framework's steps)
    quote      a big quote mark and the lesson                            (a story from their career)
    question   the client's question, large                               (a question answered)
    slide      one carousel page: big number, title, text                 (the framework carousel)

Every image carries the member's name and niche at the bottom, in one of four palettes chosen from the member's id,
so two members' posts don't look the same. Text is fitted (size and lines) so it never runs off the picture.
"""
from __future__ import annotations

import hashlib
import io
from functools import lru_cache
from pathlib import Path
from typing import Optional

from PIL import Image, ImageDraw, ImageFont, ImageOps

W, H = 1080, 1350
PAD = 96
FONTS = Path(__file__).resolve().parent.parent / "assets" / "fonts"

PALETTES = [
    {"bg": "#14213D", "ink": "#FFFFFF", "muted": "#B9C2D6", "accent": "#F2B544", "panel": "#1F2E52", "on_accent": "#14213D"},
    {"bg": "#F6F1E7", "ink": "#1B2A22", "muted": "#5B6B60", "accent": "#2F6B4F", "panel": "#EAE2D2", "on_accent": "#FFFFFF"},
    {"bg": "#2B1B3D", "ink": "#FFFFFF", "muted": "#CDBFDC", "accent": "#FF9E7A", "panel": "#3B2852", "on_accent": "#2B1B3D"},
    {"bg": "#F4F6F8", "ink": "#111827", "muted": "#4B5563", "accent": "#0F766E", "panel": "#E3E8ED", "on_accent": "#FFFFFF"},
]


def palette_for(seed: str) -> dict:
    return PALETTES[int(hashlib.sha1((seed or "x").encode()).hexdigest(), 16) % len(PALETTES)]


@lru_cache(maxsize=64)
def _font(weight: str, size: int) -> ImageFont.FreeTypeFont:
    name = {"regular": "Manrope-Regular", "semibold": "Manrope-SemiBold", "bold": "Manrope-Bold",
            "extrabold": "Manrope-ExtraBold"}[weight]
    return ImageFont.truetype(str(FONTS / f"{name}.ttf"), size)


def _wrap(text: str, font, width: int) -> list[str]:
    lines: list[str] = []
    for para in (text or "").split("\n"):
        words, cur = para.split(), ""
        for w in words:
            trial = f"{cur} {w}".strip()
            if font.getlength(trial) <= width or not cur:
                cur = trial
            else:
                lines.append(cur)
                cur = w
        lines.append(cur)
    return [x for x in lines if x] or [""]


def fit(text: str, weight: str, width: int, height: int, big: int, small: int, lh: float = 1.15,
        max_lines: Optional[int] = None) -> tuple[ImageFont.FreeTypeFont, list[str], int]:
    """The largest size (big → small) at which the text fits the box. At the smallest size, lines past the box are
    cut with an ellipsis, so text never spills (the AI's limits make that rare)."""
    for size in range(big, small - 1, -2):
        f = _font(weight, size)
        lines = _wrap(text, f, width)
        line_h = int(size * lh)
        if len(lines) * line_h <= height and (max_lines is None or len(lines) <= max_lines) \
                and all(f.getlength(x) <= width for x in lines):
            return f, lines, line_h
    f = _font(weight, small)
    lines = _wrap(text, f, width)
    line_h = int(small * lh)
    keep = max(1, min(len(lines), height // line_h, max_lines or 99))
    if keep < len(lines):
        lines = lines[:keep]
        last = lines[-1]
        while last and f.getlength(last + "…") > width:
            last = last[:-1]
        lines[-1] = last.rstrip() + "…"
    return f, lines, line_h


def _draw_lines(d: ImageDraw.ImageDraw, x: int, y: int, lines: list[str], f, line_h: int, fill: str) -> int:
    for ln in lines:
        d.text((x, y), ln, font=f, fill=fill)
        y += line_h
    return y


def _footer(d: ImageDraw.ImageDraw, p: dict, name: str, niche: str, ink: Optional[str] = None, muted: Optional[str] = None):
    y = H - PAD - 70
    d.rectangle((PAD, y, PAD + 64, y + 6), fill=p["accent"])
    f1 = _font("bold", 32)
    d.text((PAD, y + 24), (name or "")[:40], font=f1, fill=ink or p["ink"])
    if niche:
        f2, lines, _ = fit(niche, "regular", W - 2 * PAD, 34, 26, 20, max_lines=1)
        d.text((PAD, y + 66), lines[0], font=f2, fill=muted or p["muted"])


def _kicker(d: ImageDraw.ImageDraw, x: int, y: int, text: str, p: dict, color: Optional[str] = None) -> int:
    if not text:
        return y
    f = _font("bold", 28)
    d.text((x, y), text.upper(), font=f, fill=color or p["accent"])
    return y + 60


def _arrow(d: ImageDraw.ImageDraw, x: float, y: float, w: float, color: str, t: float = 8.0) -> None:
    """A right arrow drawn as shapes (the fonts have no arrow glyph). (x, y) is the left end of the shaft's centre."""
    head = w * 0.38
    d.rectangle((x, y - t / 2, x + w - head * 0.6, y + t / 2), fill=color)
    d.polygon([(x + w - head, y - head * 0.62), (x + w, y), (x + w - head, y + head * 0.62)], fill=color)


def _canvas(p: dict) -> tuple[Image.Image, ImageDraw.ImageDraw]:
    im = Image.new("RGB", (W, H), p["bg"])
    return im, ImageDraw.Draw(im)


def _photo(im: Image.Image, data: Optional[bytes], p: dict) -> bool:
    if not data:
        return False
    try:
        ph = Image.open(io.BytesIO(data)).convert("RGB")
    except Exception:  # noqa: BLE001 — a broken photo falls back to the plain design
        return False
    ph = ImageOps.fit(ph, (W, H), Image.LANCZOS, centering=(0.5, 0.4))
    im.paste(ph, (0, 0))
    fade = Image.new("L", (1, H))
    for yy in range(H):                                   # clear at the top, dark from the middle down
        t = max(0.0, (yy / H - 0.18) / 0.82)
        fade.putpixel((0, yy), int(255 * min(0.92, 0.25 + t * 0.95)))
    shade = Image.new("RGB", (W, H), "#0B0F19")
    im.paste(shade, (0, 0), fade.resize((W, H)))
    return True


# ------------------------------------------------------------------ the designs ----
def render(kind: str, img: dict, *, name: str, niche: str, seed: str, photo: Optional[bytes] = None,
           page: Optional[tuple[int, int]] = None) -> bytes:
    p = palette_for(seed)
    im, d = _canvas(p)
    inner = W - 2 * PAD
    top = PAD + 10
    bottom = H - PAD - 120                                  # above the footer
    ink, muted = p["ink"], p["muted"]

    if kind == "photo":
        if _photo(im, photo, p):
            d = ImageDraw.Draw(im)
            ink, muted = "#FFFFFF", "#D5DAE3"
        y0 = int(H * 0.40)
        y = _kicker(d, PAD, y0, img.get("kicker", ""), p)
        f, lines, lh = fit(img.get("headline", ""), "extrabold", inner, bottom - y - 150, 92, 52, 1.08, 5)
        y = _draw_lines(d, PAD, y, lines, f, lh, ink) + 24
        if img.get("subline"):
            f2, l2, lh2 = fit(img["subline"], "regular", inner, bottom - y, 40, 28, 1.3, 3)
            _draw_lines(d, PAD, y, l2, f2, lh2, muted)
        _footer(d, p, name, niche, ink, muted)

    elif kind == "myth":
        y = _kicker(d, PAD, top, img.get("kicker", "") or "Myth vs fact", p)
        half = (bottom - y - 40) // 2
        for i, (label, txt) in enumerate((("MYTH", img.get("myth", "")), ("FACT", img.get("fact", "")))):
            by = y + i * (half + 40)
            fill = p["panel"] if i == 0 else p["accent"]
            tcol = ink if i == 0 else p["on_accent"]
            d.rounded_rectangle((PAD, by, W - PAD, by + half), radius=36, fill=fill)
            d.text((PAD + 48, by + 44), label, font=_font("extrabold", 34), fill=p["accent"] if i == 0 else p["on_accent"])
            f, lines, lh = fit(txt, "bold", inner - 96, half - 150, 64, 34, 1.15)
            _draw_lines(d, PAD + 48, by + 112, lines, f, lh, tcol)
            if i == 0:                                        # struck through: it's the myth
                d.line((PAD + 48, by + 62, PAD + 48 + _font("extrabold", 34).getlength(label), by + 62), fill=p["accent"], width=4)
        _footer(d, p, name, niche)

    elif kind == "steps":
        y = _kicker(d, PAD, top, img.get("kicker", ""), p)
        f, lines, lh = fit(img.get("title", ""), "extrabold", inner, 260, 72, 44, 1.08, 3)
        y = _draw_lines(d, PAD, y, lines, f, lh, ink) + 40
        pts = [x for x in (img.get("points") or []) if x][:5]
        if pts:
            row = (bottom - y) // len(pts)
            for i, ptxt in enumerate(pts):
                ry = y + i * row
                r = 34
                d.ellipse((PAD, ry + 4, PAD + 2 * r, ry + 4 + 2 * r), fill=p["accent"])
                num = str(i + 1)
                nf = _font("extrabold", 34)
                d.text((PAD + r - nf.getlength(num) / 2, ry + 4 + r - 22), num, font=nf, fill=p["on_accent"])
                pf, pl, plh = fit(ptxt, "semibold", inner - 2 * r - 32, row - 24, 42, 26, 1.22)
                _draw_lines(d, PAD + 2 * r + 32, ry + 10, pl, pf, plh, ink)
        _footer(d, p, name, niche)

    elif kind == "quote":
        y = _kicker(d, PAD, top, img.get("kicker", ""), p)
        d.text((PAD - 8, y - 30), "“", font=_font("extrabold", 260), fill=p["accent"])
        y += 200
        f, lines, lh = fit(img.get("quote", ""), "bold", inner, bottom - y - 90, 76, 40, 1.15)
        y = _draw_lines(d, PAD, y, lines, f, lh, ink) + 30
        if img.get("subline"):
            f2, l2, lh2 = fit(img["subline"], "regular", inner, bottom - y, 36, 26, 1.3, 2)
            _draw_lines(d, PAD, y, l2, f2, lh2, muted)
        _footer(d, p, name, niche)

    elif kind == "question":
        y = _kicker(d, PAD, top, img.get("kicker", "") or "A question I get asked", p)
        d.rounded_rectangle((PAD, y, W - PAD, y + 520), radius=40, fill=p["panel"])
        f, lines, lh = fit(img.get("question", ""), "extrabold", inner - 112, 400, 74, 40, 1.12)
        total = len(lines) * lh
        _draw_lines(d, PAD + 56, y + (520 - total) // 2, lines, f, lh, ink)
        tri = [(PAD + 120, y + 518), (PAD + 190, y + 518), (PAD + 120, y + 590)]
        d.polygon(tri, fill=p["panel"])
        if img.get("subline"):
            f2, l2, lh2 = fit(img["subline"], "semibold", inner, bottom - y - 640, 44, 28, 1.25, 4)
            _draw_lines(d, PAD, y + 640, l2, f2, lh2, p["accent"] if p["bg"].startswith("#F") else ink)
        _footer(d, p, name, niche)

    elif kind == "slide":                                   # one carousel page
        n, of = page or (1, 1)
        d.text((PAD, top), f"{n}/{of}", font=_font("bold", 30), fill=muted)
        if img.get("cover"):
            y = _kicker(d, PAD, int(H * 0.28), img.get("kicker", ""), p)
            f, lines, lh = fit(img.get("title", ""), "extrabold", inner, 520, 96, 56, 1.06, 5)
            y = _draw_lines(d, PAD, y, lines, f, lh, ink) + 30
            if img.get("text"):
                f2, l2, lh2 = fit(img["text"], "regular", inner, bottom - y, 40, 28, 1.3, 3)
                _draw_lines(d, PAD, y, l2, f2, lh2, muted)
            sf = _font("bold", 40)
            sx = W - PAD - 250
            d.text((sx, H - PAD - 162), "Swipe", font=sf, fill=p["accent"])
            _arrow(d, sx + sf.getlength("Swipe") + 22, H - PAD - 134, 70, p["accent"], 7)
        else:
            big = img.get("big", "")
            y = int(H * 0.18)
            if img.get("arrow"):
                _arrow(d, PAD, y + 100, 220, p["accent"], 26)
                y += 250
            elif big:
                bf = _font("extrabold", 200)
                d.text((PAD - 6, y), big, font=bf, fill=p["accent"])
                y += 250
            f, lines, lh = fit(img.get("title", ""), "extrabold", inner, 260, 72, 44, 1.08, 3)
            y = _draw_lines(d, PAD, y, lines, f, lh, ink) + 28
            f2, l2, lh2 = fit(img.get("text", ""), "regular", inner, bottom - y, 44, 28, 1.32)
            _draw_lines(d, PAD, y, l2, f2, lh2, muted)
        _footer(d, p, name, niche)
    else:
        raise ValueError(kind)

    buf = io.BytesIO()
    im.save(buf, "PNG", optimize=True)
    return buf.getvalue()


def carousel_pages(car: dict) -> list[dict]:
    """The carousel's pages: a cover, one page per step, and a closing page with the takeaway."""
    steps = [s for s in (car.get("steps") or []) if s.get("title")][:5]
    pages = [{"cover": True, "kicker": car.get("kicker", ""), "title": car.get("title", ""), "text": car.get("subtitle", "")}]
    pages += [{"big": f"{i + 1:02d}", "title": s["title"], "text": s.get("text", "")} for i, s in enumerate(steps)]
    if car.get("takeaway"):
        pages.append({"arrow": True, "title": "The takeaway", "text": car["takeaway"]})
    return pages


def carousel_pdf(car: dict, *, name: str, niche: str, seed: str) -> bytes:
    """The carousel as a PDF: on LinkedIn it is posted as a document, and each page becomes a swipeable slide."""
    pages = carousel_pages(car)
    ims = [Image.open(io.BytesIO(render("slide", pg, name=name, niche=niche, seed=seed, page=(i + 1, len(pages)))))
           .convert("RGB") for i, pg in enumerate(pages)]
    buf = io.BytesIO()
    ims[0].save(buf, "PDF", save_all=True, append_images=ims[1:], resolution=150)
    return buf.getvalue()
