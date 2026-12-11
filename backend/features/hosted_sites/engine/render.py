"""Niche-driven landing-page engine for the Editorial Website Builder.

The model writes a compact JSON page spec (copy + section mix + industry); this module turns it into a complete,
paste-ready Employz.ai block (fonts + scoped CSS + HTML + JS) on reference-quality components. Design family comes
from the niche, the variant (palette, type pairing, hero layout, shapes, hero tone) from a per-participant seed, so
two consultants in the same industry still get different sites.
"""
from __future__ import annotations

import hashlib
import html
import json
import re
from typing import Any

from .assets import PHOTO_BASE, _library
from .templates import HERO_NAMES, TEMPLATE_COUNT, get_template, layout_css, reorder_sections

E = html.escape

# --------------------------------------------------------------------------- design families
FAMILIES: dict[str, dict[str, Any]] = {
    "manufacturing": {
        "keys": "manufactur|factory|\\bplant|automotive|\\bauto\\b|auto-?component|component|industrial|supply chain|operations|\\blean\\b|production|engineering|textile|chemical|packag",
        "motif": "gears", "tags": "industry,manufacturing,workspace",
        "palettes": [
            {"ink": "#0E1B2E", "ink2": "#15284A", "accent": "#F2A33A", "accent2": "#D9871A", "glow": "#2E6BFF", "mist": "#F3F5F9", "text": "#172033", "muted": "#5B6578"},
            {"ink": "#1B1F24", "ink2": "#2A3038", "accent": "#E8542E", "accent2": "#C43F1D", "glow": "#4FA3FF", "mist": "#F5F3EF", "text": "#1E2228", "muted": "#626A75"},
            {"ink": "#0B2F2A", "ink2": "#124740", "accent": "#F6C445", "accent2": "#D8A820", "glow": "#2BC4A8", "mist": "#F2F6F4", "text": "#102824", "muted": "#51655F"},
        ],
    },
    "finance": {
        "keys": "finance|financ|cash|cfo|working capital|treasury|account|audit|tax|invest|wealth|bank|credit|profit|cost|pricing|m&a|valuation",
        "motif": "bars", "tags": "finance,documents,meeting",
        "palettes": [
            {"ink": "#0C1C47", "ink2": "#132A66", "accent": "#2F6BFF", "accent2": "#1E4FD6", "glow": "#36D1C4", "mist": "#EEF3FF", "text": "#1C2440", "muted": "#59627E"},
            {"ink": "#101828", "ink2": "#1D2939", "accent": "#12B76A", "accent2": "#039855", "glow": "#7CD4FD", "mist": "#F2F7F4", "text": "#141B2A", "muted": "#5C6677"},
            {"ink": "#1A1333", "ink2": "#27204B", "accent": "#C9A54B", "accent2": "#A8873A", "glow": "#8B7BFF", "mist": "#F6F4FB", "text": "#1E1836", "muted": "#66607E"},
        ],
    },
    "sales": {
        "keys": "sales|revenue|growth|pipeline|go-to-market|gtm|business development|b2b|lead|conversion|export|distribution|dealer|channel",
        "motif": "arrow", "tags": "meeting,sales,city",
        "palettes": [
            {"ink": "#17112B", "ink2": "#241B40", "accent": "#FF5A3C", "accent2": "#E0442A", "glow": "#FFB21E", "mist": "#FBF4F1", "text": "#1E1830", "muted": "#6A6280"},
            {"ink": "#0A2540", "ink2": "#0F3A63", "accent": "#00C2A8", "accent2": "#00A08A", "glow": "#60A5FA", "mist": "#EFF6F6", "text": "#0F2238", "muted": "#53657A"},
            {"ink": "#1F1A17", "ink2": "#2E2723", "accent": "#F4B400", "accent2": "#D49B00", "glow": "#FF7A59", "mist": "#F8F5F0", "text": "#231D19", "muted": "#6B625C"},
        ],
    },
    "people": {
        "keys": "\\bhr\\b|people|talent|hiring|recruit|culture|leadership|team|coach|organi[sz]ation|performance|succession|training|l&d|learning",
        "motif": "nodes", "tags": "team,meeting,portrait",
        "palettes": [
            {"ink": "#2B1E3A", "ink2": "#3B2A52", "accent": "#F28B6B", "accent2": "#D96F50", "glow": "#9DB4FF", "mist": "#FAF4F2", "text": "#2A2238", "muted": "#6E6480"},
            {"ink": "#163832", "ink2": "#1F4D45", "accent": "#F2C14E", "accent2": "#D4A72E", "glow": "#7FD1B9", "mist": "#F3F7F5", "text": "#17302B", "muted": "#58706A"},
            {"ink": "#1B2A41", "ink2": "#253A5A", "accent": "#FF8A5B", "accent2": "#E6703F", "glow": "#5BC0EB", "mist": "#F2F5FA", "text": "#1A2638", "muted": "#5F6B80"},
        ],
    },
    "tech": {
        "keys": "\\bai\\b|automation|digital|software|saas|data|analytics|technology|tech|cloud|erp|crm|it\\b|cyber|product|app",
        "motif": "circuit", "tags": "technology,workspace,abstract",
        "palettes": [
            {"ink": "#0B1020", "ink2": "#131B33", "accent": "#36D1C4", "accent2": "#1FB3A6", "glow": "#2F6BFF", "mist": "#EEF2FA", "text": "#141A2E", "muted": "#5A6380"},
            {"ink": "#0F172A", "ink2": "#1E293B", "accent": "#FFB21E", "accent2": "#E29A0C", "glow": "#38BDF8", "mist": "#F1F5F9", "text": "#0F1A2E", "muted": "#566078"},
            {"ink": "#111111", "ink2": "#1F1F1F", "accent": "#B6FF3B", "accent2": "#93D61F", "glow": "#5EEAD4", "mist": "#F4F6F2", "text": "#161616", "muted": "#60665E"},
        ],
    },
    "health": {
        "keys": "health|hospital|clinic|doctor|medical|pharma|wellness|patient|dental|diagnostic|care",
        "motif": "pulse", "tags": "healthcare,portrait,light",
        "palettes": [
            {"ink": "#0D3B4F", "ink2": "#145268", "accent": "#2BC4A8", "accent2": "#1CA58C", "glow": "#9DDCF9", "mist": "#F0F7F8", "text": "#12303E", "muted": "#556C76"},
            {"ink": "#1E2A3A", "ink2": "#2B3B52", "accent": "#FF7E6B", "accent2": "#E6624F", "glow": "#7CC7FF", "mist": "#F5F6F8", "text": "#1C2738", "muted": "#5F6B7C"},
            {"ink": "#19323C", "ink2": "#244651", "accent": "#F5B700", "accent2": "#D39E00", "glow": "#64D2C6", "mist": "#F3F6F6", "text": "#172C34", "muted": "#586C72"},
        ],
    },
    "education": {
        "keys": "educat|school|college|university|edtech|teacher|student|course|academy|institute|skill",
        "motif": "book", "tags": "education,workspace,light",
        "palettes": [
            {"ink": "#23223A", "ink2": "#322F52", "accent": "#FF9F1C", "accent2": "#E6880A", "glow": "#7B8CFF", "mist": "#F6F5FA", "text": "#232238", "muted": "#67647E"},
            {"ink": "#153B50", "ink2": "#1E5270", "accent": "#F25F5C", "accent2": "#D74845", "glow": "#70C1FF", "mist": "#F1F6F9", "text": "#13303F", "muted": "#566C78"},
            {"ink": "#1F2A1C", "ink2": "#2D3C28", "accent": "#F2C94C", "accent2": "#D6AD2E", "glow": "#9BE37D", "mist": "#F4F6F1", "text": "#1D271B", "muted": "#5F6A5A"},
        ],
    },
    "marketing": {
        "keys": "market|brand|content|linkedin|social|creative|design|pr\\b|communication|storytell|launch|d2c|retail|e-?commerce|hospitality|food|restaurant|real estate",
        "motif": "orbs", "tags": "creative,city,abstract",
        "palettes": [
            {"ink": "#1A1026", "ink2": "#2A1B3D", "accent": "#FF4D6D", "accent2": "#E13457", "glow": "#FFB21E", "mist": "#FBF3F5", "text": "#221830", "muted": "#6D6078"},
            {"ink": "#0E2433", "ink2": "#173649", "accent": "#FFC857", "accent2": "#E6AE3B", "glow": "#4CC9F0", "mist": "#F1F6F8", "text": "#102230", "muted": "#566874"},
            {"ink": "#2A1E16", "ink2": "#3D2C20", "accent": "#F26B3A", "accent2": "#D65426", "glow": "#F9C784", "mist": "#FAF5F0", "text": "#271D16", "muted": "#6F6258"},
        ],
    },
    "legal": {
        "keys": "legal|law|compliance|contract|governance|regulat|policy|risk|esg|sustainab|csr|quality|iso|certif",
        "motif": "rings", "tags": "documents,architecture,meeting",
        "palettes": [
            {"ink": "#14213D", "ink2": "#1E2F55", "accent": "#C9A54B", "accent2": "#A98835", "glow": "#7B9CFF", "mist": "#F3F4F8", "text": "#141E36", "muted": "#5B657D"},
            {"ink": "#1C1C1C", "ink2": "#2B2B2B", "accent": "#D00000", "accent2": "#A80000", "glow": "#9A9A9A", "mist": "#F5F5F5", "text": "#1A1A1A", "muted": "#666666"},
            {"ink": "#1F3A2E", "ink2": "#2C5141", "accent": "#E0B15C", "accent2": "#C2953F", "glow": "#8ED1B0", "mist": "#F2F6F3", "text": "#1B3128", "muted": "#59695F"},
        ],
    },
    "general": {
        "keys": "",
        "motif": "orbs", "tags": "meeting,workspace,city",
        "palettes": [
            {"ink": "#0C1C47", "ink2": "#132A66", "accent": "#2F6BFF", "accent2": "#1E4FD6", "glow": "#36D1C4", "mist": "#EEF3FF", "text": "#1C2440", "muted": "#59627E"},
            {"ink": "#1A1A1A", "ink2": "#2A2A2A", "accent": "#FFB21E", "accent2": "#E29A0C", "glow": "#5BC0EB", "mist": "#F6F4EF", "text": "#1C1C1C", "muted": "#646464"},
            {"ink": "#132A3A", "ink2": "#1C3C52", "accent": "#FF6B4A", "accent2": "#E65233", "glow": "#6FD3C8", "mist": "#F1F5F7", "text": "#13283A", "muted": "#58697A"},
        ],
    },
}

FONTS = [
    ("Bricolage Grotesque", "Instrument Sans", "family=Bricolage+Grotesque:opsz,wdth,wght@12..96,75..100,400..800&family=Instrument+Sans:wght@400;500;600;700"),
    ("Sora", "Manrope", "family=Sora:wght@500;600;700;800&family=Manrope:wght@400;500;600;700"),
    ("Space Grotesk", "DM Sans", "family=Space+Grotesk:wght@500;600;700&family=DM+Sans:wght@400;500;600;700"),
    ("Fraunces", "Inter", "family=Fraunces:opsz,wght@9..144,500;9..144,700;9..144,800&family=Inter:wght@400;500;600;700"),
    ("Outfit", "Nunito Sans", "family=Outfit:wght@500;600;700;800&family=Nunito+Sans:wght@400;500;600;700"),
    ("Syne", "Instrument Sans", "family=Syne:wght@600;700;800&family=Instrument+Sans:wght@400;500;600;700"),
]

HERO_LAYOUTS = ["split", "photo", "centered"]
SHAPES = [("pill", "999px", "22px"), ("soft", "14px", "22px"), ("sharp", "4px", "8px")]


def detect_family(industry: str, extra: str = "") -> str:
    blob = f"{industry} {extra}".lower()
    if industry and industry.lower().strip() in FAMILIES:
        return industry.lower().strip()
    for name, fam in FAMILIES.items():
        if fam["keys"] and re.search(fam["keys"], blob):
            return name
    return "general"


def seed_from(user_id: str, salt: str = "") -> int:
    return int(hashlib.sha256(f"{user_id}:{salt}".encode()).hexdigest()[:8], 16)


def pick_variant(family: str, seed: int, mood: str = "") -> dict[str, Any]:
    fam = FAMILIES[family]
    pal = fam["palettes"][seed % len(fam["palettes"])]
    font = FONTS[(seed // 3) % len(FONTS)]
    hero = HERO_LAYOUTS[(seed // 7) % len(HERO_LAYOUTS)]
    shape = SHAPES[(seed // 11) % len(SHAPES)]
    dark_hero = (seed // 13) % 2 == 0
    if mood == "premium":
        dark_hero = True
    elif mood == "calm":
        dark_hero = False
    return {"family": family, "palette": pal, "display": font[0], "body": font[1], "font_css": font[2], "hero": hero,
            "radius": shape[1], "card_radius": shape[2], "shape": shape[0], "dark_hero": dark_hero, "motif": fam["motif"]}


# --------------------------------------------------------------------------- helpers
def _photo_url(ref: str | None, w: int = 1200) -> str | None:
    if not ref:
        return None
    if ref.startswith(("http", "/api/")):  # a URL, or a member upload served by the hub
        return ref
    for p in _library():
        if p["code"] == ref or p["id"] == ref:
            return f"{PHOTO_BASE}{p['id']}?auto=format&fit=crop&w={w}&q=80"
    return None


def _photo_alt(ref: str | None) -> str:
    for p in _library():
        if p["code"] == ref or p["id"] == ref:
            return p["alt"]
    return ""


def _t(s: Any) -> str:
    """Escape text; [[phrase]] becomes the accent highlight span."""
    s = E(str(s or ""))
    return re.sub(r"\[\[(.+?)\]\]", r'<span class="ed-hl">\1</span>', s)


def _items(xs: Any) -> list:
    return [x for x in (xs or []) if x]


ICON_PATHS = {
    "tick": "M5 12.5l4.2 4.2L19 7",
    "arrow": "M5 12h14M13 6l6 6-6 6",
    "plus": "M12 5v14M5 12h14",
    "quote": "M7 7h5v5H9c0 2 1 3 3 3v2c-3 0-5-2-5-5V7zm8 0h5v5h-3c0 2 1 3 3 3v2c-3 0-5-2-5-5V7z",
    "mail": "M3 6h18v12H3zM3 7l9 6 9-6",
    "phone": "M6 3h4l2 5-2.5 1.5a11 11 0 005 5L16 12l5 2v4a2 2 0 01-2 2A16 16 0 014 5a2 2 0 012-2z",
    "whatsapp": "M4 20l1.5-4A8 8 0 1112 20a8 8 0 01-4-1zM9 9c0 4 2 6 6 6l1-2-2-1-1 1a5 5 0 01-2-2l1-1-1-2z",
    "linkedin": "M5 9v10M5 5v.5M10 19v-6a3 3 0 016 0v6M10 9v10",
    "pin": "M12 21s-6-6-6-11a6 6 0 0112 0c0 5-6 11-6 11zm0-9a2 2 0 100-4 2 2 0 000 4z",
    "menu": "M4 7h16M4 12h16M4 17h16",
    "close": "M6 6l12 12M18 6L6 18",
    "x": "M6 6l12 12M18 6L6 18",
    "clock": "M12 7v5l3 2M12 21a9 9 0 100-18 9 9 0 000 18z",
    "calendar": "M4 6h16v14H4zM4 10h16M8 3v4M16 3v4",
}


def _icon(name: str, cls: str = "ed-ic") -> str:
    d = ICON_PATHS.get(name, ICON_PATHS["arrow"])
    return f'<svg class="{cls}" viewBox="0 0 24 24" aria-hidden="true"><path d="{d}"/></svg>'


def _btn(label: str, url: str, kind: str = "pri", icon: bool = True) -> str:
    ext = ' target="_blank" rel="noopener"' if url.startswith("http") else ""
    return f'<a class="ed-btn ed-btn-{kind}" href="{E(url or "#")}"{ext}>{_t(label)}{_icon("arrow", "ed-ic ed-ic-sm") if icon else ""}</a>'


def _ticks(items: list, cls: str = "ed-ticks", icon: str = "tick") -> str:
    return f'<ul class="{cls}">' + "".join(f"<li>{_icon(icon)}<span>{_t(x)}</span></li>" for x in items) + "</ul>"


def _lay(v: dict | None, key: str) -> int:
    """Layout choice for one dimension; 0 (the original layout) when no template is assigned."""
    return ((v or {}).get("L") or {}).get(key, 0)


def _tone(v: dict, default: str) -> str:
    return v["tone"] if "tone" in v else default


def _head(sec: dict, center: bool = False, v: dict | None = None, style: int | None = None) -> str:
    style = _lay(v, "heads") if style is None else style
    top = []
    if sec.get("eyebrow"):
        top.append(f'<p class="ed-eyebrow">{_t(sec["eyebrow"])}</p>')
    if sec.get("headline"):
        top.append(f'<h2 class="ed-h2">{_t(sec["headline"])}</h2>')
    lede = f'<p class="ed-lede">{_t(sec.get("lede") or sec.get("text"))}</p>' if sec.get("lede") or sec.get("text") else ""
    if not top and not lede:
        return ""
    if style == 2 and top and lede:
        return f'<div class="ed-sec-head ed-hd-split"><div>{"".join(top)}</div>{lede}</div>'
    return f'<div class="ed-sec-head{" ed-center" if center or style == 1 else ""}">' + "".join(top) + lede + "</div>"


def _cards(items: list, style: int) -> str:
    if style == 1:
        return '<div class="ed-index">' + "".join(f'<article class="ed-idx"><div class="ed-num">{i + 1:02d}</div><h3>{_t(c.get("title"))}</h3><p>{_t(c.get("text"))}</p></article>' for i, c in enumerate(items)) + "</div>"
    if style == 2:
        return '<div class="ed-grid ed-tiles">' + "".join(f'<article class="ed-card ed-tile"><span class="ed-tile-ic">{_icon("tick")}</span><div><h3>{_t(c.get("title"))}</h3><p>{_t(c.get("text"))}</p></div></article>' for c in items) + "</div>"
    return '<div class="ed-grid">' + "".join(f'<article class="ed-card"><div class="ed-num">{i + 1:02d}</div><h3>{_t(c.get("title"))}</h3><p>{_t(c.get("text"))}</p></article>' for i, c in enumerate(items)) + "</div>"


def _card_style(v: dict, offset: int) -> int:
    return (v["L"]["cards"] + offset) % 3 if v.get("L") else 0


def _fallback_photo(v: dict) -> str | None:
    """Library photo matching the niche family, for the photo hero when the page spec names none."""
    tags = set((v.get("tags") or FAMILIES[v["family"]]["tags"]).split(","))
    pool = [p for p in _library() if tags & set(p["tags"].split(","))] or _library()
    return _photo_url(pool[v.get("seed", 0) % len(pool)]["code"], 1000)


# --------------------------------------------------------------------------- motifs (hero visual)
def _motif(kind: str) -> str:
    """Abstract animated visual in the palette; ~600 chars of SVG each."""
    if kind == "gears":
        inner = ('<g class="ed-spin"><circle cx="150" cy="150" r="78" fill="none" stroke="var(--accent)" stroke-width="18" stroke-dasharray="22 14"/></g>'
                 '<g class="ed-spin-r"><circle cx="268" cy="98" r="44" fill="none" stroke="var(--glow)" stroke-width="12" stroke-dasharray="14 10"/></g>'
                 '<circle cx="150" cy="150" r="34" fill="var(--accent)"/><circle cx="268" cy="98" r="16" fill="var(--glow)"/>'
                 '<path d="M60 300h260" stroke="rgba(255,255,255,.25)" stroke-width="2" stroke-dasharray="4 8"/>')
    elif kind == "bars":
        inner = "".join(f'<rect class="ed-rise" x="{50 + i * 48}" y="{300 - h}" width="30" height="{h}" rx="6" fill="{"var(--accent)" if i % 2 else "var(--glow)"}" style="animation-delay:{i * .12}s"/>'
                        for i, h in enumerate([90, 140, 120, 190, 170, 240])) + '<path d="M50 60L330 60" stroke="rgba(255,255,255,.18)" stroke-dasharray="4 8"/><circle cx="330" cy="60" r="10" fill="var(--accent)"/>'
    elif kind == "arrow":
        inner = ('<path class="ed-draw" d="M40 280C120 260 160 200 200 160S280 90 330 70" fill="none" stroke="var(--accent)" stroke-width="14" stroke-linecap="round"/>'
                 '<path d="M290 62l44 4-14 42" fill="none" stroke="var(--accent)" stroke-width="14" stroke-linecap="round" stroke-linejoin="round"/>'
                 '<circle cx="90" cy="268" r="10" fill="var(--glow)"/><circle cx="200" cy="160" r="10" fill="var(--glow)"/>')
    elif kind == "nodes":
        pts = [(80, 120), (200, 70), (300, 150), (120, 260), (250, 270)]
        inner = "".join(f'<path d="M{a[0]} {a[1]}L{b[0]} {b[1]}" stroke="rgba(255,255,255,.25)" stroke-width="2"/>' for a in pts for b in pts if a < b)
        inner += "".join(f'<circle class="ed-float" cx="{x}" cy="{y}" r="{18 if i % 2 else 26}" fill="{"var(--accent)" if i % 2 else "var(--glow)"}" style="animation-delay:{i * .3}s"/>' for i, (x, y) in enumerate(pts))
    elif kind == "circuit":
        inner = ('<path d="M40 100h120l40 40h120M40 200h80l40-40h80l40 40h60M40 300h260" fill="none" stroke="rgba(255,255,255,.22)" stroke-width="3"/>'
                 '<circle class="ed-pulse" cx="200" cy="140" r="12" fill="var(--accent)"/><circle class="ed-pulse" cx="240" cy="160" r="9" fill="var(--glow)" style="animation-delay:.4s"/>'
                 '<rect x="250" y="80" width="80" height="40" rx="8" fill="var(--accent)"/><rect x="60" y="230" width="100" height="40" rx="8" fill="var(--glow)"/>')
    elif kind == "pulse":
        inner = ('<path class="ed-draw" d="M20 180h80l30-70 40 150 40-120 30 40h120" fill="none" stroke="var(--accent)" stroke-width="10" stroke-linecap="round" stroke-linejoin="round"/>'
                 '<circle cx="330" cy="180" r="14" fill="var(--glow)"/>')
    elif kind == "book":
        inner = ('<path d="M60 90q90-30 120 10 30-40 120-10v190q-90-30-120 10-30-40-120-10z" fill="rgba(255,255,255,.08)" stroke="var(--accent)" stroke-width="8" stroke-linejoin="round"/>'
                 '<path d="M180 100v190" stroke="var(--accent)" stroke-width="8"/><circle class="ed-float" cx="290" cy="70" r="22" fill="var(--glow)"/>')
    elif kind == "rings":
        inner = ('<circle class="ed-spin" cx="180" cy="180" r="120" fill="none" stroke="var(--accent)" stroke-width="10" stroke-dasharray="60 30"/>'
                 '<circle class="ed-spin-r" cx="180" cy="180" r="80" fill="none" stroke="var(--glow)" stroke-width="8" stroke-dasharray="30 20"/><circle cx="180" cy="180" r="34" fill="var(--accent)"/>')
    else:  # orbs
        inner = ('<circle class="ed-float" cx="140" cy="150" r="90" fill="var(--accent)" opacity=".9"/><circle class="ed-float" cx="250" cy="220" r="60" fill="var(--glow)" opacity=".85" style="animation-delay:.6s"/>'
                 '<circle cx="270" cy="90" r="22" fill="rgba(255,255,255,.7)"/><path d="M40 320h300" stroke="rgba(255,255,255,.25)" stroke-dasharray="4 8"/>')
    return f'<svg class="ed-motif" viewBox="0 0 360 360" aria-hidden="true">{inner}</svg>'


# --------------------------------------------------------------------------- CSS
def build_css(v: dict[str, Any]) -> str:
    p = v["palette"]
    hero_bg = f"background:{p['ink']};color:#fff" if v["dark_hero"] else f"background:{p['mist']};color:{p['text']}"
    hero_sub = "rgba(255,255,255,.78)" if v["dark_hero"] else p["muted"]
    hero_pill = "rgba(255,255,255,.12);color:#fff;border:1px solid rgba(255,255,255,.22)" if v["dark_hero"] else f"#fff;color:{p['ink']};border:1px solid rgba(0,0,0,.08)"
    return f"""/* Break out of Employz.ai container to full browser width */
.ed-site{{width:100vw !important;max-width:100vw !important;position:relative;left:50%;margin-left:-50vw !important}}
html,body{{overflow-x:hidden}}
.ed-site .ed-brand-name,.ed-site .ed-brand-line{{display:block}}
.ed-site{{--ink:{p['ink']};--ink2:{p['ink2']};--accent:{p['accent']};--accent2:{p['accent2']};--glow:{p['glow']};--mist:{p['mist']};--text:{p['text']};--muted:{p['muted']};--r:{v['radius']};--rc:{v['card_radius']};--display:'{v['display']}',system-ui,sans-serif;--body:'{v['body']}',system-ui,-apple-system,'Segoe UI',Roboto,Arial,sans-serif;font-family:var(--body);color:var(--text);background:#fff;line-height:1.6;-webkit-font-smoothing:antialiased;overflow:hidden}}
.ed-site,.ed-site *,.ed-site *::before,.ed-site *::after{{box-sizing:border-box}}
.ed-site h1,.ed-site h2,.ed-site h3,.ed-site p,.ed-site ul,.ed-site figure{{margin:0;padding:0}}
.ed-site ul{{list-style:none}}.ed-site a{{color:inherit;text-decoration:none}}.ed-site img{{max-width:100%;display:block}}
.ed-site .ed-wrap{{max-width:1180px;margin:0 auto;padding:0 clamp(16px,4vw,48px)}}
.ed-site .ed-ic{{width:20px;height:20px;fill:none;stroke:currentColor;stroke-width:2;stroke-linecap:round;stroke-linejoin:round;flex:none}}.ed-site .ed-ic-sm{{width:16px;height:16px}}
.ed-site .ed-btn{{display:inline-flex;align-items:center;gap:.55rem;padding:.95rem 1.5rem;border-radius:var(--r);font-weight:700;font-size:1rem;line-height:1;transition:transform .18s,background-color .18s,box-shadow .18s;white-space:nowrap}}
.ed-site .ed-btn:hover{{transform:translateY(-2px)}}.ed-site .ed-btn:focus-visible{{outline:3px solid var(--glow);outline-offset:2px}}
.ed-site .ed-btn-pri{{background:var(--accent) !important;color:var(--ink) !important;box-shadow:0 10px 30px -12px var(--accent)}}.ed-site .ed-btn-pri:hover{{background:var(--accent2) !important}}
.ed-site .ed-btn-ghost{{background:transparent !important;color:inherit !important;border:1.5px solid currentColor}}
.ed-site .ed-eyebrow{{display:inline-flex;align-items:center;gap:.5rem;font-size:.78rem;font-weight:700;letter-spacing:.12em;text-transform:uppercase;color:var(--accent2);margin-bottom:.9rem}}.ed-site .ed-eyebrow::before{{content:"";width:22px;height:2px;background:var(--accent)}}
.ed-site .ed-h2{{font-family:var(--display);font-weight:800;font-size:clamp(1.9rem,4vw,3rem);line-height:1.08;letter-spacing:-.02em;color:var(--ink)}}
.ed-site .ed-lede{{font-size:clamp(1.05rem,1.6vw,1.25rem);color:var(--muted);max-width:62ch;margin-top:1rem}}
.ed-site .ed-sec-head{{max-width:760px;margin-bottom:clamp(1.6rem,4vw,3rem)}}.ed-site .ed-center{{text-align:center;margin-left:auto;margin-right:auto}}.ed-site .ed-center .ed-lede{{margin-left:auto;margin-right:auto}}
.ed-site .ed-hl{{color:var(--accent);background:linear-gradient(transparent 68%,color-mix(in srgb,var(--accent) 28%,transparent) 68%)}}
.ed-site .ed-sec{{padding:clamp(3.5rem,8vw,6.5rem) 0}}.ed-site .ed-soft{{background:var(--mist)}}.ed-site .ed-dark{{background:var(--ink);color:#fff}}.ed-site .ed-dark .ed-h2{{color:#fff}}.ed-site .ed-dark .ed-lede{{color:rgba(255,255,255,.75)}}.ed-site .ed-dark .ed-eyebrow{{color:var(--accent)}}
/* topline */
.ed-site .ed-head{{{hero_bg}}}.ed-site .ed-top{{display:flex;align-items:center;justify-content:space-between;gap:1rem;padding:1rem 0}}.ed-site .ed-brand{{display:flex;align-items:center;gap:.7rem;font-family:var(--display);font-weight:800;font-size:1.1rem;letter-spacing:-.01em}}
.ed-site .ed-mark{{width:38px;height:38px;border-radius:var(--rc);background:var(--accent);color:var(--ink);display:grid;place-items:center;font-weight:800;font-size:.95rem}}.ed-site .ed-brand img{{height:40px;width:auto}}
.ed-site .ed-brand-line{{font-family:var(--body);font-weight:500;font-size:.72rem;opacity:.7;letter-spacing:.04em}}
.ed-site .ed-nav{{display:flex;align-items:center;gap:1.6rem;font-weight:600;font-size:.95rem}}.ed-site .ed-nav a{{opacity:.85;border-bottom:2px solid transparent;padding:.2rem 0;transition:opacity .15s,border-color .15s}}.ed-site .ed-nav a:hover{{opacity:1;border-color:var(--accent)}}
.ed-site .ed-nav-toggle{{display:none;background:transparent;border:1.5px solid currentColor;color:inherit;border-radius:10px;width:42px;height:42px;place-items:center;cursor:pointer}}
@media(max-width:860px){{.ed-site .ed-nav{{display:none;position:absolute;left:0;right:0;top:100%;flex-direction:column;align-items:flex-start;gap:0;background:var(--ink);color:#fff;padding:.5rem 1rem 1rem;z-index:20;border-radius:0 0 18px 18px}}.ed-site .ed-nav.is-open{{display:flex}}.ed-site .ed-nav a{{padding:.8rem 0;width:100%;border-bottom:1px solid rgba(255,255,255,.1)}}.ed-site .ed-nav-toggle{{display:grid}}.ed-site .ed-top{{position:relative}}.ed-site .ed-top .ed-btn{{display:none}}}}
/* hero */
.ed-site .ed-hero{{{hero_bg};position:relative;overflow:hidden}}.ed-site .ed-hero::before{{content:"";position:absolute;inset:auto -10% -40% auto;width:60vw;height:60vw;max-width:720px;max-height:720px;border-radius:50%;background:radial-gradient(closest-side,color-mix(in srgb,var(--glow) {'35' if v['dark_hero'] else '22'}%,transparent),transparent);pointer-events:none}}
.ed-site .ed-hero-grid{{display:grid;grid-template-columns:1.1fr .9fr;gap:clamp(2rem,5vw,4.5rem);align-items:center;padding:clamp(2.5rem,6vw,5.5rem) 0 clamp(3rem,7vw,6rem);position:relative}}
.ed-site .ed-hero-centered .ed-hero-grid{{grid-template-columns:1fr;text-align:center;justify-items:center}}.ed-site .ed-hero-centered .ed-hero-copy{{max-width:820px}}.ed-site .ed-hero-centered .ed-cta-row,.ed-site .ed-hero-centered .ed-assure{{justify-content:center}}
.ed-site .ed-pill{{display:inline-flex;align-items:center;gap:.5rem;background:{hero_pill};border-radius:999px;padding:.4rem .9rem;font-size:.8rem;font-weight:700;letter-spacing:.06em;text-transform:uppercase;margin-bottom:1.3rem}}.ed-site .ed-pill i{{width:8px;height:8px;border-radius:50%;background:var(--accent);box-shadow:0 0 0 4px color-mix(in srgb,var(--accent) 30%,transparent)}}
.ed-site .ed-h1{{font-family:var(--display);font-weight:800;font-size:clamp(2.3rem,5.4vw,4.4rem);line-height:1.02;letter-spacing:-.03em}}
.ed-site .ed-hero-sub{{font-size:clamp(1.08rem,1.7vw,1.3rem);color:{hero_sub};margin-top:1.3rem;max-width:58ch}}
.ed-site .ed-cta-row{{display:flex;flex-wrap:wrap;gap:.8rem;margin-top:2rem}}
.ed-site .ed-assure{{display:flex;flex-wrap:wrap;gap:.6rem 1.4rem;margin-top:1.4rem;font-size:.92rem;color:{hero_sub}}}.ed-site .ed-assure li{{display:flex;align-items:center;gap:.45rem}}.ed-site .ed-assure .ed-ic{{color:var(--accent);width:18px;height:18px}}
.ed-site .ed-visual{{position:relative;aspect-ratio:1/1;max-width:520px;width:100%;justify-self:center}}.ed-site .ed-plate{{position:absolute;inset:0;border-radius:28px;background:{'rgba(255,255,255,.07)' if v['dark_hero'] else '#fff'};border:1px solid {'rgba(255,255,255,.16)' if v['dark_hero'] else 'rgba(0,0,0,.06)'};backdrop-filter:blur(14px);box-shadow:0 40px 80px -40px rgba(0,0,0,.45)}}
.ed-site .ed-motif{{position:absolute;inset:6%;width:88%;height:88%}}.ed-site .ed-visual-photo{{aspect-ratio:4/5;max-height:560px;border-radius:28px;overflow:hidden;box-shadow:0 40px 80px -40px rgba(0,0,0,.5)}}.ed-site .ed-visual-photo img{{width:100%;height:100%;object-fit:cover}}
.ed-site .ed-chip{{position:absolute;background:var(--ink);color:#fff;border-radius:14px;padding:.7rem .9rem;font-size:.82rem;line-height:1.25;box-shadow:0 20px 40px -20px rgba(0,0,0,.6);border:1px solid rgba(255,255,255,.12)}}.ed-site .ed-chip b{{display:block;font-family:var(--display);font-size:1.3rem;color:var(--accent)}}.ed-site .ed-chip.c1{{left:-6%;bottom:12%}}.ed-site .ed-chip.c2{{right:-4%;top:10%}}
.ed-site .ed-stats{{display:grid;grid-template-columns:repeat(auto-fit,minmax(150px,1fr));gap:1px;background:rgba(127,127,127,.25);border:1px solid rgba(127,127,127,.25);border-radius:var(--rc);overflow:hidden;margin-top:2.5rem}}.ed-site .ed-stat{{background:{p['ink'] if v['dark_hero'] else '#fff'};padding:1.2rem 1.3rem}}.ed-site .ed-stat b{{display:block;font-family:var(--display);font-size:clamp(1.8rem,3vw,2.6rem);line-height:1;color:var(--accent)}}.ed-site .ed-stat span{{font-size:.88rem;color:{hero_sub}}}
@media(max-width:900px){{.ed-site .ed-hero-grid{{grid-template-columns:1fr}}.ed-site .ed-visual{{max-width:420px}}}}
/* compare */
.ed-site .ed-compare{{display:grid;grid-template-columns:1fr 1fr;gap:1.2rem;margin-top:1rem}}.ed-site .ed-col{{border-radius:var(--rc);padding:1.6rem;border:1px solid rgba(0,0,0,.08);background:#fff}}.ed-site .ed-col.after{{border:2px solid var(--accent);background:color-mix(in srgb,var(--accent) 6%,#fff)}}
.ed-site .ed-col h3{{font-family:var(--display);font-size:1.25rem;margin-bottom:1rem;display:flex;align-items:center;gap:.6rem}}.ed-site .ed-col.before h3 .ed-ic{{color:var(--muted)}}.ed-site .ed-col.after h3 .ed-ic{{color:var(--accent2)}}
.ed-site .ed-ticks li{{display:flex;gap:.7rem;align-items:flex-start;padding:.5rem 0;border-bottom:1px dashed rgba(0,0,0,.08)}}.ed-site .ed-ticks li:last-child{{border:0}}.ed-site .ed-ticks .ed-ic{{color:var(--accent2);margin-top:.2rem}}.ed-site .before .ed-ticks .ed-ic{{color:var(--muted)}}
@media(max-width:760px){{.ed-site .ed-compare{{grid-template-columns:1fr}}}}
/* grid cards */
.ed-site .ed-grid{{display:grid;grid-template-columns:repeat(auto-fit,minmax(240px,1fr));gap:1.2rem}}.ed-site .ed-card{{background:#fff;border:1px solid rgba(0,0,0,.08);border-radius:var(--rc);padding:1.6rem;transition:transform .2s,box-shadow .2s}}.ed-site .ed-card:hover{{transform:translateY(-4px);box-shadow:0 24px 50px -30px rgba(0,0,0,.35)}}
.ed-site .ed-card .ed-num{{font-family:var(--display);font-weight:800;font-size:2rem;color:var(--accent);line-height:1;margin-bottom:.8rem}}.ed-site .ed-card h3{{font-family:var(--display);font-size:1.15rem;margin-bottom:.5rem;color:var(--ink)}}.ed-site .ed-card p{{color:var(--muted);font-size:.98rem}}
.ed-site .ed-dark .ed-card{{background:rgba(255,255,255,.06);border-color:rgba(255,255,255,.14)}}.ed-site .ed-dark .ed-card h3{{color:#fff}}.ed-site .ed-dark .ed-card p{{color:rgba(255,255,255,.72)}}
.ed-site .ed-notfor{{margin-top:2rem;padding:1.2rem 1.5rem;border-radius:var(--rc);background:var(--mist);display:flex;flex-wrap:wrap;gap:.5rem 1.6rem;align-items:center;font-size:.95rem;color:var(--muted)}}.ed-site .ed-notfor b{{color:var(--ink)}}.ed-site .ed-notfor .ed-ic{{width:16px;height:16px;color:var(--muted)}}
/* steps */
.ed-site .ed-steps{{display:grid;gap:1.2rem}}.ed-site .ed-step{{display:grid;grid-template-columns:72px 1fr;gap:1.2rem;align-items:start;padding:1.6rem;border-radius:var(--rc);background:#fff;border:1px solid rgba(0,0,0,.08)}}.ed-site .ed-step.has-img{{grid-template-columns:72px 1fr 220px}}
.ed-site .ed-step-num{{font-family:var(--display);font-weight:800;font-size:2.4rem;line-height:1;color:var(--accent);-webkit-text-stroke:1px var(--accent2)}}.ed-site .ed-step h3{{font-family:var(--display);font-size:1.25rem;color:var(--ink);margin-bottom:.4rem}}.ed-site .ed-step p{{color:var(--muted)}}.ed-site .ed-step img{{aspect-ratio:3/2;object-fit:cover;width:100%;border-radius:12px;max-height:200px}}
.ed-site .ed-dark .ed-step{{background:rgba(255,255,255,.06);border-color:rgba(255,255,255,.14)}}.ed-site .ed-dark .ed-step h3{{color:#fff}}.ed-site .ed-dark .ed-step p{{color:rgba(255,255,255,.72)}}
@media(max-width:760px){{.ed-site .ed-step,.ed-site .ed-step.has-img{{grid-template-columns:1fr}}.ed-site .ed-step img{{order:-1}}}}
/* gains */
.ed-site .ed-gains{{display:grid;grid-template-columns:1fr 1fr;gap:.4rem 2rem}}.ed-site .ed-gains li{{display:flex;gap:.8rem;padding:.9rem 0;border-bottom:1px solid rgba(0,0,0,.08);font-size:1.05rem}}.ed-site .ed-gains .ed-ic{{color:var(--accent2);margin-top:.25rem}}
@media(max-width:760px){{.ed-site .ed-gains{{grid-template-columns:1fr}}}}
/* chat testimonials */
.ed-site .ed-chats{{display:grid;grid-template-columns:repeat(auto-fit,minmax(260px,1fr));gap:1.2rem}}.ed-site .ed-phone{{background:var(--ink2);border:1px solid rgba(255,255,255,.14);border-radius:26px;padding:1rem;color:#fff}}.ed-site .ed-chat-head{{display:flex;align-items:center;gap:.7rem;padding:.3rem .3rem .9rem;border-bottom:1px solid rgba(255,255,255,.12);font-size:.9rem}}.ed-site .ed-av{{width:34px;height:34px;border-radius:50%;background:var(--accent);color:var(--ink);display:grid;place-items:center;font-weight:800;font-size:.85rem}}.ed-site .ed-chat-head small{{display:block;opacity:.65;font-size:.75rem}}
.ed-site .ed-bubble{{margin-top:.9rem;background:rgba(255,255,255,.1);border-radius:16px 16px 16px 4px;padding:.8rem 1rem;font-size:.95rem;line-height:1.5}}.ed-site .ed-bubble time{{display:block;text-align:right;opacity:.55;font-size:.7rem;margin-top:.3rem}}
/* faq */
.ed-site .ed-faq{{max-width:820px;margin:0 auto}}.ed-site .ed-faq details{{border-bottom:1px solid rgba(0,0,0,.1)}}.ed-site .ed-faq summary{{list-style:none;cursor:pointer;display:flex;justify-content:space-between;align-items:center;gap:1rem;padding:1.1rem 0;font-family:var(--display);font-weight:700;font-size:1.08rem;color:var(--ink)}}.ed-site .ed-faq summary::-webkit-details-marker{{display:none}}.ed-site .ed-faq summary .ed-ic{{color:var(--accent2);transition:transform .2s}}.ed-site .ed-faq details[open] summary .ed-ic{{transform:rotate(45deg)}}.ed-site .ed-faq details p{{padding:0 0 1.2rem;color:var(--muted);max-width:68ch}}
/* final cta */
.ed-site .ed-final{{padding:clamp(3rem,7vw,6rem) 0}}.ed-site .ed-final-card{{background:var(--ink);color:#fff;border-radius:calc(var(--rc) + 8px);padding:clamp(2rem,5vw,4rem);display:grid;grid-template-columns:1.2fr .8fr;gap:2rem;align-items:center;position:relative;overflow:hidden}}.ed-site .ed-final-card::after{{content:"";position:absolute;right:-20%;top:-40%;width:60%;aspect-ratio:1;border-radius:50%;background:radial-gradient(closest-side,color-mix(in srgb,var(--accent) 45%,transparent),transparent)}}
.ed-site .ed-final-card .ed-h2{{color:#fff}}.ed-site .ed-final-card p{{color:rgba(255,255,255,.78);margin-top:.8rem}}.ed-site .ed-final-facts{{display:grid;gap:.6rem;position:relative}}.ed-site .ed-final-facts li{{display:flex;gap:.6rem;align-items:center;background:rgba(255,255,255,.08);border:1px solid rgba(255,255,255,.14);border-radius:12px;padding:.8rem 1rem;font-size:.95rem}}.ed-site .ed-final-facts .ed-ic{{color:var(--accent)}}
@media(max-width:860px){{.ed-site .ed-final-card{{grid-template-columns:1fr}}}}
/* story / about */
.ed-site .ed-story{{display:grid;grid-template-columns:.85fr 1.15fr;gap:clamp(2rem,5vw,4rem);align-items:start}}.ed-site .ed-portrait{{aspect-ratio:4/5;max-height:560px;border-radius:var(--rc);overflow:hidden;background:var(--mist)}}.ed-site .ed-portrait img{{width:100%;height:100%;object-fit:cover}}.ed-site .ed-seal{{width:100%;height:100%;display:grid;place-items:center;font-family:var(--display);font-size:4rem;font-weight:800;color:var(--ink);background:radial-gradient(circle at 30% 30%,color-mix(in srgb,var(--accent) 35%,#fff),var(--mist))}}
.ed-site .ed-story p{{font-size:1.08rem;color:var(--text);margin-bottom:1rem}}.ed-site .ed-story p:first-of-type::first-letter{{font-family:var(--display);font-size:3.4rem;font-weight:800;float:left;line-height:.85;margin:.1em .12em 0 0;color:var(--accent2)}}
.ed-site .ed-creds{{margin-top:1.6rem;display:grid;gap:.5rem}}.ed-site .ed-creds li{{display:flex;gap:.7rem;align-items:flex-start;padding:.7rem 1rem;background:var(--mist);border-radius:12px;font-size:.98rem}}.ed-site .ed-creds .ed-ic{{color:var(--accent2);margin-top:.2rem}}
@media(max-width:860px){{.ed-site .ed-story{{grid-template-columns:1fr}}.ed-site .ed-portrait{{max-width:380px}}}}
/* offers */
.ed-site .ed-offer{{display:grid;grid-template-columns:1fr 1fr;gap:clamp(1.5rem,4vw,3.5rem);align-items:center;padding:clamp(1.5rem,3vw,2.5rem) 0;border-top:1px solid rgba(0,0,0,.08)}}.ed-site .ed-offer:nth-child(even) .ed-offer-img{{order:2}}.ed-site .ed-offer-img{{aspect-ratio:16/10;max-height:420px;border-radius:var(--rc);overflow:hidden;background:var(--mist)}}.ed-site .ed-offer-img img{{width:100%;height:100%;object-fit:cover}}
.ed-site .ed-offer h3{{font-family:var(--display);font-size:clamp(1.4rem,2.4vw,1.9rem);color:var(--ink);margin:.4rem 0 .6rem}}.ed-site .ed-offer-meta{{display:flex;flex-wrap:wrap;gap:.5rem;margin:.9rem 0}}.ed-site .ed-tag{{font-size:.78rem;font-weight:700;letter-spacing:.04em;text-transform:uppercase;background:var(--mist);color:var(--ink);border-radius:999px;padding:.35rem .75rem}}.ed-site .ed-tag.price{{background:var(--accent);}}
@media(max-width:860px){{.ed-site .ed-offer{{grid-template-columns:1fr}}.ed-site .ed-offer:nth-child(even) .ed-offer-img{{order:0}}}}
/* pricing */
.ed-site .ed-plans{{display:grid;grid-template-columns:repeat(auto-fit,minmax(260px,1fr));gap:1.2rem;align-items:stretch}}.ed-site .ed-plan{{background:#fff;border:1px solid rgba(0,0,0,.08);border-radius:var(--rc);padding:1.8rem;display:flex;flex-direction:column;gap:1rem}}.ed-site .ed-plan.featured{{border:2px solid var(--accent);box-shadow:0 30px 60px -40px rgba(0,0,0,.4);position:relative}}.ed-site .ed-plan.featured::before{{content:"Most chosen";position:absolute;top:-12px;left:1.5rem;background:var(--accent);color:var(--ink);font-size:.72rem;font-weight:800;letter-spacing:.08em;text-transform:uppercase;padding:.3rem .7rem;border-radius:999px}}
.ed-site .ed-plan h3{{font-family:var(--display);font-size:1.2rem;color:var(--ink)}}.ed-site .ed-price{{font-family:var(--display);font-weight:800;font-size:2.2rem;line-height:1;color:var(--ink)}}.ed-site .ed-price small{{font-family:var(--body);font-weight:500;font-size:.9rem;color:var(--muted)}}.ed-site .ed-plan .ed-ticks{{flex:1}}.ed-site .ed-plan .ed-btn{{justify-content:center}}
.ed-site .ed-note{{margin-top:1.5rem;font-size:.9rem;color:var(--muted)}}
/* contact */
.ed-site .ed-rows{{display:grid;grid-template-columns:repeat(auto-fit,minmax(240px,1fr));gap:1rem}}.ed-site .ed-row{{display:flex;gap:1rem;align-items:center;padding:1.2rem 1.3rem;border-radius:var(--rc);background:#fff;border:1px solid rgba(0,0,0,.08)}}.ed-site .ed-row .ed-ic{{width:26px;height:26px;color:var(--accent2)}}.ed-site .ed-row small{{display:block;font-size:.78rem;color:var(--muted);text-transform:uppercase;letter-spacing:.06em}}.ed-site .ed-row b{{font-size:1rem;color:var(--ink)}}
/* footer */
.ed-site .ed-foot{{background:var(--ink);color:rgba(255,255,255,.78);padding:3rem 0 6rem;font-size:.92rem}}.ed-site .ed-foot-grid{{display:grid;grid-template-columns:1.4fr 1fr 1fr;gap:2rem}}.ed-site .ed-foot .ed-brand{{color:#fff}}.ed-site .ed-foot h4{{color:#fff;font-size:.85rem;letter-spacing:.08em;text-transform:uppercase;margin:0 0 .8rem}}.ed-site .ed-foot li{{padding:.25rem 0}}.ed-site .ed-foot a:hover{{color:#fff}}.ed-site .ed-copy{{margin-top:2rem;padding-top:1.2rem;border-top:1px solid rgba(255,255,255,.12);display:flex;flex-wrap:wrap;gap:.5rem 1.5rem;justify-content:space-between;font-size:.82rem;opacity:.75}}
@media(max-width:760px){{.ed-site .ed-foot-grid{{grid-template-columns:1fr}}}}
/* sticky strip */
.ed-site .ed-strip{{position:fixed;left:0;right:0;bottom:0;z-index:50;transform:translateY(110%);transition:transform .3s;padding:.7rem clamp(16px,4vw,48px);background:rgba(10,12,20,.82);backdrop-filter:blur(12px);color:#fff;border-top:1px solid rgba(255,255,255,.12)}}.ed-site .ed-strip.is-on{{transform:none}}.ed-site .ed-strip-in{{max-width:1180px;margin:0 auto;display:flex;align-items:center;justify-content:space-between;gap:1rem}}.ed-site .ed-strip-txt{{font-weight:600;font-size:.95rem}}.ed-site .ed-strip-txt small{{display:block;opacity:.7;font-weight:500;font-size:.8rem}}.ed-site .ed-strip .ed-btn{{padding:.75rem 1.2rem;font-size:.92rem}}
@media(max-width:600px){{.ed-site .ed-strip-txt small{{display:none}}.ed-site .ed-btn{{white-space:normal;text-align:center;justify-content:center;width:100%}}.ed-site .ed-strip .ed-btn{{width:auto}}}}
.ed-site .ed-h1,.ed-site .ed-h2,.ed-site h3,.ed-site p{{overflow-wrap:anywhere}}.ed-site .ed-hero-grid>*,.ed-site .ed-final-card>*,.ed-site .ed-grid>*,.ed-site .ed-story>*{{min-width:0}}
/* motion */
@keyframes edSpin{{to{{transform:rotate(360deg)}}}}@keyframes edFloat{{0%,100%{{transform:translateY(0)}}50%{{transform:translateY(-10px)}}}}@keyframes edRise{{from{{transform:scaleY(.2)}}to{{transform:scaleY(1)}}}}@keyframes edPulse{{0%,100%{{opacity:1}}50%{{opacity:.35}}}}@keyframes edDraw{{from{{stroke-dashoffset:600}}to{{stroke-dashoffset:0}}}}
.ed-site .ed-spin{{transform-origin:center;transform-box:fill-box;animation:edSpin 18s linear infinite}}.ed-site .ed-spin-r{{transform-origin:center;transform-box:fill-box;animation:edSpin 12s linear infinite reverse}}.ed-site .ed-float{{animation:edFloat 5s ease-in-out infinite}}.ed-site .ed-rise{{transform-origin:bottom;transform-box:fill-box;animation:edRise 1.2s cubic-bezier(.2,.8,.2,1) both}}.ed-site .ed-pulse{{animation:edPulse 2.4s ease-in-out infinite}}.ed-site .ed-draw{{stroke-dasharray:600;animation:edDraw 2.2s ease-out both}}
@media(prefers-reduced-motion:reduce){{.ed-site *{{animation:none !important;transition:none !important}}}}
"""


# --------------------------------------------------------------------------- sections
def _hero(sec: dict, spec: dict, v: dict) -> str:
    cta = spec.get("cta") or {}
    brand = spec.get("brand") or {}
    photo = _photo_url(sec.get("photo") or brand.get("photo_url"), 1000)
    L = v.get("L")
    if L:
        layout = HERO_NAMES[L["hero"]]
        if layout == "photo" and not photo:
            photo = _fallback_photo(v)
    else:
        layout = v["hero"] if not sec.get("layout") else sec["layout"]
    if layout == "photo" and not photo:
        layout = "split"
    copy = [f'<p class="ed-pill"><i></i>{_t(sec["eyebrow"])}</p>' if sec.get("eyebrow") else "",
            f'<h1 class="ed-h1">{_t(sec.get("headline"))}</h1>',
            f'<p class="ed-hero-sub">{_t(sec["sub"])}</p>' if sec.get("sub") else "",
            '<div class="ed-cta-row">' + _btn(cta.get("label") or "Book a call", cta.get("url") or "#")
            + (_btn(cta["secondary_label"], cta.get("secondary_url") or "#", "ghost") if cta.get("secondary_label") else "") + "</div>",
            ('<ul class="ed-assure">' + "".join(f"<li>{_icon('tick')}{_t(a)}</li>" for a in _items(sec.get("assure"))) + "</ul>") if sec.get("assure") else ""]
    stats = _items(sec.get("stats"))
    stats_html = ('<div class="ed-stats">' + "".join(f'<div class="ed-stat"><b>{_t(s.get("n"))}</b><span>{_t(s.get("label"))}</span></div>' for s in stats) + "</div>") if stats else ""
    if layout == "banner":
        return (f'<section class="ed-hero ed-hero-banner"><div class="ed-wrap"><div class="ed-banner">{copy[0]}{copy[1]}'
                f'<div class="ed-banner-row"><div>{copy[2]}{copy[3]}</div>{copy[4]}</div></div>{stats_html}</div></section>')
    if layout == "photo" or (L and layout in ("split", "mirror") and brand.get("photo_url") and photo):
        chips = "".join(f'<div class="ed-chip c{i + 1}"><b>{_t(s.get("n"))}</b>{_t(s.get("label"))}</div>' for i, s in enumerate(stats[:2]))
        visual = f'<div class="ed-visual"><div class="ed-visual-photo"><img src="{E(photo)}" alt="{E(sec.get("photo_alt") or _photo_alt(sec.get("photo")) or brand.get("name", ""))}"></div>{chips}</div>'
        stats_html = "" if len(stats) <= 2 else stats_html
    elif layout == "centered":
        visual = ""
    else:
        visual = f'<div class="ed-visual"><div class="ed-plate"></div>{_motif(v["motif"])}</div>'
    return (f'<section class="ed-hero ed-hero-{layout}"><div class="ed-wrap"><div class="ed-hero-grid"><div class="ed-hero-copy">'
            + "".join(copy) + (stats_html if layout == "centered" else "") + "</div>" + visual + "</div>"
            + (stats_html if layout != "centered" else "") + "</div></section>")


def _compare(sec: dict, spec: dict, v: dict) -> str:
    b, a = sec.get("before") or {}, sec.get("after") or {}
    style, bg = _lay(v, "compare"), _tone(v, "")
    if style == 1:
        bi, ai = _items(b.get("items")), _items(a.get("items"))
        rows = "".join(f'<div class="ed-cmp-row"><div class="b">{_icon("x")}<span>{_t(bi[i]) if i < len(bi) else ""}</span></div><div class="a">{_icon("tick")}<span>{_t(ai[i]) if i < len(ai) else ""}</span></div></div>' for i in range(max(len(bi), len(ai))))
        return (f'<section class="ed-sec{bg}"><div class="ed-wrap">{_head(sec, v=v)}<div class="ed-cmp-rows"><div class="ed-cmp-hd"><span>{_t(b.get("title") or "Today")}</span>'
                f'<span>{_t(a.get("title") or "After we work together")}</span></div>{rows}</div></div></section>')
    return (f'<section class="ed-sec{bg}"><div class="ed-wrap">{_head(sec, v=v)}<div class="ed-compare{" ed-cmp-stack" if style == 2 else ""}">'
            f'<div class="ed-col before"><h3>{_icon("x")}{_t(b.get("title") or "Today")}</h3>{_ticks(_items(b.get("items")), icon="x")}</div>'
            f'<div class="ed-col after"><h3>{_icon("tick")}{_t(a.get("title") or "After we work together")}</h3>{_ticks(_items(a.get("items")))}</div>'
            "</div></div></section>")


def _for(sec: dict, spec: dict, v: dict) -> str:
    cards = _cards(_items(sec.get("items")), _card_style(v, 0))
    nf = _items(sec.get("not_for"))
    nf_html = ('<div class="ed-notfor"><b>Not for:</b>' + "".join(f"<span>{_icon('x')} {_t(x)}</span>" for x in nf) + "</div>") if nf else ""
    return f'<section class="ed-sec{_tone(v, " ed-soft")}"><div class="ed-wrap">{_head(sec, v=v)}{cards}{nf_html}</div></section>'


def _dark(sec: dict, spec: dict, v: dict) -> str:
    stats = _items(sec.get("stats"))
    stats_html = ('<div class="ed-stats">' + "".join(f'<div class="ed-stat" style="background:rgba(255,255,255,.05)"><b>{_t(s.get("n"))}</b><span style="color:rgba(255,255,255,.72)">{_t(s.get("label"))}</span></div>' for s in stats) + "</div>") if stats else ""
    grid = _cards(_items(sec.get("items")), _card_style(v, 2)) if _items(sec.get("items")) else ""
    return f'<section class="ed-sec ed-dark"><div class="ed-wrap">{_head(sec, v=v)}{grid}{stats_html}</div></section>'


def _steps(sec: dict, spec: dict, v: dict) -> str:
    rows = []
    for i, s in enumerate(_items(sec.get("items"))):
        img = _photo_url(s.get("photo"), 600)
        rows.append(f'<article class="ed-step{" has-img" if img else ""}"><div class="ed-step-num">{E(s.get("num") or f"{i + 1:02d}")}</div><div><h3>{_t(s.get("title"))}</h3><p>{_t(s.get("text"))}</p></div>'
                    + (f'<img src="{E(img)}" alt="{E(_photo_alt(s.get("photo")))}" loading="lazy">' if img else "") + "</article>")
    kind = ("", " ed-tl", " ed-cols")[_lay(v, "steps")]
    return f'<section class="ed-sec{" ed-dark" if sec.get("dark") else _tone(v, "")}"><div class="ed-wrap">{_head(sec, v=v)}<div class="ed-steps{kind}">{"".join(rows)}</div></div></section>'


def _gains(sec: dict, spec: dict, v: dict) -> str:
    return f'<section class="ed-sec{_tone(v, " ed-soft")}"><div class="ed-wrap">{_head(sec, v=v)}{_ticks(_items(sec.get("items")), "ed-gains ed-gbox" if _lay(v, "gains") else "ed-gains")}</div></section>'


def _testimonials(sec: dict, spec: dict, v: dict) -> str:
    phones = []
    quotes = _lay(v, "quotes") == 1 or bool(v.get("light_quotes"))
    for t in _items(sec.get("items")):
        name = str(t.get("name") or "Client")
        ini = "".join(w[0] for w in name.split()[:2]).upper()
        if quotes:
            phones.append(f'<article class="ed-quote">{_icon("quote")}<p>{_t(t.get("quote"))}</p><footer><div class="ed-av">{E(ini)}</div><div><b>{E(name)}</b><small>{E(t.get("role") or "")}</small></div></footer></article>')
            continue
        phones.append(f'<article class="ed-phone"><div class="ed-chat-head"><div class="ed-av">{E(ini)}</div><div><b>{E(name)}</b><small>{E(t.get("role") or "")}</small></div></div>'
                      f'<div class="ed-bubble">{_t(t.get("quote"))}<time>{E(t.get("when") or "")}</time></div></article>')
    if quotes:
        return f'<section class="ed-sec{_tone(v, " ed-soft")}"><div class="ed-wrap">{_head(sec, v=v)}<div class="ed-quotes">{"".join(phones)}</div></div></section>'
    return f'<section class="ed-sec ed-dark"><div class="ed-wrap">{_head(sec, v=v)}<div class="ed-chats">{"".join(phones)}</div></div></section>'


def _principles(sec: dict, spec: dict, v: dict) -> str:
    return f'<section class="ed-sec{_tone(v, "")}"><div class="ed-wrap">{_head(sec, v=v)}{_cards(_items(sec.get("items")), _card_style(v, 1))}</div></section>'


def _faq(sec: dict, spec: dict, v: dict) -> str:
    qs = "".join(f'<details><summary>{_t(q.get("q"))}{_icon("plus")}</summary><p>{_t(q.get("a"))}</p></details>' for q in _items(sec.get("items")))
    if _lay(v, "faq") == 1:
        return f'<section class="ed-sec{_tone(v, " ed-soft")}"><div class="ed-wrap"><div class="ed-faq-split">{_head(sec, style=0)}<div class="ed-faq">{qs}</div></div></div></section>'
    return f'<section class="ed-sec{_tone(v, " ed-soft")}"><div class="ed-wrap">{_head(sec, center=True, style=0)}<div class="ed-faq">{qs}</div></div></section>'


def _cta(sec: dict, spec: dict, v: dict) -> str:
    cta = spec.get("cta") or {}
    facts = _items(sec.get("facts"))
    facts_html = ('<ul class="ed-final-facts">' + "".join(f"<li>{_icon('tick')}{_t(f)}</li>" for f in facts) + "</ul>") if facts else ""
    return (f'<section class="ed-final ed-final-{_lay(v, "cta")}"><div class="ed-wrap"><div class="ed-final-card"><div><h2 class="ed-h2">{_t(sec.get("headline"))}</h2>'
            f'<p>{_t(sec.get("text"))}</p><div class="ed-cta-row">{_btn(sec.get("cta_label") or cta.get("label") or "Book a call", cta.get("url") or "#")}</div></div>{facts_html}</div></div></section>')


def _story(sec: dict, spec: dict, v: dict) -> str:
    brand = spec.get("brand") or {}
    photo = _photo_url(sec.get("photo") or brand.get("photo_url"), 900)
    ini = "".join(w[0] for w in str(brand.get("name") or "C").split()[:2]).upper()
    portrait = f'<img src="{E(photo)}" alt="{E(brand.get("name") or "")}">' if photo else f'<div class="ed-seal">{E(ini)}</div>'
    paras = "".join(f"<p>{_t(p)}</p>" for p in _items(sec.get("paragraphs")))
    creds = _items(sec.get("credentials"))
    creds_html = ('<ul class="ed-creds">' + "".join(f"<li>{_icon('tick')}<span>{_t(c)}</span></li>" for c in creds) + "</ul>") if creds else ""
    return f'<section class="ed-sec"><div class="ed-wrap">{_head(sec, v=v)}<div class="ed-story{" ed-story-r" if _lay(v, "story") else ""}"><div class="ed-portrait">{portrait}</div><div>{paras}{creds_html}</div></div></div></section>'


def _offers(sec: dict, spec: dict, v: dict) -> str:
    cta = spec.get("cta") or {}
    rows = []
    for o in _items(sec.get("items")):
        img = _photo_url(o.get("photo"), 900)
        tags = "".join(f'<span class="ed-tag">{_t(x)}</span>' for x in [o.get("format"), o.get("duration")] if x) + (f'<span class="ed-tag price">{_t(o["price"])}</span>' if o.get("price") else "")
        img_html = f'<img src="{E(img)}" alt="{E(_photo_alt(o.get("photo")))}" loading="lazy">' if img else ""
        for_html = f'<p class="ed-eyebrow">{_t(o["for"])}</p>' if o.get("for") else ""
        rows.append(f'<article class="ed-offer"><div class="ed-offer-img">{img_html}</div><div>'
                    f'{for_html}<h3>{_t(o.get("name"))}</h3><p class="ed-lede" style="margin-top:0">{_t(o.get("text"))}</p>'
                    f'<div class="ed-offer-meta">{tags}</div>{_ticks(_items(o.get("includes")))}<div class="ed-cta-row">{_btn(o.get("cta_label") or cta.get("label") or "Book a call", cta.get("url") or "#")}</div></div></article>')
    if _lay(v, "offers") == 1:
        return f'<section class="ed-sec{_tone(v, "")}"><div class="ed-wrap">{_head(sec, v=v)}<div class="ed-offers-grid">{"".join(rows)}</div></div></section>'
    return f'<section class="ed-sec{_tone(v, "")}"><div class="ed-wrap">{_head(sec, v=v)}{"".join(rows)}</div></section>'


def _pricing(sec: dict, spec: dict, v: dict) -> str:
    cta = spec.get("cta") or {}
    plans = ""
    for p in _items(sec.get("plans")):
        period = f'<small> {_t(p["period"])}</small>' if p.get("period") else ""
        plans += (f'<article class="ed-plan{" featured" if p.get("featured") else ""}"><h3>{_t(p.get("name"))}</h3><div class="ed-price">{_t(p.get("price"))}{period}</div>'
                  f'<p style="color:var(--muted)">{_t(p.get("text"))}</p>{_ticks(_items(p.get("includes")))}{_btn(p.get("cta_label") or cta.get("label") or "Book a call", cta.get("url") or "#")}</article>')
    note = f'<p class="ed-note">{_t(sec["note"])}</p>' if sec.get("note") else ""
    return f'<section class="ed-sec{_tone(v, " ed-soft")}"><div class="ed-wrap">{_head(sec, v=v)}<div class="ed-plans">{plans}</div>{note}</div></section>'


def _contact(sec: dict, spec: dict, v: dict) -> str:
    rows = "".join(f'<a class="ed-row" href="{E(r.get("url") or "#")}"{" target=_blank rel=noopener" if str(r.get("url", "")).startswith("http") else ""}>{_icon(r.get("icon") or "arrow")}<div><small>{_t(r.get("label"))}</small><b>{_t(r.get("value"))}</b></div></a>' for r in _items(sec.get("rows")))
    steps = _items(sec.get("steps"))
    steps_html = ('<div class="ed-steps" style="margin-top:2.5rem">' + "".join(f'<article class="ed-step"><div class="ed-step-num">{i + 1:02d}</div><div><h3>{_t(s.get("title"))}</h3><p>{_t(s.get("text"))}</p></div></article>' for i, s in enumerate(steps)) + "</div>") if steps else ""
    form = '<!-- Employz.ai FORM: add a native Employz.ai Form element directly below this code block -->'
    return f'<section class="ed-sec{_tone(v, "")}"><div class="ed-wrap">{_head(sec, v=v)}<div class="ed-rows">{rows}</div>{steps_html}{form}</div></section>'


SECTIONS = {"hero": _hero, "compare": _compare, "for": _for, "dark": _dark, "steps": _steps, "gains": _gains, "testimonials": _testimonials,
            "principles": _principles, "faq": _faq, "cta": _cta, "story": _story, "offers": _offers, "pricing": _pricing, "contact": _contact}


def nav_html(spec: dict) -> str:
    link = lambda n: f'<a href="{E(n.get("path") or "#")}">{_t(n.get("label"))}</a>'
    return "".join(f'<span class="ed-more"><span class="ed-more-btn" tabindex="0" role="button" aria-haspopup="true">{_t(n.get("label"))}</span>'
                   f'<span class="ed-more-list">{"".join(link(m) for m in n["more"])}</span></span>' if n.get("more") else link(n) for n in _items(spec.get("nav")))


def _topline(spec: dict, v: dict | None = None) -> str:
    brand, cta = spec.get("brand") or {}, spec.get("cta") or {}
    name = str(brand.get("name") or "Consultant")
    logo = f'<img src="{E(brand["logo_url"])}" alt="{E(name)}">' if brand.get("logo_url") else f'<span class="ed-mark">{E("".join(w[0] for w in name.split()[:2]).upper())}</span>'
    nav = nav_html(spec)
    line = f'<span class="ed-brand-line">{_t(brand["tagline"])}</span>' if brand.get("tagline") else ""
    home = (spec.get("nav") or [{}])[0].get("path") or "/home"
    return (f'<header class="ed-head ed-head-{_lay(v, "head")}"><div class="ed-wrap"><div class="ed-top"><a class="ed-brand" href="{E(home)}">{logo}<span><span class="ed-brand-name">{E(name)}</span>{line}</span></a>'
            f'<button class="ed-nav-toggle" aria-expanded="false" aria-label="Menu">{_icon("menu")}</button><nav class="ed-nav">{nav}</nav>{_btn(cta.get("label") or "Book a call", cta.get("url") or "#")}</div></div></header>')


def _footer(spec: dict, v: dict | None = None) -> str:
    brand, foot, cta = spec.get("brand") or {}, spec.get("footer") or {}, spec.get("cta") or {}
    contact = foot.get("contact") or {}
    rows = []
    for key, icon, pref in (("whatsapp", "whatsapp", "https://wa.me/"), ("email", "mail", "mailto:"), ("phone", "phone", "tel:"), ("linkedin", "linkedin", ""), ("location", "pin", "")):
        if contact.get(key):
            val = str(contact[key])
            href = val if val.startswith("http") else (pref + re.sub(r"[^\d+]", "", val) if key in ("whatsapp", "phone") else pref + val) if pref else "#"
            rows.append(f'<li><a href="{E(href)}">{_icon(icon, "ed-ic ed-ic-sm")} {E(val)}</a></li>' if pref or val.startswith("http") else f"<li>{_icon(icon, 'ed-ic ed-ic-sm')} {E(val)}</li>")
    nav = "".join(f'<li><a href="{E(n.get("path") or "#")}">{_t(n.get("label"))}</a></li>' for x in _items(spec.get("nav")) for n in (x.get("more") or [x]))
    name = str(brand.get("name") or "")
    return (f'<footer class="ed-foot ed-foot-{_lay(v, "foot")}"><div class="ed-wrap"><div class="ed-foot-grid"><div><div class="ed-brand">{E(name)}</div><p style="margin-top:.8rem;max-width:36ch">{_t(foot.get("line") or brand.get("tagline"))}</p></div>'
            f'<div><h4>Pages</h4><ul>{nav}</ul></div><div><h4>Contact</h4><ul>{"".join(rows)}</ul></div></div>'
            f'<div class="ed-copy"><span>© <span class="ed-year"></span> {E(name)}. All rights reserved.</span><span>Photos: Unsplash</span></div></div></footer>'
            f'<div class="ed-strip" role="complementary"><div class="ed-strip-in"><div class="ed-strip-txt">{_t(foot.get("strip") or cta.get("label") or "Ready to talk?")}<small>{_t(foot.get("strip_sub") or brand.get("tagline") or "")}</small></div>{_btn(cta.get("label") or "Book a call", cta.get("url") or "#")}</div></div>')


SCRIPT = """<script>
(function(){var s=document.querySelector('.ed-site');if(!s)return;var y=s.querySelector('.ed-year');if(y)y.textContent=new Date().getFullYear();
var t=s.querySelector('.ed-nav-toggle'),n=s.querySelector('.ed-nav');if(t&&n){t.addEventListener('click',function(){var o=n.classList.toggle('is-open');t.setAttribute('aria-expanded',o?'true':'false');});}
var strip=s.querySelector('.ed-strip'),hero=s.querySelector('.ed-hero');function onScroll(){if(!strip)return;var past=hero?hero.getBoundingClientRect().bottom<0:window.pageYOffset>500;strip.classList.toggle('is-on',past);}
window.addEventListener('scroll',onScroll,{passive:true});onScroll();})();
</script>"""


def _on_accent(accent: str, ink: str) -> str:
    r, g, b = (int(accent[i:i + 2], 16) / 255 for i in (1, 3, 5))
    return ink if 0.2126 * r + 0.7152 * g + 0.0722 * b > 0.45 else "#fff"


_SELF_TONED = {"hero", "dark", "cta"}


def _is_dark(sec: dict, L: dict) -> bool:
    kind = str(sec.get("type") or "").lower()
    return kind == "dark" or (kind == "steps" and bool(sec.get("dark"))) or (kind == "testimonials" and not L["quotes"] and sec.get("dark") is not False)


def _tpl(template) -> tuple[int, int | None]:
    """(version, number) from an int (v1), {"v": 2, "n": 7} or None."""
    if isinstance(template, dict):
        return int(template.get("v") or 1), int(template["n"])
    return 1, template


def render_page(spec: dict, seed: int, template=None) -> tuple[str, dict]:
    industry = str(spec.get("industry") or "")
    family = detect_family(industry, " ".join(str(x) for x in [spec.get("niche"), (spec.get("brand") or {}).get("tagline")] if x))
    v = pick_variant(family, seed, str(spec.get("mood") or ""))
    brand_colors = spec.get("brand_colors") or {}
    if brand_colors.get("accent") and re.fullmatch(r"#[0-9a-fA-F]{6}", str(brand_colors["accent"])):
        v["palette"] = {**v["palette"], "accent": brand_colors["accent"], "accent2": brand_colors.get("accent2") if re.fullmatch(r"#[0-9a-fA-F]{6}", str(brand_colors.get("accent2") or "")) else brand_colors["accent"]}
    if brand_colors.get("ink") and re.fullmatch(r"#[0-9a-fA-F]{6}", str(brand_colors["ink"])):
        v["palette"] = {**v["palette"], "ink": brand_colors["ink"], "ink2": brand_colors["ink"]}
    if isinstance(spec.get("_palette"), dict):  # hosted sites: the colour set assigned to this member
        v["palette"] = spec["_palette"]
    if isinstance(spec.get("_design"), dict):  # hosted sites: industry colours, hero motif and photo tags
        d = spec["_design"]
        v.update(palette=d["palette"], motif=d["motif"], tags=d["tags"])
    sections = [s for s in _items(spec.get("sections")) if isinstance(s, dict)]
    v["seed"] = seed
    ver, num = _tpl(template)
    if ver == 2:
        from . import designs as sd
        t = sd.get_template(num)
        v["L"], v["T"] = None, t
        sd.apply_kit(v, t)
        body_html, extra_css = sd.render(spec, sections, v, t, _footer(spec, None))
        page = (f'<link rel="preconnect" href="https://fonts.googleapis.com">\n<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>\n'
                f'<link href="https://fonts.googleapis.com/css2?{v["font_css"]}&display=swap" rel="stylesheet">\n<style>\n{build_css(v)}{extra_css}</style>\n'
                f'<div class="ed-site">\n{body_html}\n</div>\n{SCRIPT}')
        return page, v
    L = get_template(num) if num else None
    v["L"] = L
    if L:
        sections = reorder_sections(sections, L["flow"])
        kinds = [str(x.get("type") or "").lower() for x in sections]
        if v["dark_hero"] and kinds[:2] == ["hero", "dark"] and len(kinds) > 2 and kinds[2] not in ("faq", "cta"):
            sections[1], sections[2] = sections[2], sections[1]  # never open with two dark bands in a row
    body = [_topline(spec, v), "<main>"]
    light, prev_dark = 0, v["dark_hero"]
    for idx, sec in enumerate(sections):
        kind = str(sec.get("type") or "").lower()
        fn = SECTIONS.get(kind)
        if not fn:
            continue
        v.pop("tone", None)
        v.pop("light_quotes", None)
        next_dark = idx + 1 < len(sections) and str(sections[idx + 1].get("type") or "").lower() == "dark"
        if L and (prev_dark or next_dark) and kind in ("steps", "testimonials") and _is_dark(sec, L):  # never two dark bands in a row
            sec = {**sec, "dark": False}
            v["light_quotes"] = True
        prev_dark = bool(L) and _is_dark(sec, L)
        if L and kind not in _SELF_TONED and not prev_dark:
            v["tone"] = " ed-soft" if light % 2 else ""
            light += 1
        body.append(fn(sec, spec, v))
    v.pop("tone", None)
    v.pop("light_quotes", None)
    body.append("</main>")
    body.append(_footer(spec, v))
    extra_css = (f".ed-site{{--onacc:{_on_accent(v['palette']['accent'], v['palette']['ink'])}}}\n" + layout_css(L)) if L else ""
    page = (f'<link rel="preconnect" href="https://fonts.googleapis.com">\n<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>\n'
            f'<link href="https://fonts.googleapis.com/css2?{v["font_css"]}&display=swap" rel="stylesheet">\n<style>\n{build_css(v)}{extra_css}</style>\n'
            f'<div class="ed-site">\n{"".join(body)}\n</div>\n{SCRIPT}')
    return page, v


# --------------------------------------------------------------------------- response integration
_SPEC_FENCE_RE = re.compile(r"```(?:json|spec)\s*\n(\{.*?\})\s*\n```", re.S)


def strip_spec_blocks(text: str) -> tuple[str, int]:
    """Discovery guard: remove any page spec the model emitted before the Site Brief was confirmed."""
    out, n = _SPEC_FENCE_RE.subn("", text)
    out = re.sub(r"^Page \d+ of \d+[^\n]*\n", "", out, flags=re.M)
    return re.sub(r"\n{3,}", "\n\n", out).strip(), n



def render_response(text: str, user_id: str, keep: list | None = None, template=None, pool: list | None = None) -> tuple[str, int]:
    """Replace every ```json page spec in a reply with the rendered ```html block. Returns (text, pages_rendered).
    `keep` (optional list) receives the original spec JSON strings so the model-facing history can stay in spec form."""
    count = 0

    def repl(m: re.Match) -> str:
        nonlocal count
        raw = m.group(1)
        try:
            spec = json.loads(raw)
        except json.JSONDecodeError:
            try:
                spec = json.loads(re.sub(r",\s*([}\]])", r"\1", raw))
            except json.JSONDecodeError:
                return m.group(0)
        if not isinstance(spec, dict) or "sections" not in spec:
            return m.group(0)
        salt = str(spec.get("variant_salt") or "")
        seed = seed_from(user_id, salt)
        tpl = template
        ver, num = _tpl(tpl)
        if num and salt and salt != user_id[:8]:  # participant asked for a "different look": move to another template
            if ver == 2:
                others = [n for n in (pool or []) if n != num]
                tpl = {"v": 2, "n": others[seed % len(others)]} if others else tpl
            else:
                tpl = (num - 1 + 1 + seed % (TEMPLATE_COUNT - 1)) % TEMPLATE_COUNT + 1
        page, v = render_page(spec, seed, tpl)
        count += 1
        if keep is not None:
            keep.append(json.dumps(spec, ensure_ascii=False))
        hero_used = re.search(r'class="ed-hero ed-hero-(\w+)"', page)
        hero_label = f" · {hero_used.group(1)} hero" if hero_used else ""
        tpl_label = f"layout template {v['L']['n']:02d} of {TEMPLATE_COUNT} · " if v.get("L") else ""
        if v.get("T"):
            tpl_label = f"layout template {v['T']['n']:02d} · "
        meta = f"Design: {tpl_label}{v['family']} family · {v['display']} + {v['body']}{hero_label} · {'dark' if v['dark_hero'] else 'light'} opening · {v['shape']} {'style' if v.get('T') else 'shapes'}"
        return f"```html\n{page}\n```\n\n*{meta}*"

    return _SPEC_FENCE_RE.sub(repl, text), count


_HTML_FENCE_RE = re.compile(r"```html\s*\n.*?\n```", re.S)


def model_view(content: str, specs: list) -> str:
    """History as the model should see it: rendered ```html blocks swapped back for the ```json specs it wrote."""
    it = iter(specs)

    def repl(m: re.Match) -> str:
        spec = next(it, None)
        return f"```json\n{spec}\n```" if spec else m.group(0)

    out = _HTML_FENCE_RE.sub(repl, content)
    return re.sub(r"\n\*Design: [^\n]*\*", "", out)
