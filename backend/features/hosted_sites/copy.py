"""What Claude is told, and the checks every reply passes before it goes live (from the handoff, B2).

Claude writes JSON section copy only. scrub() removes placeholders, soften() removes figures, reach claims and
"proven" the member never gave, valid_sections() checks each page opens with the right section. fake_*() are the
deterministic stand-ins used in tests and QA (no key, no network), built from the member's own words.
"""
from __future__ import annotations

import json
import re
from typing import Optional

from .engine import industries as si
from .engine import pages as sp
from .engine.render import SECTIONS

SYSTEM = """You write the website copy for an Indian senior professional who works as an independent consultant. You return JSON only: no prose, no code fence.

The site is published live the moment you answer, so:
- Use only facts found in the material you are given. NEVER invent testimonials, client names, numbers, results, awards, fees or credentials.
- This covers the consultant's own story too: years of experience, past employers, job titles, qualifications, number of clients, cities served and words such as "proven", "trusted", "award-winning" or "leading" appear ONLY if the material states them. When the background is thin, write the About story around the problem they chose to solve and how they work, and leave "credentials" and "stats" out.
- Never claim reach or scale the material does not state: no "across India", "pan-India", "nationwide", "global", "many clients" or similar.
- No invented anecdotes or first-hand observations ("I saw owners turning away ₹8-lakh orders", "one client told me"). Rupee amounts and percentages appear only if the material states them.
- Process details (durations, number of steps, deliverables, response times, free calls) must come from the material or be described without numbers.
- NEVER write placeholders such as [EDIT], [ADD], "Lorem", "your text here" or "xx". If a fact is missing, leave that field or section out.
- Indian English. No emojis. Rupees as ₹ (lakh, crore). Short active sentences. Lead with the client's problem and outcome, credentials second.
- Banned words: unlock, elevate, supercharge, revolutionise, game-changer, cutting-edge, synergy, guaranteed.
- Every headline must be specific to this consultant's niche; it should not fit any other consultant.
- [[phrase]] inside a headline highlights that phrase in the accent colour (at most once per headline).

Section objects (each has "type"):
- hero: eyebrow, headline (6-12 words, the client's outcome), sub (1-2 sentences), assure (2-4 short reassurances), stats (0-3 {"n","label"}, real numbers from the material only; else omit).
- compare: eyebrow, headline, lede, before {title, items[3-5]}, after {title, items[3-5]}.
- for: eyebrow, headline, items[3-6] {title, text}.
- dark: eyebrow, headline, lede, items[0-4] {title, text}, stats[0-4] {n, label} (real only).
- steps: eyebrow, headline, items[3-5] {title, text}.
- gains: eyebrow, headline, items[4-8] short lines.
- testimonials: only when real quotes were given: eyebrow, headline, items {quote, name, role}.
- principles: eyebrow, headline, items[3-4] {title, text}.
- faq: headline, items[3-6] {q, a}.
- cta: headline, text, facts[2-4].
- story: eyebrow, headline, lede, paragraphs[3-5], credentials[3-6] (real only), photo (a library code, optional).
- offers: eyebrow, headline, lede, items[2-4] {name, for, text, format, duration, price, includes[3-6], photo}. Leave out price, duration or format when not given.
- contact: eyebrow, headline, lede, steps[3] {title, text} (what happens after they write in).
Never put two sections of the same type next to each other. "photo" values must be codes from the photo library below; never reuse a code. Pick photos whose description suits this consultant's industry; when none suits, leave "photo" out.

PHOTO LIBRARY (code | tags | mood | description | url):
"""

HOME_TASK = """Return this JSON object:
{"industry": "the ONE key from the INDUSTRY LIST below that best fits this consultant's clients and niche (the industry they serve, or their own trade if they serve many); consulting only if nothing else fits",
 "niche": "one line: who they help and the problem they solve",
 "mood": "bold | calm | premium",
 "tagline": "positioning line under 60 characters",
 "cta_label": "button text, 2-5 words, e.g. Book a 30-minute call",
 "footer_line": "one-sentence positioning",
 "strip": "short sticky-bar headline",
 "strip_sub": "short reassurance",
 "meta_description": "one sentence, under 155 characters, for search engines",
 "home": [8 to 10 sections: hero first, then story (a short About section: eyebrow "About", headline, lede, paragraphs[2-3], credentials only if real), compare, for, dark (the method), steps, gains or principles, testimonials (ONLY when the PROOF material contains client quotes: copy each quote word for word with the name and role exactly as given; never write a quote yourself), faq (3-6 questions a client asks before hiring this consultant), cta last]}

INDUSTRY LIST (key = industry):
""" + si.prompt_list()

REST_TASK = """Return this JSON object:
{"about": [story, dark (background shown as pillars; stats only if real), principles, cta],
 "services": [offers, steps (how an engagement runs), faq, cta],
 "contact": [contact, gains or principles (why write in), cta]}
Each value is a list of section objects."""


def parse_json(text: str) -> dict:
    m = re.search(r"\{.*\}", text or "", re.S)
    if not m:
        raise ValueError("no JSON in reply")
    raw = m.group(0)
    try:
        return json.loads(raw)
    except json.JSONDecodeError:
        return json.loads(re.sub(r",\s*([}\]])", r"\1", raw))


_PLACEHOLDER_RE = re.compile(r"\s*\[(?:EDIT|ADD|TODO|INSERT)[^\]]*\]", re.I)


def scrub(x):
    """Drop any placeholder the model left behind; a live site must never show one."""
    if isinstance(x, str):
        return _PLACEHOLDER_RE.sub("", x).strip()
    if isinstance(x, list):
        return [y for y in (scrub(i) for i in x) if y not in ("", None, [], {})]
    if isinstance(x, dict):
        return {k: v for k, v in ((k, scrub(v)) for k, v in x.items()) if v not in ("", None, [], {}) or k in ("type",)}
    return x


_REACH_CLAUSE = re.compile(r"(?:^|,\s*|\s+but\s+|\s+and\s+)(?:(?:I|we)\s+)?(?:work|serv|availab|operat)\w*[^,.;]*?\b(?:across India|pan-India|nationwide)\b", re.I)
_REACH_WORD = re.compile(r",?\s*\b(?:all\s+)?(?:across India|pan-India|nationwide)\b", re.I)
_PROVEN = re.compile(r"\bproven\b", re.I)
_FIGURE = re.compile(r"₹\s?\d[\d,.]*|\b\d[\d,.]*\s?%|\b\d[\d,.]*\s?(?:per ?cent|percent|lakh|crore)\b", re.I)


def _nums(t: str) -> list:
    return [n.rstrip(".") for n in re.findall(r"\d[\d.]*", t.replace(",", ""))]


def soften(x, material: str):
    """Claims the member never made (reach across India, "proven") are taken out of the copy before it goes live."""
    reach_ok = bool(re.search(r"across india|pan-india|nationwide|all over india", material, re.I))
    proven_ok = bool(_PROVEN.search(material))

    given = set(_nums(material))

    def backed(t: str) -> bool:
        return all(n in given for m in _FIGURE.finditer(t) for n in _nums(m.group(0)))

    def fix(t: str) -> str:
        if _FIGURE.search(t) and not backed(t):  # a rupee amount or percentage the member never gave: drop that sentence
            t = " ".join(x for x in re.split(r"(?<=[.!?])\s+", t) if backed(x))
        if not reach_ok:
            t = _REACH_WORD.sub("", _REACH_CLAUSE.sub("", t))
        if not proven_ok:
            t = _PROVEN.sub(lambda m: "Tested" if m.group(0)[0].isupper() else "tested", t)
        return re.sub(r"\s+([.,;])", r"\1", t).strip(" ,;")

    def walk(v):
        if isinstance(v, str):
            return fix(v)
        if isinstance(v, list):
            return [walk(i) for i in v]
        if isinstance(v, dict):
            out = {k: (val if k in ("type", "photo") else walk(val)) for k, val in v.items()}
            return {} if v.get("n") and not out.get("n") else out  # a figure that was removed takes its label with it
        return v
    out = scrub(walk(x))
    return [i for i in out if not (isinstance(i, dict) and set(i) <= {"type"})] if isinstance(out, list) else out


def valid_sections(xs, first: str) -> list:
    out = [s for s in (xs if isinstance(xs, list) else []) if isinstance(s, dict) and str(s.get("type") or "").lower() in SECTIONS]
    if len(out) < 2 or str(out[0].get("type")).lower() != first:
        raise ValueError(f"page must open with {first}")
    return scrub(out)


_WORD = re.compile(r"[a-z0-9₹]+")


def _tokens(t: str) -> list:
    return [w for w in _WORD.findall(str(t or "").lower()) if len(w) > 2 or w.isdigit()]


def _pairs(words: list) -> set:
    return set(zip(words, words[1:]))


def _backed_quote(item: dict, given: set, given_pairs: set, material_low: str) -> Optional[dict]:
    """A testimonial stays only if it follows the member's own wording (word pairs, so a quote stitched together from
    their vocabulary doesn't pass); a name the member never wrote is not shown, nor a role they never gave."""
    quote = _tokens(item.get("quote"))
    pairs = _pairs(quote)
    if len(quote) < 3 or len(pairs & given_pairs) / len(pairs) < 0.75:
        return None
    out = dict(item)
    if (out.get("name") or "").strip().lower() not in material_low:
        out["name"] = "A client"
    role = _tokens(out.get("role"))
    if role and sum(w in given for w in role) / len(role) < 0.6:
        out.pop("role", None)
    return out


def home_sections(home: list, rest: dict, material: str) -> list:
    """The home page always carries an About section and an FAQ, plus testimonials when the member gave real quotes.
    A section the writer left out is borrowed from the About or Services page; a quote the member never gave is
    dropped, and testimonials go with it when none is left."""
    words = _tokens(material)
    given, given_pairs, low = set(words), _pairs(words), material.lower()
    out, seen = [], set()
    for s in home:
        kind = str(s.get("type") or "").lower()
        if kind in ("story", "testimonials", "faq") and kind in seen:
            continue
        if kind == "testimonials":
            items = [q for q in (_backed_quote(i, given, given_pairs, low) for i in s.get("items") or [] if isinstance(i, dict)) if q]
            if not items:
                continue
            s = {**s, "items": items}
        seen.add(kind)
        out.append(s)

    def borrowed(page: str, kind: str) -> Optional[dict]:
        return next((dict(s) for s in rest.get(page) or [] if str(s.get("type") or "").lower() == kind), None)

    if "story" not in seen and (story := borrowed("about", "story")):
        story["paragraphs"] = (story.get("paragraphs") or [])[:3]
        out.insert(1, story)
    if "faq" not in seen and (faq := borrowed("services", "faq")):
        at = len(out) - 1 if out and str(out[-1].get("type") or "").lower() == "cta" else len(out)
        out.insert(at, faq)
    return out


# Shown only in the member's own preview, so they see where testimonials sit in their template and how the page
# feels with them. Never on the public site: visitors would read it as real clients' words.
SAMPLE_TESTIMONIALS = {
    "type": "testimonials", "sample": True, "eyebrow": "Sample section",
    "headline": "What clients say",
    "lede": "Only you see this. Add client quotes in Results and proof, rebuild, and they replace these samples on your live site.",
    "items": [{"quote": "Your client's words about the work you did together appear here.", "name": "Client name", "role": "Role, company"},
              {"quote": "A second quote, ideally from a different kind of client.", "name": "Client name", "role": "Role, company"},
              {"quote": "A short line on the result they got from working with you.", "name": "Client name", "role": "Role, company"}]}


def has_testimonials(home: list) -> bool:
    return any(str(s.get("type") or "").lower() == "testimonials" for s in home or [])


def with_sample_testimonials(home: list) -> list:
    """The home page as its owner previews it: the sample testimonials go in when there are no real ones."""
    if has_testimonials(home):
        return home
    at = next((i for i, s in enumerate(home) if str(s.get("type") or "").lower() in ("faq", "cta")), len(home))
    return home[:at] + [dict(SAMPLE_TESTIMONIALS)] + home[at:]


def brief(user: dict, a: dict, niche: Optional[str]) -> str:
    parts = [f"CONSULTANT NAME (shown on the site): {a.get('display_name') or user.get('name') or ''}"]
    if niche and a.get("use_niche", True):
        parts.append("FINALIZED NICHE BLUEPRINT (from the hub; the main source for who they help, the problem and the method):\n" + niche[:6000])
    for label, key in (("WHAT THEY DO AND WHO THEY HELP", "what_you_do"), ("SERVICES AND FEES", "services"),
                       ("PROOF: RESULTS, CLIENT QUOTES, NUMBERS", "proof"), ("BACKGROUND AND CREDENTIALS", "about"), ("BASED IN", "city")):
        if a.get(key):
            parts.append(f"{label} (their own words):\n{a[key]}")
    return "\n\n".join(parts)




# ------------------------------------------------------------------------------------------- stand-ins for Claude ----
def _field(material: str, label: str) -> str:
    """The member's words under one heading of brief()."""
    m = re.search(re.escape(label) + r"[^\n]*:\n(.*?)(?:\n\n[A-Z][A-Z ,:()-]{6,}|\Z)", material, re.S)
    return (m.group(1).strip() if m else "")


def _sentences(t: str) -> list[str]:
    return [s.strip() for s in re.split(r"(?<=[.!?])\s+|\n+", t or "") if len(s.strip()) > 3]


def _lines(t: str) -> list[str]:
    return [x.strip(" -•*\t") for x in re.split(r"\n|;|(?<=\.)\s+(?=[A-Z])", t or "") if len(x.strip(" -•*\t")) > 3]


def _words(t: str, n: int) -> str:
    w = (t or "").split()
    return " ".join(w[:n]).rstrip(",;:") + ("" if len(w) <= n else "")


def _guess_industry(material: str) -> str:
    low = material.lower()
    for key, v in si.INDUSTRIES.items():
        for word in re.split(r"[,&/ ]+", v[0].lower()):
            if len(word) > 4 and word not in ("services", "management", "consulting", "business", "online") and word in low:
                return key
    return si.FALLBACK


def _name(material: str) -> str:
    m = re.search(r"CONSULTANT NAME \(shown on the site\): (.*)", material)
    return (m.group(1).strip() if m else "") or "The consultant"


def _who(material: str) -> str:
    what = _field(material, "WHAT THEY DO AND WHO THEY HELP") or _field(material, "FINALIZED NICHE BLUEPRINT")
    return (_sentences(what) or ["Independent consulting for growing Indian businesses."])[0]


_QUOTE = re.compile(r'["\u201c]([^"\u201c\u201d]{12,400})["\u201d]\s*(?:[-\u2013\u2014]\s*)?([^\n"\u201c]*)')


def _quotes(proof: str) -> list:
    """Client quotes in the member's proof: "quote" - Name, Role."""
    out = []
    for q, who in _QUOTE.findall(proof or ""):
        name, _, role = (who.strip(" .,") or "A client").partition(",")
        out.append({"quote": q.strip(), "name": name.strip(), "role": role.strip()})
    return out[:4]


def fake_home(material: str) -> dict:
    name, who = _name(material), _who(material)
    first = name.split()[0]
    background = _sentences(_field(material, "BACKGROUND AND CREDENTIALS"))
    quotes = _quotes(_field(material, "PROOF: RESULTS, CLIENT QUOTES, NUMBERS"))
    story = {"type": "story", "eyebrow": "About", "headline": f"Why {first} does this work", "lede": who,
             "paragraphs": (background + [who])[:3]}
    testimonials = ([{"type": "testimonials", "eyebrow": "In their words", "headline": "What clients say", "items": quotes}]
                    if quotes else [])
    return {
        "industry": _guess_industry(material), "niche": _words(who, 18), "mood": "calm",
        "tagline": _words(who, 8)[:58], "cta_label": "Book a call", "footer_line": who,
        "strip": f"Talk to {first} about your business", "strip_sub": "A short first conversation, no obligation.",
        "meta_description": who[:150],
        "home": [
            {"type": "hero", "eyebrow": "Independent consultant", "headline": f"[[{_words(who, 6)}]]", "sub": who,
             "assure": ["You work with me directly", "Plain-English advice", "Work alongside your team"]},
            story,
            {"type": "compare", "eyebrow": "Why it matters", "headline": "Where things stand, and where they could be",
             "lede": "The gap most owners feel but rarely have time to close.",
             "before": {"title": "Today", "items": ["Decisions wait on the owner", "Numbers arrive late", "Effort without a clear plan"]},
             "after": {"title": "After working together", "items": ["A clear plan everyone follows", "Numbers you trust each week", "Time back for the owner"]}},
            {"type": "for", "eyebrow": "Who this is for", "headline": "Owners who want a steadier business",
             "items": [{"title": "Growing firms", "text": "Teams that have outgrown the way they started."},
                       {"title": "Busy owners", "text": "Owners who carry too much of the day themselves."},
                       {"title": "Teams that want clarity", "text": "People who want to know what good looks like."}]},
            {"type": "dark", "eyebrow": "The method", "headline": "A simple way of working",
             "lede": "Understand first, agree the priorities, then do the work together.",
             "items": [{"title": "Understand", "text": "Look at how the work really runs today."},
                       {"title": "Prioritise", "text": "Agree the few changes that matter most."},
                       {"title": "Do it together", "text": "Make the changes with your team, not for them."}]},
            {"type": "steps", "eyebrow": "How we start", "headline": "From first call to first result",
             "items": [{"title": "A first conversation", "text": "You describe the problem in your own words."},
                       {"title": "A closer look", "text": "I study the numbers and talk to your team."},
                       {"title": "A plan you agree", "text": "We fix the priorities and begin."}]},
            {"type": "gains", "eyebrow": "What you get", "headline": "What working together gives you",
             "items": ["A plan in plain English", "Senior attention on your problem", "Changes your team owns", "Regular reviews"]},
            *testimonials,
            {"type": "faq", "headline": "Questions owners ask",
             "items": [{"q": "How do we begin?", "a": "With a short conversation about your situation."},
                       {"q": "Do you work with our team?", "a": "Yes. The work is done with the people who run it."},
                       {"q": "Is this right for us?", "a": "The first conversation is where we both decide."}]},
            {"type": "cta", "headline": f"Talk to {first}", "text": "Write in and get a personal reply.",
             "facts": ["A personal reply", "No obligation"]},
        ]}


def fake_rest(material: str) -> dict:
    name, who = _name(material), _who(material)
    first = name.split()[0]
    about = _sentences(_field(material, "BACKGROUND AND CREDENTIALS")) or [who]
    offers = _lines(_field(material, "SERVICES AND FEES")) or [f"Consulting: {_words(who, 10)}"]
    cta = {"type": "cta", "headline": f"Talk to {first}", "text": "Write in and get a personal reply.", "facts": ["A personal reply", "No obligation"]}
    return {
        "about": [
            {"type": "story", "eyebrow": "About", "headline": f"Why {first} does this work", "lede": who,
             "paragraphs": (about + [who, "Every engagement starts with listening."])[:4]},
            {"type": "dark", "eyebrow": "Background", "headline": "What shapes the work", "lede": who,
             "items": [{"title": "Experience", "text": about[0]}, {"title": "Focus", "text": _words(who, 14)}]},
            {"type": "principles", "eyebrow": "Principles", "headline": "How I work",
             "items": [{"title": "Plain words", "text": "Advice you can act on."}, {"title": "Your team", "text": "Changes your people own."},
                       {"title": "Honest fit", "text": "I say so when I am not the right person."}]},
            cta],
        "services": [
            {"type": "offers", "eyebrow": "Services", "headline": "Ways to work together", "lede": who,
             "items": [{"name": _words(o, 6), "for": "Owners and leadership teams", "text": o,
                        "includes": ["A first review", "Agreed priorities", "Regular check-ins"]} for o in offers[:4]] or []},
            {"type": "steps", "eyebrow": "How it runs", "headline": "How an engagement runs",
             "items": [{"title": "Review", "text": "Understand the situation."}, {"title": "Plan", "text": "Agree what to change."},
                       {"title": "Do", "text": "Make the changes together."}]},
            {"type": "faq", "headline": "Questions about the work",
             "items": [{"q": "How long does it take?", "a": "That depends on the work; we agree it at the start."},
                       {"q": "Who from our side is involved?", "a": "The people who run the process."},
                       {"q": "How do we start?", "a": "With a short conversation."}]},
            cta],
        "contact": [
            {"type": "contact", "eyebrow": "Contact", "headline": f"Write to {first}", "lede": "Tell me a little about your business.",
             "steps": [{"title": "You write in", "text": "A few lines about what you need."},
                       {"title": "A personal reply", "text": f"{first} replies personally."},
                       {"title": "A first conversation", "text": "If it helps, we talk."}]},
            {"type": "gains", "eyebrow": "Why write in", "headline": "What you get from a first conversation",
             "items": ["A clear view of the problem", "An honest answer on fit", "Next steps you can take"]},
            cta]}


def fake_page(material: str, key: str) -> dict:
    """An extra page from the member's answers for it (or general copy when there are none)."""
    given = material.split("MATERIAL FOR THIS PAGE (their own words):\n", 1)[-1].strip()
    has = given and given != "(nothing given)"
    label = sp.label(key)
    opening = [t for t in sp.PAGE_TYPES[key][2] if has or t not in ("testimonials", "pricing")][0]
    head = {"type": opening, "eyebrow": label, "headline": f"{label}: {_words(_who(material), 7)}", "lede": _who(material)}
    lines = [x for x in _lines(given) if not x.endswith("?") or len(x) > 20][:6] if has else []
    items = lines or ["A clear starting point", "Work done with your team", "Plain-English advice"]
    body = {
        "offers": {"items": [{"name": _words(x, 6), "for": "Owners", "text": x, "includes": ["What was done", "What changed"]} for x in items[:4]]},
        "testimonials": {"items": [{"quote": x, "name": "A client", "role": ""} for x in items[:4]]},
        "gains": {"items": items[:8]},
        "faq": {"items": [{"q": _words(x, 8) + "?", "a": x} for x in (items + ["How do we start? With a short conversation."])[:6]]},
        "pricing": {"plans": [{"name": _words(x, 4), "price": "", "text": x, "includes": ["As agreed"]} for x in items[:3]]},
        "steps": {"items": [{"title": _words(x, 5), "text": x} for x in (items * 3)[:3]]},
        "compare": {"before": {"title": "Not the right fit", "items": ["One-day trainings", "Software recommendations", "Quick fixes"]},
                    "after": {"title": "A good fit", "items": items[:4] if len(items) >= 3 else ["Owner-led firms", "Teams ready to change", "Long-term thinking"]}},
    }[opening]
    return {"sections": [{**head, **body}, {"type": "cta", "headline": "Talk it through", "text": "Write in and get a personal reply.",
                                           "facts": ["A personal reply", "No obligation"]}],
            "seo": f"{label} | {_who(material)}"[:150]}
