"""Website Builder template set v2: every template has its own header + hero, its own style kit, and section
designs drawn from a library of 12-14 designs per section type. Neighbouring template numbers share no section design."""
from __future__ import annotations

import re

from .render import E, _btn, _fallback_photo, _icon, _items, _motif, _on_accent, _photo_alt, _photo_url, _t, nav_html

BUILT = 100         # templates 1-25 pair hero N with header N; 26-100 pair each opening with a different header, kit and section set
OPENINGS = 25
PLANNED = 100
BATCH = 25

# name, display font, body font, Google Fonts query, heading weight, letter-spacing, h1 scale, transform, button radius, card radius, head style, photo frame css
KITS = [
    ("Grotesk Modern", "Bricolage Grotesque", "Instrument Sans", "family=Bricolage+Grotesque:opsz,wdth,wght@12..96,75..100,400..800&family=Instrument+Sans:wght@400;500;600;700", 800, "-.03em", 1, "none", "999px", "22px", 0, ""),
    ("Soft Geometric", "Sora", "Manrope", "family=Sora:wght@500;600;700;800&family=Manrope:wght@400;500;600;700", 700, "-.02em", .92, "none", "14px", "18px", 2, ""),
    ("Swiss Sharp", "Space Grotesk", "DM Sans", "family=Space+Grotesk:wght@500;600;700&family=DM+Sans:wght@400;500;600;700", 700, "-.02em", 1, "none", "4px", "8px", 3, "P{border-radius:0}"),
    ("Editorial Serif", "Fraunces", "Inter", "family=Fraunces:opsz,wght@9..144,500;9..144,700;9..144,800&family=Inter:wght@400;500;600;700", 700, "-.01em", 1, "none", "999px", "6px", 1, ""),
    ("Friendly Round", "Outfit", "Nunito Sans", "family=Outfit:wght@500;600;700;800&family=Nunito+Sans:wght@400;500;600;700", 800, "-.02em", 1, "none", "12px", "28px", 0, "P{border:6px solid #fff;box-shadow:0 20px 50px -25px rgba(0,0,0,.4)}"),
    ("Brutal Wide", "Syne", "Instrument Sans", "family=Syne:wght@600;700;800&family=Instrument+Sans:wght@400;500;600;700", 800, "-.03em", .95, "none", "0px", "0px", 5, "P{border-radius:0}"),
    ("Classic Print", "Playfair Display", "Source Sans 3", "family=Playfair+Display:wght@500;700;800&family=Source+Sans+3:wght@400;600;700", 700, "0", .95, "none", "2px", "2px", 1, "P img{filter:saturate(.75)}"),
    ("Display Serif", "DM Serif Display", "DM Sans", "family=DM+Serif+Display&family=DM+Sans:wght@400;500;600;700", 400, "-.01em", 1.05, "none", "999px", "18px", 0, ""),
    ("Poster Caps", "Archivo", "Archivo", "family=Archivo:wght@400;500;700;800", 800, "-.01em", .85, "uppercase", "0px", "0px", 3, "P{border-radius:0}"),
    ("Clean Product", "Plus Jakarta Sans", "Inter", "family=Plus+Jakarta+Sans:wght@500;700;800&family=Inter:wght@400;500;600;700", 800, "-.03em", .95, "none", "10px", "16px", 2, ""),
    ("Bookish", "Libre Baskerville", "Karla", "family=Libre+Baskerville:wght@400;700&family=Karla:wght@400;500;700", 700, "0", .82, "none", "4px", "4px", 5, "P{border-radius:2px;outline:1px solid rgba(127,127,127,.4);outline-offset:6px}"),
    ("Bold Pill", "Epilogue", "Work Sans", "family=Epilogue:wght@500;700;800&family=Work+Sans:wght@400;500;600", 800, "-.03em", .95, "none", "999px", "30px", 4, ""),
    ("Quiet Luxury", "Cormorant Garamond", "Mulish", "family=Cormorant+Garamond:wght@500;600;700&family=Mulish:wght@400;600;700", 600, "0", 1.15, "none", "0px", "2px", 1, "P{border-radius:0}"),
    ("Leaf Corners", "Red Hat Display", "Red Hat Text", "family=Red+Hat+Display:wght@500;700;800&family=Red+Hat+Text:wght@400;500;600", 800, "-.02em", .95, "none", "8px", "12px", 0, "P{border-radius:12px clamp(40px,8vw,90px)}"),
    ("Newsroom", "Newsreader", "IBM Plex Sans", "family=Newsreader:wght@400;600;700&family=IBM+Plex+Sans:wght@400;500;600", 600, "-.01em", 1.05, "none", "4px", "10px", 3, ""),
    ("Condensed Caps", "Oswald", "Source Sans 3", "family=Oswald:wght@500;600;700&family=Source+Sans+3:wght@400;600;700", 600, ".01em", .92, "uppercase", "2px", "6px", 4, ""),
    ("Rounded Tech", "Urbanist", "Urbanist", "family=Urbanist:wght@400;600;800", 800, "-.02em", 1, "none", "16px", "24px", 2, ""),
    ("Friendly Wide", "Lexend", "Lexend", "family=Lexend:wght@400;500;700", 700, "-.03em", .88, "none", "999px", "14px", 5, ""),
    ("Light Serif", "Instrument Serif", "Instrument Sans", "family=Instrument+Serif&family=Instrument+Sans:wght@400;500;600;700", 400, "-.01em", 1.12, "none", "999px", "20px", 0, ""),
    ("Industrial", "Barlow Condensed", "Barlow", "family=Barlow+Condensed:wght@500;600;700&family=Barlow:wght@400;500;600", 700, ".01em", 1.08, "uppercase", "0px", "4px", 4, "P{border-radius:0}"),
]

# "story" is the home page's About section: third after the hero, so it never sits right under the hero's photo.
FLOWS = [
    ["compare", "for", "story", "dark", "steps", "gains", "testimonials", "principles"],
    ["for", "compare", "story", "steps", "dark", "testimonials", "principles", "gains"],
    ["dark", "compare", "story", "steps", "for", "gains", "testimonials", "principles"],
    ["compare", "steps", "story", "for", "testimonials", "principles", "dark", "gains"],
    ["steps", "for", "story", "compare", "gains", "dark", "testimonials", "principles"],
    ["for", "steps", "story", "testimonials", "compare", "dark", "gains", "principles"],
    ["compare", "dark", "story", "for", "gains", "steps", "principles", "testimonials"],
    ["steps", "compare", "story", "dark", "for", "testimonials", "gains", "principles"],
]

_DIMS = {"compare": (12, 5, 1), "for": (14, 5, 0), "principles": (14, 5, 3), "dark": (14, 5, 7), "steps": (12, 7, 2), "gains": (12, 5, 4),
         "testimonials": (12, 7, 5), "story": (12, 5, 6), "offers": (12, 7, 1), "pricing": (12, 5, 8), "contact": (12, 7, 9), "faq": (12, 5, 10),
         "cta": (12, 7, 3), "foot": (12, 5, 2), "ph": (12, 7, 6)}


def get_template(n: int) -> dict:
    i = n - 1
    b = i // OPENINGS  # batch 0-3
    t = {"n": n, "v": 2, "hero": i % OPENINGS, "head": (i + 6 * b) % OPENINGS,
         "kit": (i * 7 + 3 * b) % len(KITS), "flow": (i * 3 + b) % len(FLOWS)}
    for k, (size, step, off) in _DIMS.items():
        t[k] = (i * step + off) % size
    return t


# --------------------------------------------------------------------------- CSS library ("&" = this design, "§" = its section)
GLOBAL = """.ed-site .ed-sec,.ed-site .d-cta,.ed-site .d-ph{--cb:#fff;--cl:rgba(0,0,0,.11);--ct:var(--ink);--cm:var(--muted)}.ed-site .ed-dark{--cb:rgba(255,255,255,.06);--cl:rgba(255,255,255,.16);--ct:#fff;--cm:rgba(255,255,255,.72)}
.ed-site .ed-soft .ed-notfor{background:#fff;border:1px solid rgba(0,0,0,.08)}.ed-site .ed-dark .ed-notfor{background:rgba(255,255,255,.06);color:rgba(255,255,255,.75)}.ed-site .ed-dark .ed-notfor b{color:#fff}.ed-site .ed-foot{border-top:1px solid rgba(255,255,255,.14)}
.ed-site .ed-sec-head .ed-lede{margin-top:1rem}.ed-site .d-split{display:grid;grid-template-columns:.8fr 1.2fr;gap:clamp(1.5rem,5vw,4.5rem);align-items:start}.ed-site .d-split>*{min-width:0}.ed-site .d-split .ed-sec-head{display:block !important;margin-bottom:0;position:sticky;top:1.5rem;border:0;padding:0;text-align:left}.ed-site .d-split .ed-sec-head>div{display:block}
@media(max-width:860px){.ed-site .d-split{grid-template-columns:1fr}.ed-site .d-split .ed-sec-head{position:static}}
.ed-site .d-cards{display:grid;gap:1.2rem;grid-template-columns:repeat(auto-fit,minmax(min(100%,250px),1fr))}.ed-site .d-card{min-width:0}.ed-site .d-card h3{font-family:var(--display);font-size:1.18rem;line-height:1.25;color:var(--ct);margin-bottom:.45rem}.ed-site .d-card p{color:var(--cm);font-size:.98rem}.ed-site .d-n{display:block;font-family:var(--display);font-weight:800;font-size:1.9rem;line-height:1;color:var(--accent);margin-bottom:.8rem}.ed-site .d-ci{display:none}
.ed-site .d-stats{display:grid;grid-template-columns:repeat(auto-fit,minmax(150px,1fr));gap:1.5rem;margin:2.2rem 0 0;padding-top:2rem;border-top:1px solid var(--cl)}.ed-site .d-stats.top{margin:0 0 2.2rem;padding:0 0 2rem;border-top:0;border-bottom:1px solid var(--cl)}.ed-site .d-stats b,.ed-site .h-st b{display:block;font-family:var(--display);font-size:clamp(1.8rem,3vw,2.6rem);line-height:1;color:var(--accent)}.ed-site .d-stats span{font-size:.9rem;color:var(--cm)}
.ed-site .d-cmp{display:grid;grid-template-columns:1fr 1fr;gap:1.2rem}.ed-site .d-col{min-width:0;padding:1.6rem;border-radius:var(--rc)}.ed-site .d-col h3{font-family:var(--display);font-size:1.25rem;margin-bottom:1rem;display:flex;align-items:center;gap:.6rem;color:var(--ct)}.ed-site .d-col li{display:flex;gap:.7rem;align-items:flex-start;padding:.55rem 0}.ed-site .d-col.b,.ed-site .d-row .b{color:var(--cm)}.ed-site .d-col.a .ed-ic,.ed-site .d-row .a .ed-ic{color:var(--accent)}.ed-site .d-col .ed-ic,.ed-site .d-row .ed-ic{margin-top:.2rem}
.ed-site .d-row,.ed-site .d-hd{display:grid;grid-template-columns:1fr 1fr}.ed-site .d-row>div{display:flex;gap:.7rem;align-items:flex-start;padding:1rem 1.4rem;min-width:0}.ed-site .d-hd span{padding:1rem 1.4rem;font-family:var(--display);font-weight:800;font-size:1.1rem}
@media(max-width:760px){.ed-site .d-cmp{grid-template-columns:1fr}.ed-site .d-hd{display:none}.ed-site .d-row{grid-template-columns:1fr}}
.ed-site .d-steps{display:grid;gap:1.2rem}.ed-site .d-step{min-width:0}.ed-site .d-step h3{font-family:var(--display);font-size:1.25rem;color:var(--ct);margin-bottom:.4rem}.ed-site .d-step p{color:var(--cm)}.ed-site .d-sn{font-family:var(--display);font-weight:800;color:var(--accent);line-height:1}.ed-site .d-step img{border-radius:var(--rc);aspect-ratio:3/2;object-fit:cover;width:100%;max-width:420px;margin-top:.9rem}
.ed-site .d-gains{display:grid;gap:.4rem 2rem;color:var(--ct)}.ed-site .d-gains li{display:flex;gap:.8rem;align-items:flex-start;min-width:0}.ed-site .d-gains .ed-ic{color:var(--accent);margin-top:.25rem}
.ed-site .d-quotes{display:grid;gap:1.4rem;grid-template-columns:repeat(auto-fit,minmax(min(100%,300px),1fr))}.ed-site .d-q{display:flex;flex-direction:column;gap:1.1rem;min-width:0}.ed-site .d-q>.ed-ic{width:32px;height:32px;color:var(--accent);fill:currentColor;stroke:none}.ed-site .d-q p{font-size:1.1rem;line-height:1.5;color:var(--ct);flex:1}.ed-site .d-q footer{display:flex;align-items:center;gap:.7rem;font-size:.92rem;color:var(--ct)}.ed-site .d-q small{display:block;color:var(--cm);font-size:.8rem}
.ed-site .d-story{display:grid;grid-template-columns:.85fr 1.15fr;gap:clamp(2rem,5vw,4rem);align-items:start}.ed-site .d-story>*{min-width:0}.ed-site .d-por{aspect-ratio:4/5;max-height:560px;border-radius:var(--rc);overflow:hidden;background:var(--mist)}.ed-site .d-por img{width:100%;height:100%;object-fit:cover}.ed-site .d-txt p{font-size:1.08rem;margin-bottom:1rem}.ed-site .d-creds{margin-top:1.6rem;display:grid;gap:.5rem}.ed-site .d-creds li{display:flex;gap:.7rem;align-items:flex-start;padding:.7rem 1rem;background:var(--cb);border:1px solid var(--cl);border-radius:12px}.ed-site .d-creds .ed-ic{color:var(--accent);margin-top:.2rem}
@media(max-width:860px){.ed-site .d-story{grid-template-columns:1fr}.ed-site .d-por{max-width:380px}}
.ed-site .d-offers{display:grid;gap:1.6rem}.ed-site .d-offer{display:grid;grid-template-columns:1fr 1fr;gap:clamp(1.5rem,4vw,3.5rem);align-items:center;min-width:0}.ed-site .d-offer>*{min-width:0}.ed-site .d-oimg{aspect-ratio:16/10;border-radius:var(--rc);overflow:hidden;background:var(--mist)}.ed-site .d-oimg img{width:100%;height:100%;object-fit:cover}.ed-site .d-oimg:empty{display:none}.ed-site .d-offer:has(.d-oimg:empty){grid-template-columns:1fr}
.ed-site .d-ob h3{font-family:var(--display);font-size:clamp(1.4rem,2.4vw,1.9rem);color:var(--ct);margin:.3rem 0 .6rem}.ed-site .d-od>p{color:var(--cm);font-size:1.05rem;margin-bottom:.6rem}.ed-site .d-inc li{display:flex;gap:.7rem;padding:.4rem 0}.ed-site .d-inc .ed-ic{color:var(--accent);margin-top:.2rem}
@media(max-width:860px){.ed-site .d-offer{grid-template-columns:1fr}}
.ed-site .d-plans{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,260px),1fr));gap:1.2rem;align-items:stretch}.ed-site .d-plan{display:flex;flex-direction:column;gap:1rem;min-width:0;padding:1.8rem;border-radius:var(--rc)}.ed-site .d-plan h3{font-family:var(--display);font-size:1.2rem;color:var(--ct)}.ed-site .d-price{font-family:var(--display);font-weight:800;font-size:2.1rem;line-height:1.05;color:var(--ct)}.ed-site .d-price small{font-family:var(--body);font-weight:500;font-size:.9rem;color:var(--cm)}.ed-site .d-pt{color:var(--cm)}.ed-site .d-plan .d-inc{flex:1}.ed-site .d-plan .ed-btn{justify-content:center}
.ed-site .d-rows{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,240px),1fr));gap:1rem}.ed-site .d-cr{display:flex;gap:1rem;align-items:center;padding:1.2rem 1.3rem;min-width:0}.ed-site .d-cr .ed-ic{width:26px;height:26px;color:var(--accent)}.ed-site .d-cr small{display:block;font-size:.78rem;color:var(--cm);text-transform:uppercase;letter-spacing:.06em}.ed-site .d-cr b{color:var(--ct);overflow-wrap:anywhere}
.ed-site .d-csteps{display:grid;gap:1rem;margin-top:2.5rem}.ed-site .d-csteps article{display:grid;grid-template-columns:52px 1fr;gap:1rem}.ed-site .d-csteps span{font-family:var(--display);font-weight:800;font-size:1.6rem;color:var(--accent);line-height:1}.ed-site .d-csteps h3{font-family:var(--display);font-size:1.15rem;color:var(--ct)}.ed-site .d-csteps p{color:var(--cm)}
.ed-site .d-faq details{min-width:0}.ed-site .d-faq summary{list-style:none;cursor:pointer;display:flex;justify-content:space-between;align-items:center;gap:1rem;padding:1.1rem 0;font-family:var(--display);font-weight:700;font-size:1.08rem;color:var(--ct)}.ed-site .d-faq summary::-webkit-details-marker{display:none}.ed-site .d-faq summary .ed-ic{color:var(--accent);transition:transform .2s}.ed-site .d-faq details[open] summary .ed-ic{transform:rotate(45deg)}.ed-site .d-faq details p{padding:0 0 1.2rem;color:var(--cm);max-width:68ch}
.ed-site .d-cta{padding:clamp(3rem,7vw,6rem) 0}.ed-site .d-fc{display:grid;grid-template-columns:1.2fr .8fr;gap:2rem;align-items:center;border-radius:calc(var(--rc) + 8px);padding:clamp(2rem,5vw,4rem);background:var(--ink);color:#fff;--fh:#fff;--fp:rgba(255,255,255,.78);--fl:rgba(255,255,255,.16)}.ed-site .d-fc>*{min-width:0}.ed-site .d-fc:has(.d-fm:only-child){grid-template-columns:1fr}.ed-site .d-fc .ed-h2{color:var(--fh)}.ed-site .d-fm p{color:var(--fp);margin-top:.8rem;max-width:60ch}.ed-site .d-ff{display:grid;gap:.6rem}.ed-site .d-ff li{display:flex;gap:.6rem;align-items:center;border:1px solid var(--fl);border-radius:12px;padding:.8rem 1rem;font-size:.95rem;color:var(--fh)}.ed-site .d-ff .ed-ic{color:var(--accent)}
@media(max-width:860px){.ed-site .d-fc{grid-template-columns:1fr}}
.ed-site .d-ph{padding:clamp(2.5rem,6vw,5rem) 0;background:var(--pb,var(--mist));color:var(--pc,var(--ink))}.ed-site .d-ph .ed-h1{font-size:clamp(2.1rem,5vw,3.8rem);max-width:18ch}.ed-site .d-phl{font-size:clamp(1.05rem,1.6vw,1.25rem);margin-top:1.1rem;max-width:60ch;opacity:.8}.ed-site .d-crumb{font-size:.8rem;letter-spacing:.08em;text-transform:uppercase;opacity:.65;margin-bottom:1.4rem}.ed-site .d-ph.ph-d{--pb:var(--ink);--pc:#fff}.ed-site .d-ph.ph-d .ed-eyebrow{color:var(--accent)}
.ed-site .hd-util{display:none;font-size:.8rem;padding:.45rem 0;border-bottom:1px solid rgba(127,127,127,.25)}.ed-site .hd-util .ed-wrap{display:flex;justify-content:space-between;gap:.3rem 1rem;flex-wrap:wrap}
.ed-site .ed-hero-grid:has(.ed-hero-copy:only-child){grid-template-columns:1fr}.ed-site .ed-hero-grid+.ed-stats{margin-top:0;margin-bottom:clamp(2.2rem,5vw,4rem)}
.ed-site .h-st{display:grid;gap:1.2rem}.ed-site .h-st span{font-size:.9rem;opacity:.75}
.ed-site .h-ban{position:relative;padding:clamp(2.5rem,6vw,5.5rem) 0 clamp(2.2rem,5vw,4rem)}.ed-site .h-row{display:grid;grid-template-columns:1.3fr .7fr;gap:clamp(1.5rem,5vw,4rem);align-items:end;margin-top:2.2rem;padding-top:2rem;border-top:1px solid rgba(127,127,127,.32)}.ed-site .h-row>*{min-width:0}.ed-site .h-row .ed-hero-sub{margin-top:0}.ed-site .h-row .ed-assure{flex-direction:column;gap:.7rem;margin-top:0;font-size:1rem}.ed-site .h-ban~.ed-stats{position:relative;margin:0 0 clamp(2.2rem,5vw,4rem)}
.ed-site .h-bg{position:absolute;inset:0;background-size:cover;background-position:center}.ed-site .h-bg::after{content:"";position:absolute;inset:0;background:linear-gradient(90deg,color-mix(in srgb,var(--ink) 94%,transparent) 0%,color-mix(in srgb,var(--ink) 72%,transparent) 55%,color-mix(in srgb,var(--ink) 38%,transparent))}.ed-site .h-in{position:relative;padding:clamp(4rem,10vw,8rem) 0;max-width:720px}.ed-site .h-in+.ed-stats{position:relative;margin:0 0 clamp(2rem,5vw,3.5rem)}
.ed-site .h-proof{position:relative;background:color-mix(in srgb,currentColor 7%,transparent);border:1px solid rgba(127,127,127,.28);border-radius:var(--rc);padding:clamp(1.4rem,3vw,2.2rem);display:grid;gap:1.6rem}.ed-site .h-proof .ed-assure{flex-direction:column;margin:0}.ed-site .h-proof .h-st+.ed-assure{padding-top:1.4rem;border-top:1px solid rgba(127,127,127,.28)}
.ed-site .h-wide{position:relative;border-radius:var(--rc);overflow:hidden;aspect-ratio:21/9;margin-bottom:clamp(2rem,5vw,3.5rem)}.ed-site .h-wide img{width:100%;height:100%;object-fit:cover;object-position:center 30%}
.ed-site .h-side{display:grid;grid-template-columns:220px 1fr;gap:clamp(2rem,5vw,4.5rem);padding:clamp(2.5rem,6vw,5.5rem) 0;position:relative;align-items:start}.ed-site .h-side>*{min-width:0}.ed-site .h-side:has(.ed-hero-copy:only-child){grid-template-columns:1fr}.ed-site .h-stats{border-right:1px solid rgba(127,127,127,.3);padding-right:1.5rem}
@media(max-width:860px){.ed-site .h-row{grid-template-columns:1fr;align-items:start}.ed-site .h-side{grid-template-columns:1fr}.ed-site .h-stats{order:2;border-right:0;border-top:1px solid rgba(127,127,127,.3);padding:1.5rem 0 0}.ed-site .h-stats .h-st{grid-template-columns:repeat(auto-fit,minmax(130px,1fr))}}
"""

HEAD_CSS = [
    "",
    ".ed-site .ed-sec-head{text-align:center;margin-left:auto;margin-right:auto}.ed-site .ed-sec-head .ed-lede{margin-left:auto;margin-right:auto}",
    ".ed-site .ed-sec-head{max-width:none;display:grid;grid-template-columns:1fr 1fr;gap:1rem clamp(1.5rem,4vw,4rem);align-items:end}.ed-site .ed-sec-head>div:only-child{grid-column:1/-1}.ed-site .ed-sec-head .ed-lede{margin-top:0}@media(max-width:760px){.ed-site .ed-sec-head{grid-template-columns:1fr}}",
    ".ed-site .ed-sec-head{border-top:2px solid var(--ct);padding-top:1.2rem;max-width:none}.ed-site .ed-sec-head .ed-h2{max-width:22ch}",
    ".ed-site{counter-reset:s}.ed-site .ed-sec-head{counter-increment:s}.ed-site .ed-sec-head .ed-h2::before{content:counter(s,decimal-leading-zero);display:block;font-family:var(--body);font-size:.9rem;font-weight:700;letter-spacing:.14em;color:var(--accent);margin-bottom:.6rem}",
    "@media(min-width:861px){.ed-site .ed-sec-head{max-width:none;display:grid;grid-template-columns:200px 1fr;gap:.6rem 2rem}.ed-site .ed-sec-head>div{display:contents}.ed-site .ed-sec-head .ed-eyebrow{grid-column:1;grid-row:1;align-self:start;margin-top:.7rem}.ed-site .ed-sec-head .ed-h2,.ed-site .ed-sec-head .ed-lede{grid-column:2}}",
]

_BOX = "background:var(--cb);border:1px solid var(--cl);border-radius:var(--rc)"
CARDS = [
    "& .d-card{@BOX;padding:1.6rem}",
    "&{grid-template-columns:1fr;gap:0}& .d-card{display:grid;grid-template-columns:64px 1fr;gap:1.2rem;padding:1.5rem 0;border-top:1px solid var(--cl)}& .d-card:last-child{border-bottom:1px solid var(--cl)}& .d-n{font-size:1.5rem;margin:0}& h3{margin:0;font-size:1.3rem}@media(min-width:761px){& .d-card>div{display:grid;grid-template-columns:1fr 1.5fr;gap:.4rem 1.5rem}}",
    "&{grid-template-columns:repeat(auto-fit,minmax(min(100%,340px),1fr))}& .d-card{display:flex;gap:1rem;@BOX;border-left:4px solid var(--accent);padding:1.4rem}& .d-n{display:none}& .d-ci{display:grid;place-items:center;flex:none;width:40px;height:40px;border-radius:50%;background:color-mix(in srgb,var(--accent) 20%,transparent);color:var(--accent)}",
    "&{gap:2rem 1.6rem}& .d-card{border-top:3px solid var(--accent);padding-top:1.3rem}& .d-n{font-size:2.6rem}",
    "& .d-card{position:relative;@BOX;padding:4.4rem 1.6rem 1.6rem;overflow:hidden}& .d-n{position:absolute;right:.8rem;top:.4rem;font-size:3.6rem;margin:0;color:transparent;-webkit-text-stroke:1.5px color-mix(in srgb,var(--accent) 60%,transparent)}",
    "&{grid-template-columns:repeat(auto-fit,minmax(min(100%,380px),1fr));gap:1.8rem 2.5rem}& .d-card{display:flex;gap:1rem}& .d-n{flex:none;width:44px;height:44px;border-radius:50%;background:var(--accent);color:var(--onacc);display:grid;place-items:center;font-size:1rem;margin:0}",
    "& .d-card{@BOX;overflow:hidden}& .d-n{background:var(--accent);color:var(--onacc);font-size:.85rem;letter-spacing:.14em;padding:.6rem 1.4rem;margin:0}& .d-n::before{content:\"NO. \"}& .d-card>div{padding:1.3rem 1.4rem 1.5rem}",
    "& .d-card{@BOX;padding:1.6rem}@media(min-width:900px){& .d-card:nth-child(even){transform:translateY(1.8rem)}&{padding-bottom:1.8rem}}",
    "&{grid-template-columns:1fr;gap:.9rem}& .d-card{display:grid;grid-template-columns:84px 1fr;@BOX;overflow:hidden}& .d-n{background:var(--ink2);color:var(--accent);display:grid;place-items:center;margin:0;font-size:1.5rem}& .d-card>div{padding:1.3rem 1.5rem}",
    "& .d-card{@BOX;padding:1.6rem}@media(min-width:900px){&{grid-template-columns:repeat(3,1fr)}& .d-card:first-child{grid-column:span 2}& .d-card:last-child:nth-child(3){grid-column:1/-1}}& .d-card:first-child{background:var(--accent);border-color:transparent}& .d-card:first-child h3,& .d-card:first-child p,& .d-card:first-child .d-n{color:var(--onacc)}& .d-card:first-child h3{font-size:1.5rem}",
    "&{gap:2.2rem 2rem}& .d-n{font-size:.8rem;letter-spacing:.16em;color:var(--cm);margin-bottom:.6rem}& h3{font-size:1.35rem;padding-bottom:.7rem;border-bottom:2px solid var(--accent);margin-bottom:.8rem}",
    "& .d-card{border:1.5px dashed var(--cl);border-radius:var(--rc);padding:1.6rem}& .d-n{display:inline-block;font-size:.8rem;letter-spacing:.1em;border:1.5px solid var(--accent);border-radius:999px;padding:.3rem .8rem}",
    "&{gap:0;border:1px solid var(--cl)}& .d-card{padding:1.8rem}& .d-card:nth-child(odd){background:color-mix(in srgb,var(--accent) 9%,transparent)}& .d-n{font-size:1.2rem}",
    "&{gap:0 1.6rem}& .d-card{position:relative;padding:1.8rem 0 1.4rem;border-top:2px solid var(--cl)}& .d-card::before{content:\"\";position:absolute;top:-8px;left:0;width:14px;height:14px;border-radius:50%;background:var(--accent)}& .d-n{font-size:1.1rem}",
]

LIB = {
    "compare": [
        "& .d-col{@BOX}& .d-col.a{border:2px solid var(--accent);background:color-mix(in srgb,var(--accent) 6%,#fff)}& li+li{border-top:1px dashed var(--cl)}",
        "&{border:1px solid var(--cl);border-radius:var(--rc);overflow:hidden;background:var(--cb)}& .d-hd span:first-child{background:var(--mist);color:var(--muted)}& .d-hd span:last-child{background:var(--ink);color:#fff}& .d-row>div{border-top:1px solid var(--cl)}& .d-row .a{background:color-mix(in srgb,var(--accent) 8%,#fff);font-weight:600;color:var(--ink)}",
        "&{grid-template-columns:.8fr 1.2fr;gap:0}& .d-col.b{background:var(--cb);border:1px solid var(--cl);border-radius:var(--rc) 0 0 var(--rc)}& .d-col.a{background:var(--ink);color:#fff;border-radius:0 var(--rc) var(--rc) 0;padding:2.2rem}& .d-col.a h3{color:#fff;font-size:1.45rem}@media(max-width:760px){&{grid-template-columns:1fr}& .d-col.b{border-radius:var(--rc) var(--rc) 0 0}& .d-col.a{border-radius:0 0 var(--rc) var(--rc)}}",
        "&{gap:0}& .d-col{padding:.5rem clamp(1rem,3vw,3rem);border-radius:0}& .d-col.b{padding-left:0}& .d-col.a{border-left:2px solid var(--accent)}& h3{font-size:.85rem;letter-spacing:.14em;text-transform:uppercase}& li{font-size:1.1rem;padding:.8rem 0;border-bottom:1px solid var(--cl)}@media(max-width:760px){& .d-col.a{border-left:0;border-top:2px solid var(--accent);margin-top:1.5rem;padding:1.5rem 0 0}}",
        "&{grid-template-columns:1.3fr .7fr}& .d-col.a{order:-1;background:var(--accent);color:var(--onacc);padding:2.2rem}& .d-col.a h3{color:var(--onacc);font-size:1.5rem}& .d-col.a .ed-ic{color:var(--onacc)}& .d-col.a li{font-weight:600;font-size:1.08rem}& .d-col.b{border:1px dashed var(--cl);font-size:.95rem}@media(max-width:760px){&{grid-template-columns:1fr}}",
        "&{display:grid;gap:.9rem}& .d-hd span{padding:.2rem 1.4rem;font-size:.85rem;letter-spacing:.12em;text-transform:uppercase;color:var(--cm)}& .d-row{@BOX;position:relative}& .d-row .a{font-weight:600;color:var(--ct);border-left:1px solid var(--cl)}@media(min-width:761px){& .d-row::after{content:\"→\";position:absolute;left:50%;top:50%;transform:translate(-50%,-50%);width:30px;height:30px;border-radius:50%;background:var(--accent);color:var(--onacc);display:grid;place-items:center;font-weight:800}& .d-row .a{padding-left:2.2rem}}@media(max-width:760px){& .d-row .a{border-left:0;border-top:1px solid var(--cl)}}",
        "&{grid-template-columns:1fr;gap:2rem}& .d-col ul{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,220px),1fr));gap:.3rem 1.5rem}& .d-col.b{@BOX}& .d-col.a{border:2px solid var(--accent);background:color-mix(in srgb,var(--accent) 7%,#fff);position:relative}& .d-col.a::before{content:\"↓\";position:absolute;top:-1.6rem;left:50%;transform:translateX(-50%);width:34px;height:34px;border-radius:50%;background:var(--accent);color:var(--onacc);display:grid;place-items:center;font-weight:800}",
        "&{gap:1.2rem 3rem}& .d-col{padding:0}& .d-col.b li span{text-decoration:line-through;text-decoration-color:color-mix(in srgb,var(--muted) 60%,transparent)}& .d-col.a li{font-weight:700;color:var(--ct);font-size:1.08rem}& li{border-bottom:1px solid var(--cl);padding:.8rem 0}& h3{font-size:1.5rem}",
        "& .d-col.b{background:var(--mist);border:1px solid var(--cl)}& .d-col.a{background:#fff;border-top:5px solid var(--accent);box-shadow:0 30px 60px -30px rgba(0,0,0,.35);color:var(--text)}@media(min-width:761px){&{gap:0;align-items:center}& .d-col.b{padding:2rem 3.5rem 2rem 2rem}& .d-col.a{margin-left:-2rem;padding:2.4rem}}",
        "& .d-hd{display:none}& .d-row{border-bottom:1px solid var(--cl)}& .d-row>div{padding:1.1rem 0}& .d-row .a{font-weight:700;color:var(--ct)}@media(min-width:761px){& .d-row .a .ed-ic{display:none}& .d-row .a::before{content:\"→\";color:var(--accent);font-weight:800;margin-right:.4rem}}",
        "&{gap:0;border:2px solid var(--ink);border-radius:var(--rc);position:relative;background:var(--cb)}& .d-col{padding:2rem;border-radius:0}& .d-col.a{border-left:2px solid var(--ink)}@media(min-width:761px){&::after{content:\"→\";position:absolute;left:50%;top:1.6rem;transform:translateX(-50%);width:40px;height:40px;border-radius:50%;background:var(--ink);color:var(--accent);display:grid;place-items:center;font-weight:800}}@media(max-width:760px){& .d-col.a{border-left:0;border-top:2px solid var(--ink)}}",
        "&{grid-template-columns:1fr;gap:2rem}& .d-col{padding:0}& .d-col ul{display:flex;flex-wrap:wrap;gap:.6rem}& li{border-radius:999px;padding:.6rem 1.1rem;border:1.5px solid var(--cl);align-items:center}& .d-col.a li{background:var(--accent);color:var(--onacc);border-color:transparent;font-weight:700}& .d-col.a li .ed-ic{color:var(--onacc)}& .ed-ic{margin:0}",
    ],
    "steps": [
        "& .d-step{display:grid;grid-template-columns:72px 1fr;gap:1.2rem;padding:1.6rem;@BOX}& .d-sn{font-size:2.4rem}",
        "&{gap:0;padding-left:9px}& .d-step{border-left:2px solid color-mix(in srgb,var(--accent) 50%,transparent);padding:0 0 2.2rem 2rem;position:relative}& .d-step:last-child{padding-bottom:.3rem}& .d-step::before{content:\"\";position:absolute;left:-9px;top:.1rem;width:16px;height:16px;border-radius:50%;background:var(--accent);box-shadow:0 0 0 5px color-mix(in srgb,var(--accent) 25%,transparent)}& .d-sn{display:block;font-size:.85rem;letter-spacing:.16em;margin-bottom:.4rem}& .d-sn::before{content:\"STEP \"}& h3{font-size:1.4rem}",
        "&{grid-template-columns:repeat(auto-fit,minmax(min(100%,230px),1fr));gap:2rem 1.6rem}& .d-step{border-top:3px solid var(--accent);padding-top:1.3rem}& .d-sn{display:block;font-size:2.2rem;margin-bottom:.7rem}",
        "&{grid-template-columns:repeat(auto-fit,minmax(min(100%,220px),1fr));gap:2rem 0}& .d-step{position:relative;padding:0 1.2rem;text-align:center}& .d-sn{display:grid;place-items:center;width:64px;height:64px;margin:0 auto 1.1rem;border-radius:50%;background:var(--accent);color:var(--onacc);font-size:1.3rem;position:relative;z-index:1}& .d-step::before{content:\"\";position:absolute;top:32px;left:0;right:0;height:2px;background:var(--cl)}& .d-step:first-child::before{left:50%}& .d-step:last-child::before{right:50%}& .d-step img{margin-left:auto;margin-right:auto}",
        "& .d-step{padding:1.6rem;@BOX}& .d-sn{display:block;font-size:1.6rem;margin-bottom:.6rem}@media(min-width:861px){& .d-step{width:62%}& .d-step:nth-child(even){margin-left:auto}}",
        "&{gap:0}& .d-step{display:grid;grid-template-columns:minmax(64px,150px) 1fr;gap:1.5rem;align-items:start;padding:1.8rem 0;border-top:1px solid var(--cl)}& .d-step:last-child{border-bottom:1px solid var(--cl)}& .d-sn{font-size:clamp(3rem,7vw,5.5rem);color:transparent;-webkit-text-stroke:2px var(--accent)}& h3{font-size:1.5rem}",
        "&{grid-template-columns:repeat(auto-fit,minmax(min(100%,230px),1fr));gap:1.6rem}& .d-step{position:relative;@BOX;padding:1.5rem}& .d-sn{display:block;font-size:1.1rem;margin-bottom:.7rem}@media(min-width:861px){& .d-step:not(:last-child)::after{content:\"→\";position:absolute;right:-1.25rem;top:50%;transform:translateY(-50%);color:var(--accent);font-weight:800;z-index:1}}",
        "& .d-step{display:grid;grid-template-columns:56px 1fr;gap:1rem;padding:1.4rem 1.6rem;@BOX;border-left:5px solid var(--accent)}& .d-sn{font-size:1.8rem}@media(min-width:861px){& .d-step:nth-child(2){margin-left:6%}& .d-step:nth-child(3){margin-left:12%}& .d-step:nth-child(4){margin-left:18%}& .d-step:nth-child(n+5){margin-left:24%}}",
        "&{gap:2.2rem;padding-top:.9rem}& .d-step{position:relative;padding:2rem 1.6rem 1.6rem;@BOX}& .d-sn{position:absolute;top:-.9rem;left:1.4rem;background:var(--ink2);color:var(--accent);font-size:.85rem;letter-spacing:.12em;padding:.45rem .9rem;border-radius:var(--r)}& .d-sn::before{content:\"STAGE \"}",
        "&{grid-template-columns:repeat(auto-fit,minmax(min(100%,400px),1fr))}& .d-step{padding:1.6rem;background:color-mix(in srgb,var(--accent) 9%,transparent);border-radius:var(--rc)}& .d-sn{display:inline-block;font-size:.8rem;letter-spacing:.1em;background:var(--accent);color:var(--onacc);border-radius:999px;padding:.35rem .8rem;margin-bottom:.9rem}& .d-sn::before{content:\"Step \"}",
        "& .d-sn{display:block;font-size:1.5rem;margin-bottom:.5rem}@media(min-width:861px){&{gap:0;position:relative}&::before{content:\"\";position:absolute;left:50%;top:0;bottom:0;width:2px;background:var(--cl)}& .d-step{width:50%;padding:0 2.5rem 2.2rem 0;text-align:right;position:relative}& .d-step:nth-child(even){margin-left:50%;padding:0 0 2.2rem 2.5rem;text-align:left}& .d-step::after{content:\"\";position:absolute;top:.3rem;right:-8px;width:14px;height:14px;border-radius:50%;background:var(--accent)}& .d-step:nth-child(even)::after{right:auto;left:-6px}& .d-step img{margin-left:auto}& .d-step:nth-child(even) img{margin-left:0}}",
        "&{gap:0;border:1px solid var(--cl);border-radius:var(--rc);overflow:hidden}& .d-step{display:grid;grid-template-columns:70px 1fr;gap:1rem;padding:1.3rem 1.5rem;background:var(--cb)}& .d-step+.d-step{border-top:1px solid var(--cl)}& .d-sn{font-size:1.1rem;padding-top:.2rem}@media(min-width:861px){& .d-step>div{display:grid;grid-template-columns:1fr 1.6fr;gap:.5rem 1.5rem}& h3{margin:0}}",
    ],
    "gains": [
        "&{grid-template-columns:repeat(auto-fit,minmax(min(100%,380px),1fr))}& li{padding:.9rem 0;border-bottom:1px solid var(--cl);font-size:1.05rem}",
        "&{grid-template-columns:repeat(auto-fit,minmax(min(100%,250px),1fr));gap:1rem}& li{@BOX;padding:1.1rem 1.2rem;font-weight:600}",
        "&{counter-reset:g;gap:0}& li{counter-increment:g;padding:1.2rem 0;border-top:1px solid var(--cl);font-family:var(--display);font-size:clamp(1.2rem,2.2vw,1.7rem);line-height:1.3}& li::before{content:counter(g,decimal-leading-zero);font-family:var(--body);font-size:.85rem;font-weight:700;color:var(--accent);letter-spacing:.1em;min-width:2.5rem;padding-top:.5rem}& .ed-ic{display:none}",
        "&{display:flex;flex-wrap:wrap;gap:.7rem}& li{align-items:center;border:1.5px solid var(--cl);border-radius:999px;padding:.6rem 1.1rem;font-weight:600;background:var(--cb)}& .ed-ic{margin:0}",
        "&{grid-template-columns:repeat(auto-fit,minmax(min(100%,220px),1fr));gap:2rem 1.5rem}& li{flex-direction:column;gap:.9rem;font-size:1.05rem}& .ed-ic{width:44px;height:44px;padding:11px;border-radius:50%;background:var(--accent);color:var(--onacc);margin:0}",
        "& li{padding:1rem 0;border-bottom:1px solid var(--cl);font-size:1.08rem}",
        "&{background:var(--ink);color:#fff;border-radius:calc(var(--rc) + 6px);padding:clamp(1.5rem,4vw,3rem);grid-template-columns:repeat(auto-fit,minmax(min(100%,320px),1fr))}& li{padding:.8rem 0;border-bottom:1px solid rgba(255,255,255,.14)}",
        "&{counter-reset:g;grid-template-columns:repeat(auto-fit,minmax(min(100%,380px),1fr));gap:1.4rem 2.5rem}& li{counter-increment:g;align-items:center;font-size:1.05rem}& li::before{content:counter(g);flex:none;width:42px;height:42px;border-radius:50%;border:2px solid var(--accent);color:var(--accent);display:grid;place-items:center;font-weight:800;font-family:var(--display)}& .ed-ic{display:none}",
        "&{gap:.8rem;max-width:860px}& li{border-left:4px solid var(--accent);background:var(--cb);padding:1rem 1.3rem;font-size:1.05rem;box-shadow:0 0 0 1px var(--cl)}& .ed-ic{display:none}",
        "&{grid-template-columns:repeat(auto-fit,minmax(min(100%,280px),1fr));gap:0;border:1px solid var(--cl)}& li{padding:1.4rem;font-weight:600}& li:nth-child(odd){background:color-mix(in srgb,var(--accent) 10%,transparent)}",
        "&{display:block;font-family:var(--display);font-size:clamp(1.3rem,2.6vw,2.1rem);line-height:1.45}& li{display:inline}& li+li::before{content:\" / \";color:var(--accent)}& .ed-ic{display:none}",
        "&{background:var(--accent);color:var(--onacc);border-radius:var(--rc);padding:clamp(1.5rem,4vw,2.8rem);grid-template-columns:repeat(auto-fit,minmax(min(100%,300px),1fr));gap:1rem 2rem}& li{font-weight:600}& .ed-ic{color:var(--onacc)}",
    ],
    "testimonials": [
        "& .d-q{@BOX;border-top:4px solid var(--accent);padding:1.8rem}& p{font-family:var(--display)}",
        "& .d-q{background:var(--ink2);border-radius:26px;padding:1rem;gap:0}& .d-q>.ed-ic{display:none}& footer{order:-1;color:#fff;padding:.3rem .3rem .9rem;border-bottom:1px solid rgba(255,255,255,.14)}& small{color:rgba(255,255,255,.65)}& p{margin-top:.9rem;background:rgba(255,255,255,.1);color:#fff;border-radius:16px 16px 16px 4px;padding:.8rem 1rem;font-size:.97rem;flex:none}",
        "&{grid-template-columns:1fr;gap:3rem;max-width:900px;margin:0 auto;text-align:center}& .d-q{align-items:center}& p{font-family:var(--display);font-size:clamp(1.4rem,2.8vw,2.2rem);line-height:1.3}",
        "&{grid-template-columns:repeat(auto-fit,minmax(min(100%,400px),1fr));gap:2.5rem}& .d-q{position:relative;padding-left:4.2rem}& .d-q>.ed-ic{position:absolute;left:0;top:-.3rem;width:56px;height:56px}& p{font-size:1.2rem}",
        "& .d-q{display:grid;grid-template-columns:56px 1fr;gap:.6rem 1rem;@BOX;padding:1.5rem}& .d-q>.ed-ic{display:none}& p{grid-column:2;grid-row:1}& footer{display:contents}& .ed-av{grid-column:1;grid-row:1/3;width:56px;height:56px;font-size:1.1rem}& footer>div:last-child{grid-column:2}",
        "&{display:block;columns:2 320px;column-gap:1.4rem}& .d-q{break-inside:avoid;margin-bottom:1.4rem;@BOX;padding:1.6rem}",
        "& .d-q{background:var(--accent);border-radius:var(--rc);padding:1.8rem}& p,& footer,& small{color:var(--onacc)}& .d-q>.ed-ic{color:var(--onacc);opacity:.5}& .ed-av{background:var(--ink);color:#fff}",
        "& .d-q{background:var(--ink);border-radius:var(--rc);padding:1.8rem}& p,& footer{color:#fff}& small{color:rgba(255,255,255,.65)}& p{font-family:var(--display);font-size:1.2rem}",
        "& .d-q>.ed-ic{display:none}& p{position:relative;@BOX;padding:1.4rem 1.5rem;flex:none}& p::after{content:\"\";position:absolute;left:2rem;bottom:-9px;width:16px;height:16px;background:#fff;border:1px solid var(--cl);border-top:0;border-left:0;transform:rotate(45deg)}& footer{padding-left:1.2rem}",
        "&{grid-template-columns:1fr;gap:0}& .d-q{display:grid;grid-template-columns:1.6fr 1fr;gap:1rem 2.5rem;align-items:center;padding:1.8rem 0;border-top:1px solid var(--cl)}& .d-q:last-child{border-bottom:1px solid var(--cl)}& .d-q>.ed-ic{display:none}& p{font-family:var(--display);font-size:1.25rem}@media(max-width:760px){& .d-q{grid-template-columns:1fr}}",
        "& .d-q{@BOX;padding:1.6rem}& .d-q:first-child{grid-column:1/-1;background:var(--ink);border:0;padding:clamp(1.8rem,4vw,3rem)}& .d-q:first-child p{color:#fff;font-family:var(--display);font-size:clamp(1.3rem,2.6vw,2rem)}& .d-q:first-child footer{color:#fff}& .d-q:first-child small{color:rgba(255,255,255,.65)}",
        "&{max-width:760px;margin:0 auto;grid-template-columns:1fr;gap:2.5rem}& .d-q{border-left:3px solid var(--accent);padding-left:1.6rem}& .d-q>.ed-ic,& .ed-av{display:none}& p{font-style:italic;font-size:1.2rem}& footer::before{content:\"—\"}",
    ],
    "story": [
        "",
        "@media(min-width:861px){&{grid-template-columns:1.15fr .85fr}& .d-por{order:2}}",
        "&{grid-template-columns:1fr}& .d-por{aspect-ratio:16/7;max-height:420px;max-width:none}@media(min-width:861px){& .d-txt{columns:2;column-gap:3rem}& .d-creds{break-inside:avoid}}",
        "&{grid-template-columns:1fr;max-width:760px;margin:0 auto;justify-items:center}& .d-por{width:180px;aspect-ratio:1;border-radius:50%;border:5px solid var(--accent)}& .d-txt p:first-child{font-size:1.3rem;text-align:center}",
        "& .d-por{overflow:visible;position:relative;background:none}& .d-por img,& .d-por .ed-seal{border-radius:var(--rc);position:relative}& .d-por::before{content:\"\";position:absolute;inset:1.2rem -1.2rem -1.2rem 1.2rem;border:3px solid var(--accent);border-radius:var(--rc)}@media(max-width:860px){& .d-por{margin-right:1.2rem}}",
        "&{display:block}& .d-por{float:right;width:min(38%,300px);margin:0 0 1.2rem 2rem;aspect-ratio:1}& .d-txt p:first-child{font-size:1.3rem;font-family:var(--display);line-height:1.4}&::after{content:\"\";display:block;clear:both}",
        "@media(min-width:861px){& .d-por{position:sticky;top:1.5rem}}& .d-creds{grid-template-columns:repeat(auto-fit,minmax(min(100%,220px),1fr))}& .d-creds li{border-radius:var(--rc)}",
        "@media(min-width:861px){&{grid-template-columns:1.2fr .8fr}& .d-por{order:2;aspect-ratio:1}}& .d-creds{background:var(--ink);border-radius:var(--rc);padding:1.4rem}& .d-creds li{background:none;color:#fff;border:0;border-bottom:1px solid rgba(255,255,255,.14);border-radius:0;padding:.7rem 0}",
        "& .d-por{border-radius:999px 999px var(--rc) var(--rc)}& .d-txt p:first-child::first-letter{font-family:var(--display);font-size:3.4rem;font-weight:800;float:left;line-height:.85;margin:.1em .12em 0 0;color:var(--accent)}",
        "&{@BOX;padding:clamp(1.5rem,4vw,3rem);align-items:center}& .d-por{box-shadow:0 30px 60px -30px rgba(0,0,0,.4)}& .d-creds li{background:var(--mist);border:0}",
        "& .d-por{aspect-ratio:1;border-radius:0}& .d-por img{filter:grayscale(1)}& .d-creds{gap:0;border-left:2px solid var(--accent);padding-left:1.2rem}& .d-creds li{background:none;border:0;padding:.5rem 0;border-radius:0}& .d-creds .ed-ic{display:none}",
        "@media(min-width:861px){&{grid-template-columns:1.4fr .6fr}& .d-por{order:2;aspect-ratio:3/4}}& .d-txt p:first-child{font-family:var(--display);font-size:clamp(1.3rem,2.4vw,1.9rem);line-height:1.3;color:var(--ink)}",
    ],
    "offers": [
        "&{gap:0}& .d-offer{padding:clamp(1.5rem,3vw,2.5rem) 0;border-top:1px solid var(--cl)}@media(min-width:861px){& .d-offer:nth-child(even) .d-oimg{order:2}}",
        "&{grid-template-columns:repeat(auto-fit,minmax(min(100%,330px),1fr));align-items:start}& .d-offer{grid-template-columns:1fr;gap:0;@BOX;overflow:hidden}& .d-oimg{border-radius:0}& .d-ob{padding:1.7rem}",
        "& .d-offer{grid-template-columns:260px 1fr;align-items:stretch;gap:0;@BOX;overflow:hidden}& .d-offer:has(.d-oimg:empty){grid-template-columns:1fr}& .d-oimg{aspect-ratio:auto;border-radius:0;min-height:100%}& .d-ob{padding:1.8rem}@media(max-width:860px){& .d-offer{grid-template-columns:1fr}& .d-oimg{aspect-ratio:16/9}}",
        "&{counter-reset:o;gap:0}& .d-oimg{display:none}& .d-offer{counter-increment:o;grid-template-columns:90px 1fr;align-items:start;padding:2.2rem 0;border-top:2px solid var(--ink)}& .d-offer::before{content:counter(o,decimal-leading-zero);font-family:var(--display);font-weight:800;font-size:2.6rem;line-height:1;color:var(--accent)}@media(max-width:860px){& .d-offer{grid-template-columns:1fr}}",
        "&{gap:3rem}& .d-offer{grid-template-columns:1fr;gap:1.6rem}& .d-oimg{aspect-ratio:21/9}& .d-ob{max-width:820px}",
        "&{grid-template-columns:repeat(auto-fit,minmax(min(100%,340px),1fr));align-items:stretch}& .d-offer{grid-template-columns:1fr;gap:1.3rem;align-content:start;background:var(--ink);color:#fff;border-radius:var(--rc);padding:1.8rem;--ct:#fff;--cm:rgba(255,255,255,.75)}& .d-oimg{aspect-ratio:16/9}& .ed-tag{background:rgba(255,255,255,.12);color:#fff}& .ed-tag.price{background:var(--accent);color:var(--onacc)}& .ed-eyebrow{color:var(--accent)}",
        "&{gap:0}& .d-oimg{display:none}& .d-offer{grid-template-columns:1fr;padding:2rem 0;border-bottom:1px solid var(--cl)}@media(min-width:861px){& .d-ob{display:grid;grid-template-columns:.8fr 1.2fr;gap:3rem}}",
        "& .d-offer{grid-template-columns:1fr;@BOX;border-left:8px solid var(--accent);padding:1.8rem 2rem}& .d-oimg{display:none}",
        "&{grid-template-columns:repeat(auto-fit,minmax(min(100%,330px),1fr));align-items:start}& .d-offer{grid-template-columns:1fr;gap:1.2rem;@BOX;padding:1.6rem}& .d-offer:first-child{grid-column:1/-1;border:2px solid var(--accent)}@media(min-width:861px){& .d-offer:first-child:not(:has(.d-oimg:empty)){grid-template-columns:1fr 1fr;align-items:center}}",
        "&{gap:0}& .d-oimg{display:none}& .d-offer{grid-template-columns:1fr;border-top:4px solid var(--ink);padding:1.8rem 0 2.6rem}& h3{font-size:clamp(1.7rem,3.4vw,2.6rem)}@media(min-width:861px){& .d-ob{display:grid;grid-template-columns:1fr 1fr;gap:3rem}}",
        "& .d-offer{background:color-mix(in srgb,var(--accent) 8%,transparent);border-radius:var(--rc);padding:clamp(1.4rem,3vw,2.4rem)}@media(min-width:861px){& .d-oimg{order:2}}",
        "&{gap:2.5rem}& .d-offer{grid-template-columns:1fr;gap:0}& .d-oimg{aspect-ratio:21/9}& .d-ob{@BOX;padding:1.8rem;box-shadow:0 30px 60px -40px rgba(0,0,0,.4)}@media(min-width:861px){& .d-offer:not(:has(.d-oimg:empty)) .d-ob{margin:-4rem 2.5rem 0;position:relative}}",
    ],
    "pricing": [
        "& .d-plan{background:var(--cb);border:1px solid var(--cl)}& .featured{border:2px solid var(--accent);box-shadow:0 30px 60px -40px rgba(0,0,0,.4)}",
        "& .d-plan{background:var(--cb);border:1px solid var(--cl)}& .featured{background:var(--ink);border-color:var(--ink);color:#fff;--ct:#fff;--cm:rgba(255,255,255,.72)}",
        "&{grid-template-columns:1fr;gap:0}& .d-plan{border-top:1px solid var(--cl);border-radius:0;padding:1.8rem 0}@media(min-width:861px){& .d-plan{display:grid;grid-template-columns:1fr 1fr 1.4fr auto;gap:2rem;align-items:start}& .d-pt{display:none}}& .featured h3::after{content:\" ★\";color:var(--accent)}",
        "&{gap:0}& .d-plan{border-radius:0;border-left:1px solid var(--cl)}& .d-plan:first-child{border-left:0}& .featured{background:color-mix(in srgb,var(--accent) 10%,transparent)}@media(max-width:860px){& .d-plan{border-left:0;border-top:1px solid var(--cl)}}",
        "&{align-items:center}& .d-plan{background:color-mix(in srgb,var(--accent) 8%,transparent)}& .featured{background:var(--cb);border:2px solid var(--ink);padding:2.6rem 1.8rem;box-shadow:0 30px 60px -35px rgba(0,0,0,.45)}",
        "& .d-plan{background:var(--cb);border:1px solid var(--cl);text-align:center;align-items:center}& .d-price{order:-1;font-size:2.6rem;color:var(--accent)}& .d-inc{text-align:left}& .featured{border-top:6px solid var(--accent)}",
        "&{grid-template-columns:1fr}& .d-plan{background:var(--cb);border:1px solid var(--cl)}@media(min-width:861px){& .d-plan{display:grid;grid-template-columns:.8fr 1.2fr;gap:.6rem 2.5rem}& .d-plan h3,& .d-price,& .d-pt{grid-column:1}& .d-inc{grid-column:2;grid-row:1/4}& .d-plan .ed-btn{grid-column:2;justify-self:start}}& .featured{border-left:8px solid var(--accent)}",
        "& .d-plan{background:var(--cb);border:1px solid var(--cl);border-top:6px solid var(--ink)}& .featured{border-top-color:var(--accent)}& h3{text-transform:uppercase;letter-spacing:.1em;font-size:.9rem}",
        "& .d-plan{border:2px solid var(--ink);border-radius:0;background:var(--cb)}& .featured{background:var(--accent);--ct:var(--onacc);--cm:var(--onacc);color:var(--onacc)}& .featured .ed-ic{color:var(--onacc)}& .featured .ed-btn-pri{background:var(--ink) !important;color:#fff !important}",
        "& .d-plan{background:var(--cb);border:1px solid var(--cl)}& .d-price{align-self:flex-start;font-size:1.3rem;background:var(--accent);color:var(--onacc);border-radius:999px;padding:.5rem 1rem}& .d-price small{color:var(--onacc)}& .featured{outline:3px solid var(--accent);outline-offset:3px}",
        "&{grid-template-columns:1fr;gap:1rem}& .d-plan{background:color-mix(in srgb,var(--accent) 8%,transparent)}@media(min-width:861px){& .d-plan{flex-direction:row;flex-wrap:wrap;align-items:center;gap:1rem 2.5rem}& .d-plan h3{flex:1 1 180px}& .d-pt{flex:1 1 100%;order:5}& .d-inc{flex:1 1 100%;order:6;display:grid;grid-template-columns:repeat(auto-fit,minmax(240px,1fr));gap:0 2rem}}& .featured{background:var(--ink);color:#fff;--ct:#fff;--cm:rgba(255,255,255,.72)}",
        "& .d-plan{border:1.5px dashed var(--cl)}& .featured{border:0;background:var(--accent);color:var(--onacc);--ct:var(--onacc);--cm:var(--onacc)}& .featured .ed-ic{color:var(--onacc)}& .featured .ed-btn-pri{background:var(--ink) !important;color:#fff !important}",
    ],
    "contact": [
        "& .d-cr{@BOX}",
        "& .d-rows{grid-template-columns:1fr;gap:0}& .d-cr{padding:1.4rem 0;border-bottom:1px solid var(--cl)}& .d-cr b{font-family:var(--display);font-size:1.4rem}",
        "& .d-rows{background:var(--ink);border-radius:var(--rc);padding:clamp(1.2rem,3vw,2.2rem);--ct:#fff;--cm:rgba(255,255,255,.7)}& .d-cr{border:1px solid rgba(255,255,255,.14);border-radius:var(--rc)}",
        "@media(min-width:861px){&{display:grid;grid-template-columns:1fr 1fr;gap:3rem;align-items:start}& .d-csteps{margin-top:0}}& .d-rows{grid-template-columns:1fr}& .d-cr{@BOX}",
        "& .d-rows{grid-template-columns:1fr;gap:0}& .d-cr{padding:1rem 0;align-items:baseline}& .d-cr .ed-ic{display:none}& .d-cr b{display:inline-block;font-family:var(--display);font-size:clamp(1.5rem,4vw,2.8rem);line-height:1.15;border-bottom:3px solid var(--accent)}",
        "& .d-cr{flex-direction:column;text-align:center;padding:2rem 1.2rem;@BOX}& .d-cr .ed-ic{width:56px;height:56px;padding:15px;border-radius:50%;background:var(--accent);color:var(--onacc)}",
        "& .d-rows{display:flex;flex-wrap:wrap}& .d-cr{border:2px solid var(--accent);border-radius:999px;padding:.8rem 1.5rem}",
        "& .d-cr{background:color-mix(in srgb,var(--accent) 9%,transparent);border-radius:var(--rc)}& .d-cr::after{content:\"→\";margin-left:auto;color:var(--accent);font-weight:800}",
        "&{max-width:620px;margin:0 auto}& .d-rows{grid-template-columns:1fr}& .d-cr{@BOX;justify-content:center;text-align:center}",
        "& .d-rows{grid-template-columns:repeat(auto-fit,minmax(min(100%,320px),1fr))}& .d-cr{padding:0;@BOX;overflow:hidden;align-items:stretch}& .d-cr .ed-ic{width:64px;height:auto;min-height:64px;padding:19px;background:var(--ink2);color:var(--accent)}& .d-cr>div{padding:1rem 1rem 1rem 0;align-self:center}",
        "& .d-rows{background:var(--accent);border-radius:var(--rc);padding:clamp(1.2rem,3vw,2.2rem);--ct:var(--onacc);--cm:var(--onacc)}& .d-cr .ed-ic{color:var(--onacc)}& .d-cr{border-bottom:1px solid color-mix(in srgb,var(--onacc) 25%,transparent)}",
        "& .d-rows{grid-template-columns:1fr;gap:0;max-width:560px;border:2px dashed var(--cl);border-radius:var(--rc);padding:1rem 1.6rem;background:var(--cb)}& .d-cr{padding:1rem 0}& .d-cr+.d-cr{border-top:1px solid var(--cl)}",
    ],
    "faq": [
        "§ .ed-sec-head{display:block;text-align:center;margin-left:auto;margin-right:auto;border:0}§ .ed-sec-head>div{display:block}§ .ed-sec-head .ed-lede{margin:1rem auto 0}&{max-width:820px;margin:0 auto}& details{border-bottom:1px solid var(--cl)}",
        "& details{border-bottom:1px solid var(--cl)}",
        "&{display:grid;gap:.8rem;max-width:900px}& details{@BOX;padding:0 1.4rem}",
        "&{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,420px),1fr));gap:0 3rem;align-items:start}& details{border-top:1px solid var(--cl)}",
        "&{counter-reset:q;max-width:900px}& details{counter-increment:q;border-bottom:1px solid var(--cl)}& summary{justify-content:flex-start}& summary::before{content:counter(q,decimal-leading-zero);color:var(--accent);font-size:.85rem;letter-spacing:.1em;margin-right:.4rem}& summary .ed-ic{margin-left:auto}& details p{padding-left:2.4rem}",
        "&{background:var(--ink);border-radius:var(--rc);padding:clamp(1rem,3vw,2.2rem) clamp(1.2rem,4vw,3rem);--ct:#fff;--cm:rgba(255,255,255,.72)}& details+details{border-top:1px solid rgba(255,255,255,.14)}",
        "&{max-width:900px}& summary{flex-direction:row-reverse;justify-content:flex-end}& summary .ed-ic{width:34px;height:34px;padding:7px;border-radius:50%;background:var(--accent);color:var(--onacc)}& details{border-bottom:1px solid var(--cl)}& details p{padding-left:3.1rem}",
        "& details{border-top:3px solid var(--ink)}& summary{font-size:clamp(1.2rem,2.2vw,1.6rem);padding:1.4rem 0}",
        "&{display:grid;gap:.7rem;max-width:900px}& details{background:color-mix(in srgb,var(--accent) 10%,transparent);border-radius:calc(var(--rc) + 6px);padding:0 1.5rem}",
        "&{border:2px solid var(--ink);border-radius:var(--rc);padding:0 1.6rem;background:var(--cb);max-width:900px}& details+details{border-top:1px solid var(--cl)}",
        "&{max-width:900px}& details{border-left:4px solid var(--cl);padding-left:1.3rem;margin-bottom:.6rem}& details[open]{border-left-color:var(--accent)}",
        "& details{border-bottom:1px solid var(--cl)}& summary{justify-content:flex-start}& summary::before{content:\"Q\";flex:none;width:32px;height:32px;border-radius:var(--r);background:var(--ink2);color:var(--accent);display:grid;place-items:center;font-size:.85rem}& summary .ed-ic{margin-left:auto}& details p{padding-left:3rem}",
    ],
    "cta": [
        "& .d-fc{position:relative;overflow:hidden}& .d-fc::after{content:\"\";position:absolute;right:-20%;top:-40%;width:60%;aspect-ratio:1;border-radius:50%;background:radial-gradient(closest-side,color-mix(in srgb,var(--accent) 45%,transparent),transparent);pointer-events:none}& .d-fc>*{position:relative;z-index:1}",
        "&{padding:0}&>.ed-wrap{max-width:none;padding:0}& .d-fc{border-radius:0;grid-template-columns:1fr;text-align:center;justify-items:center;padding:clamp(3.5rem,8vw,7rem) clamp(16px,4vw,48px)}& .d-fm p{margin-left:auto;margin-right:auto}& .ed-cta-row{justify-content:center}& .d-ff{display:flex;flex-wrap:wrap;justify-content:center}& .d-ff li{border-radius:999px}",
        "& .d-fc{background:var(--accent);--fh:var(--onacc);--fp:var(--onacc);--fl:color-mix(in srgb,var(--onacc) 30%,transparent)}& .ed-btn-pri{background:var(--ink) !important;color:#fff !important;box-shadow:none}& .d-ff .ed-ic{color:var(--onacc)}",
        "& .d-fc{background:var(--mist);border:1px solid rgba(0,0,0,.08);--fh:var(--ink);--fp:var(--muted);--fl:rgba(0,0,0,.12)}& .d-ff li{background:#fff}",
        "& .d-fc{background:#fff;border:2px solid var(--ink);--fh:var(--ink);--fp:var(--muted);--fl:var(--ink);box-shadow:10px 10px 0 var(--accent)}",
        "&{padding:0}&>.ed-wrap{max-width:none;padding:0}& .d-fc{border-radius:0;background:var(--accent);--fh:var(--onacc);--fp:var(--onacc);--fl:color-mix(in srgb,var(--onacc) 30%,transparent);padding:clamp(3rem,7vw,6rem) max(clamp(16px,4vw,48px),calc(50vw - 542px))}& .ed-btn-pri{background:var(--ink) !important;color:#fff !important;box-shadow:none}& .d-ff .ed-ic{color:var(--onacc)}",
        "& .d-fc{grid-template-columns:1fr;text-align:center;justify-items:center}& .d-fm p{margin-left:auto;margin-right:auto}& .ed-cta-row{justify-content:center}& .d-ff{grid-template-columns:repeat(auto-fit,minmax(200px,1fr));width:100%;border-top:1px solid var(--fl);padding-top:1.6rem}& .d-ff li{border:0;justify-content:center}",
        "& .d-fc{padding:0;gap:0;overflow:hidden;align-items:stretch}& .d-fm{padding:clamp(2rem,5vw,3.5rem)}& .d-ff{background:var(--accent);padding:clamp(2rem,5vw,3.5rem);align-content:center}& .d-ff li{border:0;border-bottom:1px solid color-mix(in srgb,var(--onacc) 25%,transparent);border-radius:0;color:var(--onacc);padding:.9rem 0;font-weight:600}& .d-ff .ed-ic{color:var(--onacc)}",
        "& .d-fc{background:none;color:var(--text);--fh:var(--ink);--fp:var(--muted);--fl:rgba(0,0,0,.14);border-radius:0;border-top:3px solid var(--ink);padding:clamp(2rem,5vw,3.5rem) 0 0}& .ed-h2{font-size:clamp(2.2rem,5.5vw,4.2rem)}& .d-ff li{border:0;border-bottom:1px solid var(--fl);border-radius:0;padding:.8rem 0}",
        "& .d-fc{background:linear-gradient(135deg,var(--ink),var(--ink2) 60%,color-mix(in srgb,var(--glow) 45%,var(--ink2)));border-radius:clamp(24px,5vw,56px)}& .d-ff li{background:rgba(255,255,255,.08);border-radius:999px}",
        "&{padding:0;background:var(--mist)}& .d-fc{background:none;border-radius:0;--fh:var(--ink);--fp:var(--muted);padding:clamp(3rem,7vw,6rem) 0}& .d-ff{background:var(--ink);border-radius:var(--rc);padding:1.5rem}& .d-ff li{color:#fff;border-color:rgba(255,255,255,.16)}",
        "&{padding:0}&>.ed-wrap{max-width:none;padding:0}& .d-fc{border-radius:0;grid-template-columns:1fr;padding:clamp(3rem,7vw,6rem) max(clamp(16px,4vw,48px),calc(50vw - 542px))}& .d-ff{grid-template-columns:repeat(auto-fit,minmax(220px,1fr));gap:1.5rem;border-top:1px solid var(--fl);padding-top:1.6rem;margin-top:.5rem}& .d-ff li{border:0;padding:0;align-items:flex-start}",
    ],
    "foot": [
        "",
        "& .ed-foot-grid{grid-template-columns:1fr;text-align:center;justify-items:center;gap:1.4rem}& .ed-brand{justify-content:center;font-size:1.4rem}& p{margin-left:auto;margin-right:auto}& h4{display:none}& ul{display:flex;flex-wrap:wrap;justify-content:center;gap:.3rem 1.6rem}& .ed-copy{justify-content:center}",
        "&{background:var(--mist);color:var(--muted);border-top:1px solid rgba(0,0,0,.08)}& .ed-brand,& h4{color:var(--ink)}& a:hover{color:var(--ink)}& .ed-copy{border-color:rgba(0,0,0,.12)}",
        "& .ed-foot-grid{grid-template-columns:1fr 1fr}& .ed-foot-grid>div:first-child{grid-column:1/-1;border-bottom:1px solid rgba(255,255,255,.14);padding-bottom:1.5rem}& .ed-brand{font-size:clamp(2.2rem,7vw,5rem);line-height:1;letter-spacing:-.03em}@media(max-width:760px){& .ed-foot-grid{grid-template-columns:1fr}}",
        "& .ed-foot-grid{grid-template-columns:1fr 1fr}& .ed-foot-grid>div:nth-child(2){grid-column:1/-1;grid-row:1;border-bottom:1px solid rgba(255,255,255,.14);padding-bottom:1.2rem}& .ed-foot-grid>div:nth-child(2) h4{display:none}& .ed-foot-grid>div:nth-child(2) ul{display:flex;flex-wrap:wrap;gap:.4rem 2rem;font-weight:600;color:#fff}@media(max-width:760px){& .ed-foot-grid{grid-template-columns:1fr}}",
        "&{background:var(--ink2);border-top:6px solid var(--accent)}& h4{color:var(--accent)}",
        "&{background:#fff;color:var(--muted);border-top:1px solid rgba(0,0,0,.1);padding-top:2rem}& .ed-brand{color:var(--ink)}& p,& h4{display:none}& ul{display:flex;flex-wrap:wrap;gap:.3rem 1.4rem}& a:hover{color:var(--ink)}& .ed-copy{border-color:rgba(0,0,0,.1)}@media(min-width:761px){& .ed-foot-grid{grid-template-columns:auto 1fr auto;align-items:center}& ul{justify-content:center}}",
        "@media(min-width:761px){& .ed-foot-grid{grid-template-columns:1fr 1fr 1.4fr}& .ed-foot-grid>div:first-child{order:3;text-align:right}& .ed-foot-grid>div:first-child .ed-brand{justify-content:flex-end;font-size:1.5rem}& .ed-foot-grid>div:first-child p{margin-left:auto}}",
        "&{background:var(--mist);padding-top:2rem;border:0}&>.ed-wrap{background:var(--ink);border-radius:calc(var(--rc) + 8px);padding:clamp(1.6rem,4vw,3rem);max-width:1132px;width:calc(100% - 2*clamp(16px,4vw,48px))}",
        "&{background:var(--accent);color:var(--onacc);border:0}& .ed-brand,& h4{color:var(--onacc)}& a:hover{color:var(--onacc);text-decoration:underline}& .ed-copy{border-color:color-mix(in srgb,var(--onacc) 25%,transparent);opacity:.9}",
        "& ul{text-transform:uppercase;letter-spacing:.08em;font-size:.8rem}@media(min-width:761px){& .ed-foot-grid{gap:0}& .ed-foot-grid>div{padding:0 2rem}& .ed-foot-grid>div:first-child{padding-left:0}& .ed-foot-grid>div+div{border-left:1px solid rgba(255,255,255,.14)}}",
        "& .ed-foot-grid{grid-template-columns:1.2fr 1fr}& .ed-foot-grid>div:last-child{grid-column:1/-1;border-top:1px solid rgba(255,255,255,.14);padding-top:1.2rem}& .ed-foot-grid>div:last-child h4{display:none}& .ed-foot-grid>div:last-child ul{display:flex;flex-wrap:wrap;gap:.4rem 2rem}@media(max-width:760px){& .ed-foot-grid{grid-template-columns:1fr}}",
    ],
    "ph": [
        "",
        "&{text-align:center}& .ed-h1,& .d-phl{margin-left:auto;margin-right:auto}",
        "&{--pb:#fff;border-bottom:1px solid rgba(0,0,0,.12)}& .ed-h1{font-size:clamp(2.6rem,7vw,5.6rem);max-width:none}",
        "& .ed-h1::after{content:\"\";display:block;width:90px;height:6px;background:var(--accent);margin-top:1.4rem}",
        "@media(min-width:861px){&>.ed-wrap{display:grid;grid-template-columns:1.1fr .9fr;gap:0 3rem;align-items:end}& .d-crumb,& .ed-eyebrow{grid-column:1/-1;justify-self:start}& .d-phl{margin:0}}",
        "&{--pb:var(--accent);--pc:var(--onacc)}& .ed-eyebrow{color:var(--onacc)}& .ed-eyebrow::before{background:var(--onacc)}",
        "&>.ed-wrap>*{margin-left:clamp(1.2rem,3vw,2.5rem)}&>.ed-wrap{position:relative}&>.ed-wrap::before{content:\"\";position:absolute;left:clamp(16px,4vw,48px);top:0;bottom:0;width:6px;background:var(--accent)}",
        "&{position:relative;overflow:hidden}& .ed-motif{inset:auto;right:-40px;top:50%;transform:translateY(-50%);width:min(40vw,340px);height:auto;opacity:.55}&>.ed-wrap{position:relative}@media(max-width:760px){& .ed-motif{display:none}}",
        "&{--pb:#fff;padding:clamp(1rem,3vw,2rem) 0}&>.ed-wrap{background:var(--mist);border-radius:calc(var(--rc) + 8px);padding:clamp(2rem,5vw,4rem);max-width:1132px;width:calc(100% - 2*clamp(16px,4vw,48px))}",
        "&{--pb:#fff;padding-bottom:1rem}& .ed-h1{border-bottom:3px solid var(--ink);padding-bottom:1.5rem;max-width:none}",
        "&{text-align:center}& .ed-h1,& .d-phl{margin-left:auto;margin-right:auto}& .ed-eyebrow{border:1px solid rgba(255,255,255,.3);border-radius:999px;padding:.4rem 1rem}& .ed-eyebrow::before{display:none}",
        "&{position:relative;overflow:hidden;padding-top:clamp(5rem,12vw,9rem)}&::before{content:\"\";position:absolute;right:-10%;top:-50%;width:60vw;height:60vw;max-width:700px;max-height:700px;border-radius:50%;background:radial-gradient(closest-side,color-mix(in srgb,var(--glow) 40%,transparent),transparent)}&>.ed-wrap{position:relative}",
    ],
}
PH_TONE = "dlwdlaldwwdd"   # d ink · l mist · w white · a accent
SPLIT = {("gains", 5), ("faq", 1)}
ROWS_COMPARE = {1, 5, 9}

# hero: (name, structure, visual, forced tone, css)
HEROES = [
    ("Split with motif", "A", "motif", None, ""),
    ("Mirrored photo", "A", "photo", None, "@media(min-width:901px){& .ed-hero-grid{grid-template-columns:.9fr 1.1fr}& .ed-hero-copy{order:2}}"),
    ("Banner headline", "C", None, None, "& .ed-h1{font-size:clamp(2.5rem,7vw,5.6rem);max-width:17ch}"),
    ("Centered", "B", None, None, ""),
    ("Photo backdrop, left", "D", "photo", "d", ""),
    ("Proof card", "E", None, None, ""),
    ("Wide image band", "F", "photo", None, "& .ed-h1{max-width:20ch}"),
    ("Framed panel", "A", "motif", "d", "&{padding:0 clamp(12px,2vw,24px) clamp(1.5rem,4vw,3rem)}&>.ed-wrap{background:var(--ink2);border:1px solid rgba(255,255,255,.14);border-radius:clamp(20px,4vw,40px);max-width:1280px}"),
    ("Arch photo", "A", "photo", "l", "& .ed-visual-photo{border-radius:999px 999px var(--rc) var(--rc);aspect-ratio:3/4}& .ed-visual{max-width:440px;aspect-ratio:auto}"),
    ("Photo backdrop, centered", "D", "photo", "d", "& .h-in{max-width:860px;margin:0 auto;text-align:center}& .ed-cta-row,& .ed-assure{justify-content:center}& .ed-hero-sub{margin-left:auto;margin-right:auto}& .h-bg::after{background:color-mix(in srgb,var(--ink) 78%,transparent)}"),
    ("Numbers sidebar", "I", None, None, ""),
    ("Centered over motif", "B", "bgmotif", None, "&{position:relative}& .ed-motif{inset:auto;left:50%;top:50%;width:min(90vw,640px);height:auto;transform:translate(-50%,-50%);opacity:.14;pointer-events:none}& .ed-hero-grid{position:relative}"),
    ("Circle portrait", "A", "photo", None, "& .ed-visual-photo{border-radius:50%;aspect-ratio:1}& .ed-visual{max-width:440px}& .ed-visual::before{content:\"\";position:absolute;inset:-18px;border-radius:50%;border:2px dashed var(--accent)}"),
    ("Reversed banner", "C", None, None, "& .h-ban{display:flex;flex-direction:column}& .h-row{order:-1;margin:0 0 2.2rem;padding:0 0 2rem;border-top:0;border-bottom:1px solid rgba(127,127,127,.32)}& .ed-pill{order:-2;align-self:flex-start}& .ed-h1{font-size:clamp(2.6rem,8vw,6.4rem);line-height:.98}"),
    ("Offset frame photo", "A", "photo", None, "& .ed-visual{aspect-ratio:auto}& .ed-visual::before{content:\"\";position:absolute;inset:1.4rem -1.4rem -1.4rem 1.4rem;border:3px solid var(--accent);border-radius:28px}& .ed-visual-photo{position:relative;box-shadow:none}& .ed-assure{flex-direction:column;gap:.6rem}@media(max-width:900px){& .ed-visual{margin-right:1.4rem}}"),
    ("Proof card, mirrored", "E", None, "l", "@media(min-width:901px){& .ed-hero-grid{grid-template-columns:.8fr 1.2fr}& .ed-hero-copy{order:2}}& .h-proof{background:var(--ink);color:#fff;border:0}"),
    ("Centered with image band", "F", "photo", None, "& .h-ban{text-align:center;padding-bottom:2rem}& .ed-h1{margin:0 auto;max-width:18ch}& .h-row{grid-template-columns:1fr;justify-items:center;border-top:0;padding-top:0;margin-top:1.4rem}& .h-row .ed-hero-sub{margin:0 auto}& .ed-cta-row{justify-content:center}& .h-row .ed-assure{flex-direction:row;flex-wrap:wrap;justify-content:center}& .h-wide{border-radius:clamp(20px,4vw,40px);aspect-ratio:2.4/1}"),
    ("Glass card on photo", "D", "photo", "d", "& .h-in{margin-top:clamp(6rem,16vw,12rem);margin-bottom:clamp(2rem,5vw,3.5rem);padding:clamp(1.5rem,4vw,2.8rem);background:color-mix(in srgb,var(--ink) 72%,transparent);backdrop-filter:blur(14px);border:1px solid rgba(255,255,255,.16);border-radius:var(--rc);max-width:640px}& .ed-h1{font-size:clamp(2rem,4.4vw,3.4rem)}& .h-bg::after{background:linear-gradient(180deg,transparent 30%,color-mix(in srgb,var(--ink) 75%,transparent))}"),
    ("Two-tone diagonal", "A", "motif", "d", "&::before{display:none}& .ed-plate{background:var(--ink);transform:rotate(-4deg);border-color:rgba(255,255,255,.2)}@media(min-width:901px){&{background:linear-gradient(100deg,var(--ink) 0 58%,var(--accent) 58%)}}"),
    ("Framed with corner marks", "B", None, None, "& .ed-hero-grid{margin:clamp(1.5rem,4vw,3rem) 0;padding:clamp(2.5rem,7vw,5.5rem) clamp(1rem,4vw,3rem);border:1px solid rgba(127,127,127,.4);position:relative}& .ed-hero-grid::before,& .ed-hero-grid::after{content:\"\";position:absolute;width:26px;height:26px;border:3px solid var(--accent)}& .ed-hero-grid::before{left:-2px;top:-2px;border-right:0;border-bottom:0}& .ed-hero-grid::after{right:-2px;bottom:-2px;border-left:0;border-top:0}"),
    ("Edge-to-edge photo", "A", "photo", None, "@media(min-width:901px){&>.ed-wrap{max-width:none;padding-right:0;padding-left:max(clamp(16px,4vw,48px),calc(50vw - 542px))}& .ed-hero-grid{padding:0;align-items:stretch;grid-template-columns:1fr 1fr}& .ed-hero-copy{padding:clamp(3rem,7vw,6rem) 0;align-self:center}& .ed-visual{max-width:none;aspect-ratio:auto;height:100%}& .ed-visual-photo{border-radius:0;aspect-ratio:auto;height:100%;max-height:none;min-height:520px}& .ed-chip.c1{left:-2rem}& .ed-chip.c2{right:auto;left:-2rem;top:12%}& .ed-stats{margin:0 clamp(16px,4vw,48px) 2.5rem 0}}"),
    ("Numbers first", "C2", None, None, "& .ed-stats{margin:clamp(2rem,5vw,3.5rem) 0 0;background:none;border:0;border-bottom:1px solid rgba(127,127,127,.32);border-radius:0;gap:1.5rem}& .ed-stat{background:none;padding:0 0 1.4rem}& .ed-stat b{font-size:clamp(2.2rem,5vw,4rem)}& .h-ban{padding-top:clamp(1.8rem,4vw,3rem)}"),
    ("Numbers rail, right", "I", None, None, "@media(min-width:861px){& .h-side{grid-template-columns:1fr 240px}& .h-stats{order:2;border-right:0;border-left:1px solid rgba(127,127,127,.3);padding:0 0 0 1.8rem}}& .h-st>div+div{border-top:1px solid rgba(127,127,127,.3);padding-top:1.2rem}"),
    ("Stacked with photo", "B2", "photo", None, "& .h-wide{aspect-ratio:2.6/1;border-radius:var(--rc) var(--rc) 0 0;margin-bottom:0}& .ed-hero-grid{padding-bottom:clamp(2rem,4vw,3rem)}"),
    ("Newspaper masthead", "B", None, "l", "& .ed-hero-grid{padding-top:clamp(1.5rem,4vw,3rem)}& .ed-hero-copy{max-width:none;width:100%}& .ed-pill{background:none;border:0;border-top:3px double currentColor;border-bottom:1px solid currentColor;border-radius:0;display:flex;justify-content:center;padding:.7rem 0;letter-spacing:.2em}& .ed-pill i{display:none}& .ed-h1{font-size:clamp(2.6rem,7.5vw,6rem);margin:1.5rem auto 0;max-width:16ch}& .ed-hero-sub{margin:1.5rem auto 0;max-width:70ch;border-top:1px solid currentColor;padding-top:1.5rem}"),
]

_UTIL = "& .hd-util{display:block}& .ed-brand-line{display:none}"
# header: (name, desktop-only css, all-sizes css)
HEADERS = [
    ("Classic bar", "", ""),
    ("Nav on second line", "& .ed-top{flex-wrap:wrap;row-gap:.9rem}& .ed-nav{order:3;flex-basis:100%;justify-content:center;gap:2.4rem;border-top:1px solid rgba(127,127,127,.28);padding-top:.8rem}", ""),
    ("Pill nav", "& .ed-nav{background:rgba(127,127,127,.16);border-radius:999px;padding:.5rem 1.5rem;gap:1.4rem;font-size:.9rem}& .ed-top{padding:1.2rem 0}", ""),
    ("Centered masthead", "& .ed-top{flex-wrap:wrap;row-gap:.9rem;padding-top:1.4rem}& .ed-brand{flex-basis:100%;justify-content:center;text-align:center;font-size:1.35rem;padding-bottom:1rem;border-bottom:1px solid rgba(127,127,127,.28)}& .ed-nav{font-size:.78rem;letter-spacing:.12em;text-transform:uppercase;gap:2rem}", ""),
    ("Utility bar", "", _UTIL),
    ("Nav beside brand", "& .ed-nav{margin-right:auto;margin-left:1.5rem}& .ed-top>.ed-btn{background:transparent !important;color:inherit !important;border:1.5px solid currentColor;box-shadow:none}", ""),
    ("Floating card", "&{padding-top:1rem}& .ed-top{background:rgba(127,127,127,.14);border:1px solid rgba(127,127,127,.25);border-radius:var(--rc);padding:.8rem 1.2rem}", ""),
    ("Heavy underline", "& .ed-top{border-bottom:3px solid currentColor;padding:1.3rem 0}& .ed-nav{font-size:.78rem;letter-spacing:.14em;text-transform:uppercase}", ""),
    ("Brand in the middle", "& .ed-top{display:grid;grid-template-columns:1fr auto 1fr}& .ed-nav{order:-1;justify-self:start;gap:1.3rem}& .ed-brand{text-align:center}& .ed-top>.ed-btn{justify-self:end}", ""),
    ("Text link action", "& .ed-top>.ed-btn{background:none !important;color:inherit !important;box-shadow:none;padding:0 0 .3rem;border-bottom:2px solid var(--accent);border-radius:0}", ""),
    ("Accent strip, centered brand", "& .ed-top{flex-wrap:wrap;justify-content:center;row-gap:.6rem}& .ed-brand{flex-basis:100%;justify-content:center}& .ed-top>.ed-btn{display:none}", _UTIL + "& .hd-util{background:var(--accent);color:var(--onacc);border:0;font-weight:600}"),
    ("Wordmark with slashes", "& .ed-mark{display:none}& .ed-brand{font-size:1.5rem}& .ed-nav{gap:0}& .ed-nav a+a::before{content:\"/\";margin:0 .9rem;opacity:.4}", ""),
    ("Boxed nav", "& .ed-nav{gap:0;border:1px solid rgba(127,127,127,.4)}& .ed-nav a{padding:.55rem 1.1rem;border-bottom:0}& .ed-nav a+a{border-left:1px solid rgba(127,127,127,.4)}& .ed-nav a:hover{background:var(--accent);color:var(--onacc)}", ""),
    ("Tabs", "& .ed-top{flex-wrap:wrap;row-gap:0;padding-bottom:0}& .ed-nav{order:3;flex-basis:100%;gap:0;margin-top:.9rem;border-top:1px solid rgba(127,127,127,.28)}& .ed-nav a{padding:.9rem 0 .8rem;margin-right:2.2rem;border-bottom:3px solid transparent}& .ed-nav a:first-child{border-color:var(--accent);opacity:1}", ""),
    ("Compact dots", "& .ed-top{padding:.55rem 0}& .ed-nav{font-size:.85rem;gap:0}& .ed-nav a+a::before{content:\"·\";margin:0 .8rem;opacity:.5}& .ed-top>.ed-btn{padding:.65rem 1.1rem;font-size:.88rem}& .ed-mark{width:30px;height:30px;font-size:.8rem}", ""),
    ("Block action", "& .ed-top{padding:0;align-items:stretch}& .ed-brand,& .ed-nav{padding:1.1rem 0}& .ed-top>.ed-btn{border-radius:0;align-self:stretch;padding:0 1.8rem;box-shadow:none}", ""),
    ("Brand with divider", "& .ed-brand>span{display:flex;align-items:center;gap:.9rem}& .ed-brand-line{border-left:1px solid currentColor;padding-left:.9rem;max-width:22ch;line-height:1.3}& .ed-nav{font-variant:small-caps;letter-spacing:.06em;font-size:1rem}", ""),
    ("Capsule", "&{padding:1rem 0 .4rem}& .ed-top{border:1.5px solid rgba(127,127,127,.4);border-radius:999px;padding:.55rem .6rem .55rem 1.3rem}& .ed-mark{border-radius:50%}", ""),
    ("Numbered nav", "& .ed-nav{counter-reset:n;gap:1.8rem}& .ed-nav a{counter-increment:n}& .ed-nav a::before{content:counter(n,decimal-leading-zero);font-size:.65rem;color:var(--accent);margin-right:.35rem;vertical-align:top}", ""),
    ("Double rule", "& .ed-top{border-top:1px solid currentColor;border-bottom:1px solid currentColor;margin-top:.5rem;padding:.9rem 0;position:relative}& .ed-top::before{content:\"\";position:absolute;left:0;right:0;top:3px;border-top:1px solid currentColor}& .ed-nav{margin:0 auto}", ""),
    ("Accent pill nav with utility bar", "& .ed-nav{background:var(--accent);color:var(--onacc);border-radius:999px;padding:.5rem 1.5rem;gap:1.4rem;font-size:.9rem}& .ed-nav a:hover{border-color:var(--onacc)}", _UTIL),
    ("Stacked crest", "& .ed-top{flex-direction:column;gap:.9rem;padding:1.6rem 0 1.2rem}& .ed-brand{flex-direction:column;text-align:center;gap:.5rem}& .ed-mark{width:52px;height:52px;border-radius:50%;font-size:1.2rem}& .ed-top>.ed-btn{display:none}& .ed-nav{gap:2.2rem}", ""),
    ("Menu button", "& .ed-nav{display:none;position:absolute;right:0;top:100%;flex-direction:column;align-items:flex-start;gap:0;background:var(--ink);color:#fff;padding:.6rem 1.4rem 1rem;z-index:20;border-radius:0 0 18px 18px;min-width:240px}& .ed-nav.is-open{display:flex}& .ed-nav a{padding:.8rem 0;width:100%;border-bottom:1px solid rgba(255,255,255,.1)}& .ed-nav-toggle{display:grid;order:3}& .ed-top{position:relative}", ""),
    ("Accent baseline", "& .ed-nav{font-weight:800}& .ed-top{padding:1.2rem 0}", "&{border-bottom:5px solid var(--accent)}"),
    ("Square monogram", "& .ed-mark{width:48px;height:48px;border-radius:0;font-size:1.1rem}& .ed-brand-name{text-transform:uppercase;letter-spacing:.14em;font-size:.95rem}& .ed-nav{gap:0}& .ed-nav a+a::before{content:\"\";display:inline-block;width:5px;height:5px;border-radius:50%;background:var(--accent);margin:0 1rem;vertical-align:middle}", ""),
]

_PHOTO_SEL = ".ed-site .ed-visual-photo,.ed-site .d-por,.ed-site .d-oimg,.ed-site .h-wide"


def _photo_tags(ref) -> str:
    from .assets import _library
    return next((p["tags"] for p in _library() if ref and (p["code"] == ref or p["id"] == ref)), "")


def _x(css: str, sec: str, block: str | None = None) -> str:
    return css.replace("@BOX", _BOX).replace("§", sec).replace("&", block or sec)


def _kit_css(kit: tuple) -> str:
    _, _, _, _, hw, ls, scale, tt, _, _, head, photo = kit
    out = (f".ed-site .ed-h1,.ed-site .ed-h2{{font-weight:{hw};letter-spacing:{ls};text-transform:{tt}}}"
           f".ed-site .ed-h1{{font-size:calc(clamp(2.3rem,5.4vw,4.4rem)*{scale})}}.ed-site .ed-h2{{font-size:calc(clamp(1.9rem,4vw,3rem)*{scale})}}\n")
    if photo:
        out += photo.replace("P img", ",".join(s + " img" for s in _PHOTO_SEL.split(","))).replace("P{", _PHOTO_SEL + "{") + "\n"
    return out + HEAD_CSS[head] + "\n"


# --------------------------------------------------------------------------- HTML
def _head(sec: dict) -> str:
    top = (f'<p class="ed-eyebrow">{_t(sec["eyebrow"])}</p>' if sec.get("eyebrow") else "") + (f'<h2 class="ed-h2">{_t(sec["headline"])}</h2>' if sec.get("headline") else "")
    lede = sec.get("lede") or sec.get("text")
    if not top and not lede:
        return ""
    return f'<div class="ed-sec-head">{f"<div>{top}</div>" if top else ""}{f"""<p class="ed-lede">{_t(lede)}</p>""" if lede else ""}</div>'


def _cards(items: list, k: int) -> str:
    return f'<div class="d-cards c{k}">' + "".join(
        f'<article class="d-card"><span class="d-n">{i + 1:02d}</span><span class="d-ci">{_icon("tick")}</span><div><h3>{_t(c.get("title"))}</h3><p>{_t(c.get("text"))}</p></div></article>'
        for i, c in enumerate(items)) + "</div>"


def _inc(items: list) -> str:
    return ('<ul class="d-inc">' + "".join(f"<li>{_icon('tick')}<span>{_t(x)}</span></li>" for x in items) + "</ul>") if items else ""


def _body(kind: str, sec: dict, spec: dict, k: int) -> str | None:
    """Inner block of one section, or None when the participant gave nothing to show."""
    cta, brand = spec.get("cta") or {}, spec.get("brand") or {}
    items = _items(sec.get("items"))
    if kind == "compare":
        b, a = sec.get("before") or {}, sec.get("after") or {}
        bi, ai = _items(b.get("items")), _items(a.get("items"))
        if not bi and not ai:
            return None
        bt, at = _t(b.get("title") or "Today"), _t(a.get("title") or "After we work together")
        if k in ROWS_COMPARE:
            rows = "".join(f'<div class="d-row"><div class="b">{_icon("x")}<span>{_t(bi[i]) if i < len(bi) else ""}</span></div><div class="a">{_icon("tick")}<span>{_t(ai[i]) if i < len(ai) else ""}</span></div></div>' for i in range(max(len(bi), len(ai))))
            return f'<div class="d-cmpr d-b"><div class="d-hd"><span>{bt}</span><span>{at}</span></div>{rows}</div>'
        col = lambda cls, icon, title, xs: f'<div class="d-col {cls}"><h3>{_icon(icon)}{title}</h3><ul>' + "".join(f"<li>{_icon(icon)}<span>{_t(x)}</span></li>" for x in xs) + "</ul></div>"
        return f'<div class="d-cmp d-b">{col("b", "x", bt, bi)}{col("a", "tick", at, ai)}</div>'
    if kind in ("for", "principles", "dark"):
        stats = _items(sec.get("stats")) if kind == "dark" else []
        stats_html = (f'<div class="d-stats{" top" if k % 2 else ""}">' + "".join(f'<div><b>{_t(s.get("n"))}</b><span>{_t(s.get("label"))}</span></div>' for s in stats) + "</div>") if stats else ""
        nf = _items(sec.get("not_for")) if kind == "for" else []
        nf_html = ('<div class="ed-notfor"><b>Not for:</b>' + "".join(f"<span>{_icon('x')} {_t(x)}</span>" for x in nf) + "</div>") if nf else ""
        if not items and not stats and not sec.get("headline"):
            return None
        grid = _cards(items, k) if items else ""
        return (stats_html + grid if k % 2 else grid + stats_html) + nf_html
    if kind == "steps":
        if not items:
            return None
        rows = []
        for i, s in enumerate(items):
            img = _photo_url(s.get("photo"), 600)
            img_html = f'<img src="{E(img)}" alt="{E(_photo_alt(s.get("photo")))}" loading="lazy">' if img else ""
            rows.append(f'<article class="d-step"><span class="d-sn">{E(s.get("num") or f"{i + 1:02d}")}</span><div><h3>{_t(s.get("title"))}</h3><p>{_t(s.get("text"))}</p>{img_html}</div></article>')
        return f'<div class="d-steps d-b">{"".join(rows)}</div>'
    if kind == "gains":
        return ('<ul class="d-gains d-b">' + "".join(f"<li>{_icon('tick')}<span>{_t(x)}</span></li>" for x in items) + "</ul>") if items else None
    if kind == "testimonials":
        if not items:
            return None
        qs = []
        for t in items:
            name = str(t.get("name") or "Client")
            ini = "".join(w[0] for w in name.split()[:2]).upper()
            qs.append(f'<article class="d-q">{_icon("quote")}<p>{_t(t.get("quote"))}</p><footer><div class="ed-av">{E(ini)}</div><div><b>{E(name)}</b><small>{E(t.get("role") or "")}</small></div></footer></article>')
        return f'<div class="d-quotes d-b">{"".join(qs)}</div>'
    if kind == "story":
        paras = "".join(f"<p>{_t(p)}</p>" for p in _items(sec.get("paragraphs")))
        creds = _items(sec.get("credentials"))
        if not paras and not creds:
            return None
        photo = _photo_url(sec.get("photo") or brand.get("photo_url"), 900)
        ini = "".join(w[0] for w in str(brand.get("name") or "C").split()[:2]).upper()
        portrait = f'<img src="{E(photo)}" alt="{E(brand.get("name") or "")}">' if photo else f'<div class="ed-seal">{E(ini)}</div>'
        creds_html = ('<ul class="d-creds">' + "".join(f"<li>{_icon('tick')}<span>{_t(c)}</span></li>" for c in creds) + "</ul>") if creds else ""
        return f'<div class="d-story d-b"><div class="d-por">{portrait}</div><div class="d-txt">{paras}{creds_html}</div></div>'
    if kind == "offers":
        if not items:
            return None
        rows = []
        for o in items:
            img = _photo_url(o.get("photo"), 900)
            tags = "".join(f'<span class="ed-tag">{_t(x)}</span>' for x in [o.get("format"), o.get("duration")] if x) + (f'<span class="ed-tag price">{_t(o["price"])}</span>' if o.get("price") else "")
            rows.append(f'<article class="d-offer"><div class="d-oimg">{f"""<img src="{E(img)}" alt="{E(_photo_alt(o.get("photo")))}" loading="lazy">""" if img else ""}</div><div class="d-ob"><div class="d-oh">'
                        + (f'<p class="ed-eyebrow">{_t(o["for"])}</p>' if o.get("for") else "") + f'<h3>{_t(o.get("name"))}</h3><div class="ed-offer-meta">{tags}</div></div>'
                        f'<div class="d-od"><p>{_t(o.get("text"))}</p>{_inc(_items(o.get("includes")))}<div class="ed-cta-row">{_btn(o.get("cta_label") or cta.get("label") or "Book a call", cta.get("url") or "#")}</div></div></div></article>')
        return f'<div class="d-offers d-b">{"".join(rows)}</div>'
    if kind == "pricing":
        plans = _items(sec.get("plans"))
        if not plans:
            return None
        out = ""
        for p in plans:
            period = f'<small> {_t(p["period"])}</small>' if p.get("period") else ""
            out += (f'<article class="d-plan{" featured" if p.get("featured") else ""}"><h3>{_t(p.get("name"))}</h3><div class="d-price">{_t(p.get("price"))}{period}</div>'
                    f'<p class="d-pt">{_t(p.get("text"))}</p>{_inc(_items(p.get("includes")))}{_btn(p.get("cta_label") or cta.get("label") or "Book a call", cta.get("url") or "#")}</article>')
        return f'<div class="d-plans d-b">{out}</div>' + (f'<p class="ed-note">{_t(sec["note"])}</p>' if sec.get("note") else "")
    if kind == "contact":
        rows = "".join(f'<a class="d-cr" href="{E(r.get("url") or "#")}"{" target=_blank rel=noopener" if str(r.get("url", "")).startswith("http") else ""}>{_icon(r.get("icon") or "arrow")}<div><small>{_t(r.get("label"))}</small><b>{_t(r.get("value"))}</b></div></a>' for r in _items(sec.get("rows")))
        steps = _items(sec.get("steps"))
        steps_html = ('<div class="d-csteps">' + "".join(f'<article><span>{i + 1:02d}</span><div><h3>{_t(s.get("title"))}</h3><p>{_t(s.get("text"))}</p></div></article>' for i, s in enumerate(steps)) + "</div>") if steps else ""
        return f'<div class="d-contact d-b"><div class="d-rows">{rows}</div>{steps_html}</div><!-- Employz.ai FORM: add a native Employz.ai Form element directly below this code block -->'
    if kind == "faq":
        return ('<div class="d-faq d-b">' + "".join(f'<details><summary>{_t(q.get("q"))}{_icon("plus")}</summary><p>{_t(q.get("a"))}</p></details>' for q in items) + "</div>") if items else None
    return None


def _section(kind: str, sec: dict, spec: dict, t: dict, tone: str, used: set) -> str:
    k = t[kind]
    body = _body(kind, sec, spec, k)
    if body is None:
        return ""
    used.add((kind, k))
    head = _head(sec)
    inner = f'<div class="d-split">{head}<div>{body}</div></div>' if (kind, k) in SPLIT and head else head + body
    return f'<section class="ed-sec{tone} d-{kind}-{k}"><div class="ed-wrap">{inner}</div></section>'


def _cta(sec: dict, spec: dict, t: dict, used: set) -> str:
    cta = spec.get("cta") or {}
    facts = _items(sec.get("facts"))
    facts_html = ('<ul class="d-ff">' + "".join(f"<li>{_icon('tick')}<span>{_t(f)}</span></li>" for f in facts) + "</ul>") if facts else ""
    used.add(("cta", t["cta"]))
    return (f'<section class="d-cta d-cta-{t["cta"]}"><div class="ed-wrap"><div class="d-fc"><div class="d-fm"><h2 class="ed-h2">{_t(sec.get("headline"))}</h2>'
            + (f'<p>{_t(sec["text"])}</p>' if sec.get("text") else "")
            + f'<div class="ed-cta-row">{_btn(sec.get("cta_label") or cta.get("label") or "Book a call", cta.get("url") or "#")}</div></div>{facts_html}</div></div></section>')


def _hero(sec: dict, spec: dict, v: dict, t: dict) -> str:
    cta, brand = spec.get("cta") or {}, spec.get("brand") or {}
    _, struct, vis, _, _ = HEROES[t["hero"]]
    photo = _photo_url(sec.get("photo") or brand.get("photo_url"), 1200)
    if struct in ("D", "F", "B2") and photo and (photo == brand.get("photo_url") or "portrait" in _photo_tags(sec.get("photo"))):
        photo = None  # wide bands and backdrops need a scene; a portrait would be cropped to a chin
    if vis == "photo" and not photo:  # niche photo from the library; never a stand-in portrait that could pass for the consultant
        from .assets import _library
        from .render import FAMILIES
        tags = set(FAMILIES[v["family"]]["tags"].split(",")) - {"portrait"}
        scenes = [p for p in _library() if "portrait" not in p["tags"]]
        pool = [p for p in scenes if tags & set(p["tags"].split(","))] or scenes
        photo = _photo_url(pool[v.get("seed", 0) % len(pool)]["code"], 1200) if pool else _fallback_photo(v)
    if vis == "motif" and photo and brand.get("photo_url"):
        vis = "photo"  # the participant's own photo always gets used
    pill = f'<p class="ed-pill"><i></i>{_t(sec["eyebrow"])}</p>' if sec.get("eyebrow") else ""
    own = _photo_url(brand.get("photo_url"), 1200) if brand.get("photo_url") else None
    if own and not (struct == "A" and vis == "photo" and photo == own):  # this opening has no portrait slot: the member's photo sits above the headline
        centred = "justify-content:center;" if struct in ("B", "B2") or t["hero"] in (11, 18) else ""
        pill = (f'<div class="ed-me" style="display:flex;align-items:center;gap:.8rem;margin:0 0 1.2rem;text-align:left;{centred}">'
                f'<img src="{E(own)}" alt="{E(brand.get("name") or "")}" style="width:72px;height:72px;border-radius:50%;object-fit:cover;border:3px solid var(--accent);flex:none">'
                f'<span style="line-height:1.3"><b style="display:block">{E(brand.get("name") or "")}</b>'
                f'<small style="opacity:.75">{E(brand.get("tagline") or "")}</small></span></div>') + pill
    h1 = f'<h1 class="ed-h1">{_t(sec.get("headline"))}</h1>'
    sub = f'<p class="ed-hero-sub">{_t(sec["sub"])}</p>' if sec.get("sub") else ""
    btns = ('<div class="ed-cta-row">' + _btn(cta.get("label") or "Book a call", cta.get("url") or "#")
            + (_btn(cta["secondary_label"], cta.get("secondary_url") or "#", "ghost") if cta.get("secondary_label") else "") + "</div>")
    assure = ('<ul class="ed-assure">' + "".join(f"<li>{_icon('tick')}{_t(a)}</li>" for a in _items(sec.get("assure"))) + "</ul>") if sec.get("assure") else ""
    stats = _items(sec.get("stats"))
    strip = ('<div class="ed-stats">' + "".join(f'<div class="ed-stat"><b>{_t(s.get("n"))}</b><span>{_t(s.get("label"))}</span></div>' for s in stats) + "</div>") if stats else ""
    rail = ('<div class="h-st">' + "".join(f'<div><b>{_t(s.get("n"))}</b><span>{_t(s.get("label"))}</span></div>' for s in stats) + "</div>") if stats else ""
    alt = E(sec.get("photo_alt") or _photo_alt(sec.get("photo")) or brand.get("name", ""))
    cls = f'ed-hero h-{t["hero"] + 1}'
    if struct == "A":
        if vis == "photo":
            chips = "".join(f'<div class="ed-chip c{i + 1}"><b>{_t(s.get("n"))}</b>{_t(s.get("label"))}</div>' for i, s in enumerate(stats[:2]))
            visual = f'<div class="ed-visual"><div class="ed-visual-photo"><img src="{E(photo)}" alt="{alt}"></div>{chips}</div>'
            strip = "" if len(stats) <= 2 else strip
        else:
            visual = f'<div class="ed-visual"><div class="ed-plate"></div>{_motif(v["motif"])}</div>'
        inner = f'<div class="ed-hero-grid"><div class="ed-hero-copy">{pill}{h1}{sub}{btns}{assure}</div>{visual}</div>{strip}'
    elif struct in ("B", "B2"):
        cls += " ed-hero-centered"
        wide = f'<div class="h-wide"><img src="{E(photo)}" alt="{alt}"></div>' if struct == "B2" else ""
        inner = (_motif(v["motif"]) if vis == "bgmotif" else "") + f'<div class="ed-hero-grid"><div class="ed-hero-copy">{pill}{h1}{sub}{btns}{assure}{strip}</div></div>{wide}'
    elif struct in ("C", "C2"):
        inner = (strip if struct == "C2" else "") + f'<div class="h-ban">{pill}{h1}<div class="h-row"><div>{sub}{btns}</div>{assure}</div></div>' + ("" if struct == "C2" else strip)
    elif struct == "D":
        inner = f'<div class="h-in">{pill}{h1}{sub}{btns}{assure}</div>{strip}'
        return f'<section class="{cls}"><div class="h-bg" style="background-image:url(\'{E(photo)}\')" role="img" aria-label="{alt}"></div><div class="ed-wrap">{inner}</div></section>'
    elif struct == "E":
        proof = f'<aside class="h-proof">{rail}{assure}</aside>' if rail or assure else ""
        inner = f'<div class="ed-hero-grid"><div class="ed-hero-copy">{pill}{h1}{sub}{btns}</div>{proof}</div>'
    elif struct == "F":
        inner = f'<div class="h-ban">{pill}{h1}<div class="h-row"><div>{sub}{btns}</div>{assure}</div></div><div class="h-wide"><img src="{E(photo)}" alt="{alt}"></div>{strip}'
    else:  # I
        inner = f'<div class="h-side">{f"""<div class="h-stats">{rail}</div>""" if rail else ""}<div class="ed-hero-copy">{pill}{h1}{sub}{btns}{assure}</div></div>'
    return f'<section class="{cls}"><div class="ed-wrap">{inner}</div></section>'


def _pagehead(sec: dict, spec: dict, v: dict, t: dict) -> str:
    k = t["ph"]
    home = (spec.get("nav") or [{}])[0].get("path") or "/home"
    page = spec.get("page_label") or str(spec.get("page") or "").replace("-", " ").title()
    lede = sec.get("lede") or sec.get("text")
    return (f'<section class="d-ph d-ph-{k}{" ph-d" if PH_TONE[k] == "d" else ""}">{_motif(v["motif"]) if k == 7 else ""}<div class="ed-wrap">'
            f'<p class="d-crumb"><a href="{E(home)}">Home</a> / {E(page)}</p>' + (f'<p class="ed-eyebrow">{_t(sec["eyebrow"])}</p>' if sec.get("eyebrow") else "")
            + f'<h1 class="ed-h1">{_t(sec.get("headline"))}</h1>' + (f'<p class="d-phl">{_t(lede)}</p>' if lede else "") + "</div></section>")


def _header(spec: dict, t: dict) -> str:
    brand, cta = spec.get("brand") or {}, spec.get("cta") or {}
    contact = (spec.get("footer") or {}).get("contact") or {}
    name = str(brand.get("name") or "Consultant")
    logo = f'<img src="{E(brand["logo_url"])}" alt="{E(name)}">' if brand.get("logo_url") else f'<span class="ed-mark">{E("".join(w[0] for w in name.split()[:2]).upper())}</span>'
    nav = nav_html(spec)
    line = f'<span class="ed-brand-line">{_t(brand["tagline"])}</span>' if brand.get("tagline") else ""
    home = (spec.get("nav") or [{}])[0].get("path") or "/home"
    util = f'<div class="hd-util"><div class="ed-wrap"><span>{_t(brand.get("tagline") or "")}</span><span>{E(str(contact.get("email") or contact.get("whatsapp") or contact.get("location") or ""))}</span></div></div>'
    return (f'<header class="ed-head hd-{t["head"] + 1}">{util}<div class="ed-wrap"><div class="ed-top"><a class="ed-brand" href="{E(home)}">{logo}<span><span class="ed-brand-name">{E(name)}</span>{line}</span></a>'
            f'<button class="ed-nav-toggle" aria-expanded="false" aria-label="Menu">{_icon("menu")}</button><nav class="ed-nav">{nav}</nav>{_btn(cta.get("label") or "Book a call", cta.get("url") or "#")}</div></div></header>')


def _reorder(sections: list, flow: int) -> list:
    if len(sections) < 4:
        return sections
    mid, tail = list(sections[1:]), []
    while mid and str(mid[-1].get("type") or "").lower() in ("cta", "faq"):
        tail.insert(0, mid.pop())
    order = FLOWS[flow]
    types = [str(s.get("type") or "").lower() for s in mid]
    if len(set(types)) != len(types) or any(x not in order for x in types):
        return sections
    mid.sort(key=lambda s: order.index(str(s.get("type") or "").lower()))
    return sections[:1] + mid + tail


def apply_kit(v: dict, t: dict) -> None:
    """The template's style kit replaces the per-participant font and shape choice; colours stay with the niche."""
    kit = KITS[t["kit"]]
    v.update(display=kit[1], body=kit[2], font_css=kit[3], radius=kit[8], card_radius=kit[9], shape=kit[0])


def render(spec: dict, sections: list, v: dict, t: dict, footer_html: str) -> tuple[str, str]:
    """(body html, extra css). Sets v['dark_hero'] from the opening design, so call before build_css."""
    kind_of = lambda s: str(s.get("type") or "").lower()
    sections = _reorder(sections, t["flow"])
    used: set = set()
    out, light, prev_dark = [], 0, False
    first = sections[0] if sections else {}
    if kind_of(first) == "hero":
        forced = HEROES[t["hero"]][3]
        if forced:
            v["dark_hero"] = forced == "d"
        prev_dark = v["dark_hero"]
    elif first.get("headline") and kind_of(first) in LIB and kind_of(first) not in ("cta", "foot", "ph"):
        tone = PH_TONE[t["ph"]]
        v["dark_hero"] = tone in "da"
        prev_dark, light = tone in "da", 1 if tone == "w" else 0
        out.append(_pagehead(first, spec, v, t))
        used.add(("ph", t["ph"]))
        sections = [{**first, "eyebrow": None, "headline": None, "lede": None, "text": None}] + sections[1:]
    else:
        v["dark_hero"] = False
    for sec in sections:
        kind = kind_of(sec)
        if kind == "hero":
            html = _hero(sec, spec, v, t)
        elif kind == "cta":
            html = _cta(sec, spec, t, used)
        elif kind in ("for", "principles", "dark") or kind in LIB:
            dark = kind == "dark" and not prev_dark
            html = _section(kind, sec, spec, t, " ed-dark" if dark else (" ed-soft" if light % 2 else ""), used)
            if html:
                prev_dark = dark
                light += 0 if dark else 1
        else:
            html = ""
        out.append(html)
    used.add(("foot", t["foot"]))
    footer_html = footer_html.replace('class="ed-foot ed-foot-0"', f'class="ed-foot d-foot-{t["foot"]}"', 1)
    p = v["palette"]
    body = "".join(out)
    base = "\n".join(ln for i, ln in enumerate(GLOBAL.split("\n")) if i < 2 or not (toks := re.findall(r"\.((?:d|h|hd)-[a-z]+)", ln)) or any(tok in body for tok in toks) or "hd-util" in toks)
    css = [f"/* layout template {t['n']:02d} · {KITS[t['kit']][0]} */\n.ed-site{{--onacc:{_on_accent(p['accent'], p['ink'])}}}\n", base, _kit_css(KITS[t["kit"]])]
    hd = HEADERS[t["head"]]
    sel = f".ed-site .hd-{t['head'] + 1}"
    css.append((f"@media(min-width:861px){{{_x(hd[1], sel)}}}" if hd[1] else "") + _x(hd[2], sel))
    css.append(_x(HEROES[t["hero"]][4], f".ed-site .h-{t['hero'] + 1}"))
    for kind, k in sorted(used):
        sec_sel = f".ed-site .d-{kind}-{k}"
        if kind in ("for", "principles", "dark"):
            css.append(_x(CARDS[k], f".ed-site .d-cards.c{k}"))
        elif kind in ("cta", "foot", "ph"):
            css.append(_x(LIB[kind][k], sec_sel))
        else:
            css.append(_x(LIB[kind][k], sec_sel, sec_sel + " .d-b"))
    return _header(spec, t) + "<main>" + body + "</main>" + footer_html, "\n".join(c for c in css if c) + "\n"


def describe(n: int) -> dict:
    t = get_template(n)
    return {"n": n, "batch": (n - 1) // BATCH + 1, "hero": HEROES[t["hero"]][0], "header": HEADERS[t["head"]][0], "kit": KITS[t["kit"]][0]}
