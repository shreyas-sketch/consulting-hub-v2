"""100 website layout templates for the Website Builder: each one is a unique mix of header, hero, page flow and
section layouts. Participants are handed the next template number in turn, so no two neighbours share a layout."""
from __future__ import annotations

import random

TEMPLATE_COUNT = 100
HERO_NAMES = ["split", "mirror", "photo", "centered", "banner"]
_OTHER_DIMS = {"compare": 3, "cards": 3, "steps": 3, "cta": 3, "heads": 3, "faq": 2, "gains": 2, "quotes": 2, "foot": 2, "offers": 2, "story": 2}

FLOWS = [
    ["compare", "for", "dark", "steps", "gains", "testimonials", "principles"],
    ["for", "compare", "steps", "dark", "testimonials", "principles", "gains"],
    ["dark", "compare", "steps", "for", "gains", "testimonials", "principles"],
    ["compare", "steps", "for", "testimonials", "principles", "dark", "gains"],
    ["steps", "for", "compare", "gains", "dark", "testimonials", "principles"],
]


def get_template(n: int) -> dict:
    """Template n (1..100). Hero x header x flow is unique per template; neighbours differ in all three."""
    i = (n - 1) % TEMPLATE_COUNT
    j = (i * 37) % TEMPLATE_COUNT
    r = random.Random(7919 + i)
    t = {"n": i + 1, "hero": j % 5, "head": (j // 5) % 4, "flow": (j // 20) % 5}
    for k, size in _OTHER_DIMS.items():
        t[k] = r.randrange(size)
    return t


def reorder_sections(sections: list, flow: int) -> list:
    """Apply the template's page flow: opening section stays first, FAQ / final CTA stay last, the middle is re-sequenced."""
    if len(sections) < 4:
        return sections
    mid, tail = list(sections[1:]), []
    while mid and str(mid[-1].get("type") or "").lower() in ("cta", "faq"):
        tail.insert(0, mid.pop())
    order = FLOWS[flow % len(FLOWS)]
    types = [str(s.get("type") or "").lower() for s in mid]
    if len(set(types)) != len(types) or any(t not in order for t in types):
        return sections
    mid.sort(key=lambda s: order.index(str(s.get("type") or "").lower()))
    return sections[:1] + mid + tail


_CSS = {
    ("head", 1): """@media(min-width:861px){.ed-site .ed-head-1 .ed-top{flex-wrap:wrap;row-gap:.9rem}.ed-site .ed-head-1 .ed-nav{order:3;flex-basis:100%;justify-content:center;gap:2.4rem;border-top:1px solid rgba(127,127,127,.28);padding-top:.8rem}}""",
    ("head", 2): """@media(min-width:861px){.ed-site .ed-head-2 .ed-nav{background:rgba(127,127,127,.16);border-radius:999px;padding:.5rem 1.5rem;gap:1.4rem;font-size:.9rem}.ed-site .ed-head-2 .ed-top{padding:1.2rem 0}}""",
    ("head", 3): """@media(min-width:861px){.ed-site .ed-head-3 .ed-top{flex-wrap:wrap;row-gap:.9rem;padding-top:1.4rem}.ed-site .ed-head-3 .ed-brand{flex-basis:100%;justify-content:center;text-align:center;font-size:1.35rem;padding-bottom:1rem;border-bottom:1px solid rgba(127,127,127,.28)}.ed-site .ed-head-3 .ed-nav{font-size:.78rem;letter-spacing:.12em;text-transform:uppercase;gap:2rem}}""",
    ("hero", 1): """@media(min-width:901px){.ed-site .ed-hero-mirror .ed-hero-grid{grid-template-columns:.9fr 1.1fr}.ed-site .ed-hero-mirror .ed-hero-copy{order:2}}""",
    ("hero", 4): """.ed-site .ed-banner{position:relative;padding:clamp(2.5rem,6vw,5.5rem) 0 clamp(2.2rem,5vw,4rem)}.ed-site .ed-hero-banner .ed-h1{font-size:clamp(2.5rem,7vw,5.6rem);max-width:17ch}
.ed-site .ed-banner-row{display:grid;grid-template-columns:1.3fr .7fr;gap:clamp(1.5rem,5vw,4rem);align-items:end;margin-top:2.2rem;padding-top:2rem;border-top:1px solid rgba(127,127,127,.32)}.ed-site .ed-banner-row>*{min-width:0}.ed-site .ed-banner-row .ed-hero-sub{margin-top:0}
.ed-site .ed-banner-row .ed-assure{flex-direction:column;gap:.7rem;margin-top:0;font-size:1rem}.ed-site .ed-hero-banner .ed-stats{margin:0 0 clamp(2.2rem,5vw,4rem)}
@media(max-width:860px){.ed-site .ed-banner-row{grid-template-columns:1fr;align-items:start}}""",
    ("heads", 2): """.ed-site .ed-hd-split{max-width:none;display:grid;grid-template-columns:1fr 1fr;gap:clamp(1.5rem,4vw,4rem);align-items:end}.ed-site .ed-hd-split>*{min-width:0}.ed-site .ed-hd-split .ed-lede{margin-top:0}
@media(max-width:760px){.ed-site .ed-hd-split{grid-template-columns:1fr;gap:1rem}}""",
    ("compare", 1): """.ed-site .ed-cmp-rows{border:1px solid rgba(0,0,0,.1);border-radius:var(--rc);overflow:hidden;background:#fff;margin-top:1rem}.ed-site .ed-cmp-row,.ed-site .ed-cmp-hd{display:grid;grid-template-columns:1fr 1fr}
.ed-site .ed-cmp-hd span{padding:1rem 1.4rem;font-family:var(--display);font-weight:800;font-size:1.1rem}.ed-site .ed-cmp-hd span:first-child{background:var(--mist);color:var(--muted)}.ed-site .ed-cmp-hd span:last-child{background:var(--ink);color:#fff}
.ed-site .ed-cmp-row>div{display:flex;gap:.7rem;align-items:flex-start;padding:1rem 1.4rem;border-top:1px solid rgba(0,0,0,.08);min-width:0}.ed-site .ed-cmp-row .ed-ic{margin-top:.2rem}
.ed-site .ed-cmp-row .b{color:var(--muted)}.ed-site .ed-cmp-row .a{background:color-mix(in srgb,var(--accent) 8%,#fff);font-weight:600;color:var(--ink)}.ed-site .ed-cmp-row .a .ed-ic{color:var(--accent2)}
@media(max-width:700px){.ed-site .ed-cmp-hd{display:none}.ed-site .ed-cmp-row{grid-template-columns:1fr}}""",
    ("compare", 2): """.ed-site .ed-cmp-stack{grid-template-columns:.8fr 1.2fr;gap:0;align-items:stretch}.ed-site .ed-cmp-stack .ed-col.before{background:#fff;border:1px solid rgba(0,0,0,.1);border-right:0;border-radius:var(--rc) 0 0 var(--rc)}
.ed-site .ed-cmp-stack .ed-col.after{background:var(--ink);color:#fff;border:0;border-radius:0 var(--rc) var(--rc) 0;padding:2.2rem}.ed-site .ed-cmp-stack .after h3{color:#fff;font-size:1.45rem}.ed-site .ed-cmp-stack .after h3 .ed-ic,.ed-site .ed-cmp-stack .after .ed-ticks .ed-ic{color:var(--accent)}.ed-site .ed-cmp-stack .after .ed-ticks li{border-color:rgba(255,255,255,.18)}
@media(max-width:760px){.ed-site .ed-cmp-stack .ed-col.before{border-right:1px solid rgba(0,0,0,.1);border-bottom:0;border-radius:var(--rc) var(--rc) 0 0}.ed-site .ed-cmp-stack .ed-col.after{border-radius:0 0 var(--rc) var(--rc)}}""",
    ("cards", 1): """.ed-site .ed-idx{display:grid;grid-template-columns:72px 1fr 1.5fr;gap:1.5rem;align-items:baseline;padding:1.5rem 0;border-top:1px solid rgba(0,0,0,.14)}.ed-site .ed-idx:last-child{border-bottom:1px solid rgba(0,0,0,.14)}.ed-site .ed-idx>*{min-width:0}
.ed-site .ed-idx .ed-num{font-family:var(--display);font-weight:800;font-size:1.6rem;line-height:1;color:var(--accent)}.ed-site .ed-idx h3{font-family:var(--display);font-size:1.3rem;line-height:1.2;color:var(--ink)}.ed-site .ed-idx p{color:var(--muted)}
.ed-site .ed-dark .ed-idx{border-color:rgba(255,255,255,.2)}.ed-site .ed-dark .ed-idx h3{color:#fff}.ed-site .ed-dark .ed-idx p{color:rgba(255,255,255,.72)}
@media(max-width:760px){.ed-site .ed-idx{grid-template-columns:44px 1fr;gap:.4rem 1rem}.ed-site .ed-idx p{grid-column:2}}""",
    ("cards", 2): """.ed-site .ed-tiles{grid-template-columns:repeat(auto-fit,minmax(min(100%,360px),1fr))}.ed-site .ed-tile{display:flex;gap:1rem;align-items:flex-start;border-left:4px solid var(--accent)}.ed-site .ed-dark .ed-tile{border-left-color:var(--accent)}.ed-site .ed-tile>div{min-width:0}.ed-site .ed-tiles>.ed-tile:last-child:nth-child(odd){grid-column:1/-1}
.ed-site .ed-tile-ic{flex:none;width:40px;height:40px;border-radius:50%;display:grid;place-items:center;background:color-mix(in srgb,var(--accent) 20%,transparent);color:var(--accent2)}.ed-site .ed-dark .ed-tile-ic{color:var(--accent)}""",
    ("steps", 1): """.ed-site .ed-tl{gap:0;padding-left:9px}.ed-site .ed-tl .ed-step,.ed-site .ed-tl .ed-step.has-img{grid-template-columns:1fr;gap:.3rem;background:none;border:0;border-left:2px solid color-mix(in srgb,var(--accent) 50%,transparent);border-radius:0;padding:0 0 2.2rem 2rem;position:relative}
.ed-site .ed-tl .ed-step:last-child{padding-bottom:.4rem}.ed-site .ed-tl .ed-step::before{content:"";position:absolute;left:-9px;top:.1rem;width:16px;height:16px;border-radius:50%;background:var(--accent);box-shadow:0 0 0 5px color-mix(in srgb,var(--accent) 25%,transparent)}
.ed-site .ed-tl .ed-step-num{font-size:.85rem;letter-spacing:.16em;-webkit-text-stroke:0;color:var(--accent2)}.ed-site .ed-tl .ed-step-num::before{content:"STEP "}.ed-site .ed-dark .ed-tl .ed-step-num{color:var(--accent)}.ed-site .ed-tl .ed-step h3{font-size:1.4rem}.ed-site .ed-tl .ed-step p{max-width:68ch}.ed-site .ed-tl .ed-step img{max-width:420px;margin-top:.9rem;order:0}""",
    ("steps", 2): """.ed-site .ed-cols{grid-template-columns:repeat(auto-fit,minmax(min(100%,230px),1fr));gap:2rem 1.6rem}.ed-site .ed-cols .ed-step,.ed-site .ed-cols .ed-step.has-img{grid-template-columns:1fr;gap:.7rem;background:none;border:0;border-top:3px solid var(--accent);border-radius:0;padding:1.3rem 0 0}.ed-site .ed-cols .ed-step img{order:0;margin-top:.4rem}""",
    ("gains", 1): """.ed-site .ed-gbox{grid-template-columns:repeat(auto-fit,minmax(min(100%,250px),1fr));gap:1rem}.ed-site .ed-gbox li{background:#fff;border:1px solid rgba(0,0,0,.09);border-radius:var(--rc);padding:1.1rem 1.2rem;font-size:1rem;font-weight:600;color:var(--ink)}""",
    ("quotes", 1): """.ed-site .ed-quotes{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,300px),1fr));gap:1.4rem}.ed-site .ed-quote{background:#fff;border:1px solid rgba(0,0,0,.09);border-top:4px solid var(--accent);border-radius:var(--rc);padding:1.8rem;display:flex;flex-direction:column;gap:1.1rem}
.ed-site .ed-quote>.ed-ic{width:34px;height:34px;color:var(--accent);fill:currentColor;stroke:none}.ed-site .ed-quote p{font-family:var(--display);font-size:1.15rem;line-height:1.45;color:var(--ink);flex:1}.ed-site .ed-quote footer{display:flex;align-items:center;gap:.7rem;font-size:.92rem}.ed-site .ed-quote small{display:block;color:var(--muted);font-size:.8rem}""",
    ("faq", 1): """.ed-site .ed-faq-split{display:grid;grid-template-columns:.8fr 1.2fr;gap:clamp(1.5rem,5vw,4.5rem);align-items:start}.ed-site .ed-faq-split>*{min-width:0}.ed-site .ed-faq-split .ed-faq{max-width:none;margin:0}.ed-site .ed-faq-split .ed-sec-head{margin-bottom:0;position:sticky;top:1.5rem}
@media(max-width:820px){.ed-site .ed-faq-split{grid-template-columns:1fr}.ed-site .ed-faq-split .ed-sec-head{position:static}}""",
    ("cta", 1): """.ed-site .ed-final-1{padding:0}.ed-site .ed-final-1>.ed-wrap{max-width:none;padding:0}.ed-site .ed-final-1 .ed-final-card{border-radius:0;grid-template-columns:1fr;text-align:center;justify-items:center;padding:clamp(3.5rem,8vw,7rem) clamp(16px,4vw,48px)}
.ed-site .ed-final-1 .ed-final-card p{max-width:60ch;margin-left:auto;margin-right:auto}.ed-site .ed-final-1 .ed-cta-row{justify-content:center}.ed-site .ed-final-1 .ed-final-facts{display:flex;flex-wrap:wrap;justify-content:center}.ed-site .ed-final-1 .ed-final-facts li{border-radius:999px}.ed-site .ed-foot{border-top:1px solid rgba(255,255,255,.14)}""",
    ("cta", 2): """.ed-site .ed-final-2 .ed-final-card{background:var(--accent);color:var(--onacc)}.ed-site .ed-final-2 .ed-final-card::after{background:radial-gradient(closest-side,rgba(255,255,255,.35),transparent)}.ed-site .ed-final-2 .ed-final-card .ed-h2{color:var(--onacc)}.ed-site .ed-final-2 .ed-final-card p{color:var(--onacc);opacity:.85}
.ed-site .ed-final-2 .ed-btn-pri{background:var(--ink) !important;color:#fff !important;box-shadow:none}.ed-site .ed-final-2 .ed-final-facts li{background:rgba(255,255,255,.22);border-color:rgba(0,0,0,.12);font-weight:600}.ed-site .ed-final-2 .ed-final-facts .ed-ic{color:var(--onacc)}""",
    ("foot", 1): """.ed-site .ed-foot-1 .ed-foot-grid{grid-template-columns:1fr;text-align:center;justify-items:center;gap:1.4rem}.ed-site .ed-foot-1 .ed-brand{justify-content:center;font-size:1.4rem}.ed-site .ed-foot-1 p{margin-left:auto;margin-right:auto}.ed-site .ed-foot-1 h4{display:none}.ed-site .ed-foot-1 ul{display:flex;flex-wrap:wrap;justify-content:center;gap:.3rem 1.6rem}.ed-site .ed-foot-1 .ed-copy{justify-content:center}""",
    ("offers", 1): """.ed-site .ed-offers-grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,330px),1fr));gap:1.4rem;align-items:start}.ed-site .ed-offers-grid .ed-offer{grid-template-columns:1fr;gap:1.4rem;align-items:start;background:#fff;border:1px solid rgba(0,0,0,.09);border-radius:var(--rc);overflow:hidden;padding:0 0 1.7rem}
.ed-site .ed-offers-grid .ed-offer>div:last-child{padding:0 1.7rem}.ed-site .ed-offers-grid .ed-offer:not(:has(.ed-offer-img img)){padding-top:1.7rem}.ed-site .ed-offers-grid .ed-offer-img{border-radius:0;order:0 !important}.ed-site .ed-offers-grid .ed-offer-img:empty{display:none}""",
    ("story", 1): """@media(min-width:861px){.ed-site .ed-story-r{grid-template-columns:1.15fr .85fr}.ed-site .ed-story-r .ed-portrait{order:2}}""",
}

_ALWAYS = """.ed-site .ed-soft .ed-notfor{background:#fff;border:1px solid rgba(0,0,0,.08)}.ed-site .ed-hero-grid+.ed-stats{margin-top:0;margin-bottom:clamp(2.2rem,5vw,4rem)}"""


def layout_css(t: dict) -> str:
    """Only the CSS this template's layout uses."""
    used = {(k, t[k]) for k in ("head", "hero", "heads", "compare", "steps", "gains", "quotes", "faq", "cta", "foot", "offers", "story")}
    used |= {("cards", 1), ("cards", 2), ("quotes", 1)}
    return "/* layout template %02d */\n" % t["n"] + _ALWAYS + "\n" + "\n".join(css for key, css in _CSS.items() if key in used) + "\n"
