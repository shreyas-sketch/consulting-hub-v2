"""Builds the assets appendix (photo library + icon sprite) appended to the Editorial Website Builder prompt."""
import json
import re
from pathlib import Path

ROOT = Path(__file__).parent
PHOTO_BASE = "https://images.unsplash.com/photo-"

ICONS = {
    "compass": '<circle cx="12" cy="12" r="10"/><path d="M16.2 7.8l-2.1 6.3-6.3 2.1 2.1-6.3z"/>',
    "target": '<circle cx="12" cy="12" r="10"/><circle cx="12" cy="12" r="6"/><circle cx="12" cy="12" r="2"/>',
    "chart": '<path d="M3 17l6-6 4 4 8-8"/><path d="M14 7h7v7"/>',
    "handshake": '<path d="M3 10l4-4 5 4 3-3 6 6"/><path d="M8 13l2 2M11 11l2 2M14 9l2 2"/>',
    "calendar": '<rect x="3" y="5" width="18" height="16" rx="2"/><path d="M16 3v4M8 3v4M3 11h18"/>',
    "chat": '<path d="M21 12a8 8 0 0 1-8 8H8l-5 3 1.5-5A8 8 0 1 1 21 12z"/>',
    "document": '<path d="M14 3H6a2 2 0 0 0-2 2v14a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V9z"/><path d="M14 3v6h6M8 13h8M8 17h5"/>',
    "magnifier": '<circle cx="11" cy="11" r="7"/><path d="M21 21l-4.3-4.3"/>',
    "check": '<circle cx="12" cy="12" r="10"/><path d="M8 12l3 3 5-6"/>',
    "arrow": '<path d="M5 12h14M12 5l7 7-7 7"/>',
    "quote": '<path d="M7 17c-2 0-3-1.5-3-3.5S5.5 8 9 6M17 17c-2 0-3-1.5-3-3.5S15.5 8 19 6"/>',
    "pin": '<path d="M12 22s7-7 7-12a7 7 0 1 0-14 0c0 5 7 12 7 12z"/><circle cx="12" cy="10" r="2.5"/>',
    "phone": '<path d="M22 16.9v3a2 2 0 0 1-2.2 2 19.8 19.8 0 0 1-8.6-3.1 19.5 19.5 0 0 1-6-6A19.8 19.8 0 0 1 2.1 4.2 2 2 0 0 1 4.1 2h3a2 2 0 0 1 2 1.7c.1.9.4 1.8.7 2.7a2 2 0 0 1-.5 2.1L8 9.8a16 16 0 0 0 6.2 6.2l1.3-1.3a2 2 0 0 1 2.1-.5c.9.3 1.8.6 2.7.7a2 2 0 0 1 1.7 2z"/>',
    "mail": '<rect x="3" y="5" width="18" height="14" rx="2"/><path d="M3 7l9 6 9-6"/>',
    "whatsapp": '<path d="M20 11.5a8 8 0 0 1-11.8 7L4 20l1.5-4A8 8 0 1 1 20 11.5z"/><path d="M9 9.5c0 3 2.5 5.5 5.5 5.5l1-1.5-2-1-1 1a4 4 0 0 1-2-2l1-1-1-2z"/>',
    "linkedin": '<rect x="3" y="3" width="18" height="18" rx="2"/><path d="M8 10v7M8 7v.1M12 17v-4a2.5 2.5 0 0 1 5 0v4M12 10v7"/>',
    "clock": '<circle cx="12" cy="12" r="10"/><path d="M12 6v6l4 2"/>',
    "layers": '<path d="M12 2L2 7l10 5 10-5-10-5z"/><path d="M2 12l10 5 10-5M2 17l10 5 10-5"/>',
    "shield": '<path d="M12 22s8-4 8-10V5l-8-3-8 3v7c0 6 8 10 8 10z"/>',
    "lightbulb": '<path d="M9 18h6M10 22h4M12 2a7 7 0 0 0-4 12.7V17h8v-2.3A7 7 0 0 0 12 2z"/>',
    "users": '<path d="M17 21v-2a4 4 0 0 0-4-4H5a4 4 0 0 0-4 4v2"/><circle cx="9" cy="7" r="4"/><path d="M23 21v-2a4 4 0 0 0-3-3.9M16 3.1a4 4 0 0 1 0 7.8"/>',
    "briefcase": '<rect x="2" y="7" width="20" height="14" rx="2"/><path d="M16 21V5a2 2 0 0 0-2-2h-4a2 2 0 0 0-2 2v16"/>',
    "scale": '<path d="M12 3v18M5 21h14M3 7h18M6 7l-3 7a3 3 0 0 0 6 0L6 7zM18 7l-3 7a3 3 0 0 0 6 0l-3-7z"/>',
    "star": '<path d="M12 2l3.1 6.3 6.9 1-5 4.8 1.2 6.9L12 17.8 5.8 21 7 14.1 2 9.3l6.9-1z"/>',
    "menu": '<path d="M3 6h18M3 12h18M3 18h18"/>',
    "close": '<path d="M18 6L6 18M6 6l12 12"/>',
    "plus": '<path d="M12 5v14M5 12h14"/>',
    "minus": '<path d="M5 12h14"/>',
}


def icon_sprite() -> str:
    symbols = "".join(f'<symbol id="i-{k}" viewBox="0 0 24 24">{v}</symbol>' for k, v in ICONS.items())
    return (
        '<svg xmlns="http://www.w3.org/2000/svg" style="display:none" aria-hidden="true" '
        'fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round">'
        f"{symbols}</svg>"
    )


def photo_library_md() -> str:
    lib = json.loads((ROOT / "photo_library.json").read_text())
    lines = [f"- {p['code']} | {p['tags']} | {p['mood']} | {p['alt']} | {PHOTO_BASE}{p['id']}" for p in lib]
    return "\n".join(lines)


_LIBRARY: list[dict] | None = None


def _library() -> list[dict]:
    global _LIBRARY
    if _LIBRARY is None:
        _LIBRARY = json.loads((ROOT / "photo_library.json").read_text())
    return _LIBRARY


def _library_ids() -> list[str]:
    return [p["id"] for p in _library()]


def _pick_alternative(orig_id: str, used: set) -> str | None:
    """Different library photo with the closest subject/mood to the original."""
    by_id = {p["id"]: p for p in _library()}
    orig = by_id.get(orig_id)
    if not orig:
        return next((p["id"] for p in _library() if p["id"] not in used), None)
    otags = set(orig["tags"].split(","))
    dark = orig["mood"] in ("dark", "mono", "cool")
    best, score = None, -1
    for p in _library():
        if p["id"] in used:
            continue
        s = len(otags & set(p["tags"].split(","))) * 2
        if p["mood"] == orig["mood"]:
            s += 2
        elif (p["mood"] in ("dark", "mono", "cool")) == dark:
            s += 1
        if s > score:
            best, score = p["id"], s
    return best


def dedupe_photos(text: str) -> tuple[str, int]:
    """Guarantee every photo on a page is unique: later repeats get a tag-matched alternative."""
    used: set = set()
    swapped = 0

    def repl(m: re.Match) -> str:
        nonlocal swapped
        pid = m.group(1)
        if pid not in used:
            used.add(pid)
            return m.group(0)
        alt = _pick_alternative(pid, used)
        if not alt:
            return m.group(0)
        used.add(alt)
        swapped += 1
        return f"{PHOTO_BASE}{alt}"

    return _PHOTO_RE.sub(repl, text), swapped


_USE_RE = re.compile(r'href="#i-([a-z-]+)"')
HERO_SAFETY_CSS = (
    "\n/* hub safety: photos never taller than the viewport, always cropped not stretched */"
    "\n.ed-site img{max-height:70vh;object-fit:cover}\n"
)
_FENCE_RE = re.compile(r"(```html[^\n]*\n)(.*?)(\n```)", re.S | re.I)
_SITE_BLOCK_RE = re.compile(r"\.ed-site\s*\{([^}]*)\}")
_BG_RE = re.compile(r"(?<![\w-])background(?:-color)?\s*:\s*([^;}]+)", re.I)

# Runs in the published Employz.ai page: snaps .ed-site to the exact viewport width (host containers are not
# always centred, and 100vw includes the scrollbar) and closes an empty white band the host leaves above the site.
FIT_SCRIPT = (
    "\n<script>\n/* hub fit: full viewport width inside Employz.ai + close the blank band above the site */\n"
    "(function(){var s=document.querySelector('.ed-site');if(!s)return;"
    "function hasContent(el){if(!el||el.nodeType!==1||/^(SCRIPT|STYLE|LINK|META|NOSCRIPT|TEMPLATE)$/.test(el.tagName)||el.offsetHeight===0)return false;"
    "return (el.textContent||'').trim().length>0||!!el.querySelector('img,svg,video,iframe,canvas,input,button');}"
    "function fit(){var w=document.documentElement.clientWidth;"
    "s.style.setProperty('width',w+'px','important');s.style.setProperty('max-width',w+'px','important');s.style.setProperty('margin-left','-50vw','important');"
    "var r=s.getBoundingClientRect();if(Math.abs(r.left)>0.5)s.style.setProperty('margin-left','calc(-50vw - '+r.left+'px)','important');"
    "var el=s,empty=true;while(el&&el!==document.body){var p=el.previousElementSibling;while(p){if(hasContent(p)){empty=false;break;}p=p.previousElementSibling;}if(!empty)break;el=el.parentElement;}"
    "s.style.removeProperty('margin-top');var top=s.getBoundingClientRect().top+window.pageYOffset;"
    "if(empty&&top>0.5&&top<=240)s.style.setProperty('margin-top',(-top)+'px','important');}"
    "fit();window.addEventListener('resize',fit);window.addEventListener('load',fit);})();\n</script>"
)


def _site_background(css: str) -> str | None:
    """Resolve the .ed-site background colour (following one var() hop) so the host canvas can be painted to match."""
    blocks = _SITE_BLOCK_RE.findall(css)
    for body in blocks:
        m = _BG_RE.search(body)
        if not m:
            continue
        val = m.group(1).strip().split(" !important")[0].strip()
        var = re.match(r"var\((--[\w-]+)", val)
        if var:
            for b in blocks:
                d = re.search(re.escape(var.group(1)) + r"\s*:\s*([^;}]+)", b)
                if d:
                    return d.group(1).strip()
            return None
        if re.match(r"^(#[0-9a-fA-F]{3,8}|rgba?\(|hsla?\(|[a-zA-Z]+$)", val):
            return val
    return None


def harden_page(text: str) -> tuple[str, int]:
    """Repair unknown icon ids, cap image heights, paint the host canvas, and add the viewport-fit script."""
    fixes = 0

    def icon_fix(m: re.Match) -> str:
        nonlocal fixes
        if m.group(1) in ICONS:
            return m.group(0)
        fixes += 1
        return 'href="#i-arrow"'

    text = _USE_RE.sub(icon_fix, text)

    def style_fix(m: re.Match) -> str:
        nonlocal fixes
        if "hub safety" in m.group(2):
            return m.group(0)
        fixes += 1
        bg = _site_background(m.group(2))
        canvas = f"\nhtml,body{{margin:0;overflow-x:hidden;background:{bg}}}\n" if bg else "\nhtml,body{{margin:0;overflow-x:hidden}}\n"
        return m.group(1) + m.group(2) + HERO_SAFETY_CSS + canvas + m.group(3)

    text = _STYLE_RE.sub(style_fix, text)

    def fence_fix(m: re.Match) -> str:
        nonlocal fixes
        body = m.group(2)
        if 'class="ed-site"' not in body or "hub fit" in body:
            return m.group(0)
        fixes += 1
        return m.group(1) + body + FIT_SCRIPT + m.group(3)

    return _FENCE_RE.sub(fence_fix, text), fixes


_PHOTO_RE = re.compile(r"https://images\.unsplash\.com/photo-([0-9]{13}-[0-9a-zA-Z]+)")


def sanitize_photo_urls(text: str) -> tuple[str, int]:
    """Repair Unsplash IDs the model mangled (blended with a neighbour) so no image 404s."""
    ids = _library_ids()
    fixed = 0

    def repl(m: re.Match) -> str:
        nonlocal fixed
        pid = m.group(1)
        if pid in ids:
            return m.group(0)
        for lid in ids:
            if pid.startswith(lid) or lid.startswith(pid):
                fixed += 1
                return f"{PHOTO_BASE}{lid}"
        fixed += 1
        return f"{PHOTO_BASE}{ids[3]}"  # neutral desk photo as last resort

    return _PHOTO_RE.sub(repl, text), fixed


_STYLE_RE = re.compile(r"(<style[^>]*>)(.*?)(</style>)", re.S | re.I)
_HIDDEN_RE = re.compile(r"(?<![\w-])(opacity\s*:\s*0(?:\.0+)?|visibility\s*:\s*hidden)(?=\s*[;}!])", re.I)


def neutralize_hidden_content(text: str) -> tuple[str, int]:
    """Scroll-reveal CSS leaves pages blank in Employz.ai's editor (no JS). Force such rules visible."""
    count = 0

    def fix_style(m: re.Match) -> str:
        nonlocal count
        css, n = _HIDDEN_RE.subn(lambda h: "opacity:1" if h.group(1).lower().startswith("opacity") else "visibility:visible", m.group(2))
        count += n
        return m.group(1) + css + m.group(3)

    return _STYLE_RE.sub(fix_style, text), count


def build_assets_appendix() -> str:
    return f"""

---

## APPENDIX A — CURATED PHOTO LIBRARY (the only external images you may use)
Format: `code | tags | mood | alt text | base URL`. Copy each base URL **character for character** (the id is exactly 13 digits, a hyphen, then 12 letters/digits — never merge two ids). Always append size parameters to the base URL:
hero/full-bleed `?auto=format&fit=crop&q=80&w=1600`, bands and split images `?auto=format&fit=crop&q=80&w=1200`, portraits and thumbnails `?auto=format&fit=crop&q=80&w=800`. Add `&h=` with `fit=crop` when you need a fixed ratio (e.g. `&w=1600&h=900`).
Moods: light = pale, airy (A Journal, B Broadsheet, D Monograph, G Atelier); warm = amber/paper (A, G); dark = deep shadows (C Quarterly, H Observatory, E Ledger); cool = blue-grey (D, E); mono = black-and-white (F Gazette — also convert any photo with `filter:grayscale(1)`); neutral = fits any direction.
Every image needs a real `alt`, `loading="lazy"` (except the hero image), and a small italic credit line `Photo: Unsplash` in the caption or near the image.

{photo_library_md()}

## APPENDIX B — ICON SPRITE (paste verbatim once per page, as the first child of `.ed-site`)
Use an icon with `<svg class="ed-ico" aria-hidden="true"><use href="#i-compass"/></svg>` and style `.ed-site .ed-ico{{width:1.25em;height:1.25em;stroke:currentColor;fill:none;flex:none}}`. Available ids: {", ".join("i-" + k for k in ICONS)}.

```html
{icon_sprite()}
```
"""
