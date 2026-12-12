"""LinkedIn Posts: one week of value posts (Monday to Sunday), written around the member's niche, each ready to post.

Every day is a different kind of post that teaches, never sells (the event slides teach the four marked *):

    Mon  * a problem they keep seeing in their industry, and what it costs the owner     image: photo
    Tue    a common belief that is wrong (myth vs fact)                                 image: myth
    Wed  * a framework explained simply (a carousel, posted as a PDF document)          image: carousel
    Thu    a checklist the owner can run on their own business                          image: steps
    Fri  * a short story from their own career, and the lesson in it                    image: quote
    Sat    a question clients ask, answered                                              image: question
    Sun  * their view on a change hitting the industry, and what owners should do        image: photo

Each post: the first line (hook), the caption, a closing question for comments, 3-5 hashtags, the image (drawn here:
features/post_images.py), its alt text, what the member should add from their own experience, a first comment and the
best time to post. Rules for every post: teach, don't sell; one idea; no "hire me", no service lists, no links in the
post. A sentence that sells is removed before the member sees it.

li_weeks {_id, user_id, niche, target, start_date "YYYY-MM-DD" (a Monday, IST), theme, posts: [post], at, updated_at}
Meter `li_week` (opened by the free `li_posts` feature).
"""
from __future__ import annotations

import io
import re
import uuid
import zipfile
from datetime import date, timedelta
from typing import Any, Optional
from urllib.parse import quote

from fastapi import APIRouter, Depends
from fastapi.responses import Response
from pydantic import BaseModel, Field

import indexes
import llm
from core.deps import user_dep
from core.errors import InvalidInput, NotFound
from growth import events
from growth.clock import IST, utcnow
from state import db
from util import iso

from . import deck_photos, post_images
from .common import NO_VENDOR, as_dict, as_list, run_metered, strip_providers, text
from .knowledge import knowledge

router = APIRouter(prefix="/li-posts", tags=["linkedin"])
indexes.register("li_weeks", [("user_id", 1), ("at", -1)])
events.register("li_week_made", "LinkedIn Posts: a week of posts made")
events.register("li_post_copied", "LinkedIn Posts: a post copied (props.day)")

WEBINAR_QUEUE_WAIT = 45

DAYS = [
    {"n": 1, "day": "Monday", "type": "problem", "label": "A problem I keep seeing", "image": "photo", "time": "8:30 am",
     "brief": "A problem they keep seeing in businesses in their niche, and what it costs the owner (time, money, "
              "customers, sleep). Name the symptom the owner notices, the real cause underneath, and one sign to check."},
    {"n": 2, "day": "Tuesday", "type": "myth", "label": "Myth vs fact", "image": "myth", "time": "9:00 am",
     "brief": "A belief owners in this niche hold that is wrong. State the myth, why it feels true, what is actually "
              "true, and what to do instead."},
    {"n": 3, "day": "Wednesday", "type": "framework", "label": "A framework, explained simply", "image": "carousel",
     "time": "8:30 am",
     "brief": "A simple framework explained step by step and applied to a business in their niche (for example the "
              "Concentration Risk Rule, the Market-Fit Venn or the Growth Compass, or their own 3-5 step method). "
              "Posted as a carousel."},
    {"n": 4, "day": "Thursday", "type": "checklist", "label": "A checklist to run today", "image": "steps",
     "time": "12:30 pm",
     "brief": "A short checklist (3-5 checks) an owner in this niche can run on their own business this week, each "
              "check a yes/no question with what a 'no' means."},
    {"n": 5, "day": "Friday", "type": "story", "label": "A story from my career", "image": "quote", "time": "9:00 am",
     "brief": "A short story from their own career (the situation, what went wrong or what they tried, what happened) "
              "and the one lesson an owner can use. Use [placeholders] for the details only they know."},
    {"n": 6, "day": "Saturday", "type": "question", "label": "A question clients ask", "image": "question",
     "time": "10:00 am",
     "brief": "A question owners in this niche often ask (about cost, growth, people, systems...), answered plainly in "
              "3-4 short points."},
    {"n": 7, "day": "Sunday", "type": "view", "label": "My view on a change", "image": "photo", "time": "7:30 pm",
     "brief": "Their view on a real change hitting their industry (technology, rules, customers, costs): what is "
              "changing, what most owners get wrong about it, and the one thing owners should do now."},
]
BY_N = {d["n"]: d for d in DAYS}
LIMITS = {"hook": 180, "caption": 1800, "question": 200, "first_comment": 300, "alt": 300, "add": 160,
          "headline": 90, "kicker": 32, "subline": 140, "myth": 140, "fact": 160, "title": 80, "point": 110,
          "quote": 160, "img_question": 120, "step_title": 50, "step_text": 160, "takeaway": 160, "theme": 160}

# Phrases that sell. A sentence with any of them is removed from the post: the posts teach, they don't sell.
_SELL = re.compile(
    r"\b(hire me|dm me|message me|inbox me|book a (?:call|session|slot|consultation|free)|contact me|reach out to me|"
    r"get in touch|my services|i offer|we offer|our services|link in (?:bio|comments?)|sign up|enrol|enroll|"
    r"discount|limited (?:seats|slots)|work with me|let'?s work together|free consultation|call me|whatsapp me|"
    r"click the link|check out my)\b", re.I)
_SENT = re.compile(r"(?<=[.!?])\s+")


def no_selling(txt: str) -> str:
    """Drop every sentence that sells, line by line, keeping the post's line breaks."""
    out = []
    for line in (txt or "").split("\n"):
        kept = [s for s in _SENT.split(line) if not _SELL.search(s)]
        out.append(" ".join(kept).rstrip())
    joined = "\n".join(out).strip()
    while "\n\n\n" in joined:
        joined = joined.replace("\n\n\n", "\n\n")
    return joined


def sells(txt: str) -> bool:
    return bool(_SELL.search(txt or ""))


def week_start(now=None) -> date:
    """The Monday the week starts: today if it is Monday, else the next Monday (IST)."""
    today = (now or utcnow()).astimezone(IST).date()
    return today + timedelta(days=(7 - today.weekday()) % 7)


# ------------------------------------------------------------------ prompt ----
SYSTEM = (
    "You are a LinkedIn ghostwriter for independent consultants in India. You write value posts that teach the "
    "consultant's ideal client something useful: never promotional. Rules for every post: teach, don't sell; one "
    "idea per post; no 'hire me', no 'DM me', no service lists, no offers, no links; a strong first line that makes "
    "the ideal client stop scrolling; short paragraphs of one or two lines with blank lines between them (how "
    "LinkedIn is read on a phone); plain, warm, specific Indian business English in the first person; rupees for "
    "money; no buzzwords, no emojis, no hype. Never invent the consultant's employers, clients, numbers or results: "
    "anything only they know goes in [square brackets] for them to fill in, like [year], [company type], [number]. "
    "General industry facts you are sure of are fine. " + NO_VENDOR
)


def build_prompt(k: dict, target: str, focus: str, start: date) -> str:
    who = target or k.get("target_audience") or "owners of small and mid-sized Indian businesses"
    rows = [("Niche", k.get("niche")), ("Consultant title", k.get("consultant_title")), ("Ideal client", who),
            ("Industry", k.get("target_industry")), ("Value proposition", k.get("value_proposition")),
            ("Topic to focus on this week", focus)]
    ctx = "\n".join(f"- {a}: {b}" for a, b in rows if b)
    days = "\n".join(f"{d['n']}. {d['day']} ({d['type']}): {d['brief']}" for d in DAYS)
    L = LIMITS
    return (
        f"THE CONSULTANT\n{ctx}\n\nWrite one week of LinkedIn posts, starting Monday {start.isoformat()}, all for this "
        f"ideal client and this niche. Seven posts, one a day, each a different kind:\n{days}\n\n"
        "For every post give:\n"
        f"- hook: the first line, ≤{L['hook']} characters. It decides if the post is read: specific, a tension or a "
        "number, about the client's world (not about the consultant).\n"
        f"- caption: the rest of the post after the hook, 120-220 words, ≤{L['caption']} characters, short paragraphs "
        "separated by blank lines. Teach one thing. No hashtags inside it.\n"
        f"- question: one closing question that invites comments from owners (not a call to buy), ≤{L['question']}.\n"
        "- hashtags: 3 to 5, specific to the niche and India where it fits, without the # sign, no spaces inside one.\n"
        "- add: 2-4 short notes on what the consultant should add from their own experience to make it theirs "
        f"(each ≤{L['add']}), for example 'Replace [number] with the wastage figure from your last plant'.\n"
        f"- first_comment: a useful first comment they post under it themselves (a tip or a resource idea, no link, "
        f"≤{L['first_comment']}).\n"
        f"- alt: alt text describing the image for screen readers, ≤{L['alt']}.\n"
        "- image: the words for the post's picture (short, big text):\n"
        f"  Monday and Sunday (photo): kicker ≤{L['kicker']}, headline ≤{L['headline']} (the post's idea in under 10 "
        f"words), subline ≤{L['subline']}, photo (a code from PHOTOS that fits the client's world).\n"
        f"  Tuesday (myth): myth ≤{L['myth']}, fact ≤{L['fact']}.\n"
        f"  Wednesday (carousel): kicker ≤{L['kicker']}, title ≤{L['title']}, subtitle ≤{L['subline']}, steps: 3-5 of "
        f"{{title ≤{L['step_title']}, text ≤{L['step_text']}}}, takeaway ≤{L['takeaway']}.\n"
        f"  Thursday (checklist): kicker ≤{L['kicker']}, title ≤{L['title']}, points: 3-5 checks ≤{L['point']}.\n"
        f"  Friday (story): kicker ≤{L['kicker']}, quote ≤{L['quote']} (the lesson in one line), subline ≤{L['subline']}.\n"
        f"  Saturday (question): question ≤{L['img_question']} (the client's question as they'd ask it), subline "
        f"≤{L['subline']} (the short answer).\n"
        f"Also theme: the week's thread in one line, ≤{L['theme']}.\n"
        "PHOTOS (code: what it shows):\n" + deck_photos.prompt_list() + "\n"
        'JSON: {"theme": "", "posts": [{"n": 1, "hook": "", "caption": "", "question": "", "hashtags": [""], '
        '"add": [""], "first_comment": "", "alt": "", "image": {}}]}'
    )


# ------------------------------------------------------------------ checks ----
def _t(v: Any, n: int) -> str:
    if isinstance(v, dict):
        v = v.get("text") or v.get("value") or ""
    return text(v, n)


def _para(v: Any, n: int) -> str:
    if isinstance(v, list):
        v = "\n\n".join(_t(x, 600) for x in v)
    s = str(v or "").replace("\r", "")
    s = "\n".join(" ".join(line.split()) for line in s.split("\n"))
    while "\n\n\n" in s:
        s = s.replace("\n\n\n", "\n\n")
    return s.strip()[:n].strip()


def _tags(v: Any) -> list[str]:
    if isinstance(v, str):
        v = re.split(r"[\s,]+", v)
    out: list[str] = []
    for x in as_list(v):
        tag = re.sub(r"[^0-9A-Za-z_]", "", str(x or "").lstrip("#"))[:40]
        if tag and len(tag) > 2 and tag.lower() not in {t.lower() for t in out}:
            out.append(tag)
    return out[:5]


def clean_image(kind: str, raw: Any, used: set, salt: int, topic: str) -> dict:
    r = as_dict(raw)
    L = LIMITS
    if kind == "photo":
        code = r.get("photo") if r.get("photo") in deck_photos.CODES and r.get("photo") not in used else ""
        code = code or deck_photos.pick(topic, used, salt=salt)
        used.add(code)
        img = {"kicker": _t(r.get("kicker"), L["kicker"]), "headline": _t(r.get("headline"), L["headline"]),
               "subline": _t(r.get("subline"), L["subline"]), "photo": code}
        if not img["headline"]:
            raise llm.LLMError("li_posts: photo image without a headline")
    elif kind == "myth":
        img = {"kicker": _t(r.get("kicker"), L["kicker"]), "myth": _t(r.get("myth"), L["myth"]), "fact": _t(r.get("fact"), L["fact"])}
        if not (img["myth"] and img["fact"]):
            raise llm.LLMError("li_posts: myth image incomplete")
    elif kind == "carousel":
        steps = []
        for s in as_list(r.get("steps"))[:5]:
            s = as_dict(s) if isinstance(s, dict) else {"title": s}
            st = {"title": _t(s.get("title"), L["step_title"]), "text": _t(s.get("text"), L["step_text"])}
            if st["title"]:
                steps.append(st)
        img = {"kicker": _t(r.get("kicker"), L["kicker"]), "title": _t(r.get("title"), L["title"]),
               "subtitle": _t(r.get("subtitle"), L["subline"]), "steps": steps, "takeaway": _t(r.get("takeaway"), L["takeaway"])}
        if len(steps) < 3 or not img["title"]:
            raise llm.LLMError("li_posts: carousel needs a title and 3-5 steps")
    elif kind == "steps":
        pts = [x for x in (_t(p, L["point"]) for p in as_list(r.get("points"))[:5]) if x]
        img = {"kicker": _t(r.get("kicker"), L["kicker"]), "title": _t(r.get("title"), L["title"]), "points": pts}
        if len(pts) < 3 or not img["title"]:
            raise llm.LLMError("li_posts: checklist needs a title and 3-5 points")
    elif kind == "quote":
        img = {"kicker": _t(r.get("kicker"), L["kicker"]), "quote": _t(r.get("quote"), L["quote"]),
               "subline": _t(r.get("subline"), L["subline"])}
        if not img["quote"]:
            raise llm.LLMError("li_posts: story image without a lesson")
    else:  # question
        img = {"kicker": _t(r.get("kicker"), L["kicker"]), "question": _t(r.get("question"), L["img_question"]),
               "subline": _t(r.get("subline"), L["subline"])}
        if not img["question"]:
            raise llm.LLMError("li_posts: question image without a question")
    return img


def clean_week(raw: Any, start: date, topic: str) -> dict:
    raw = as_dict(raw)
    got = {}
    for i, x in enumerate(as_list(raw.get("posts"))[:9]):
        if isinstance(x, dict):
            n = x.get("n") if isinstance(x.get("n"), int) and 1 <= x.get("n") <= 7 and x.get("n") not in got else i + 1
            if 1 <= n <= 7 and n not in got:
                got[n] = x
    if len(got) < 7:
        raise llm.LLMError(f"li_posts: {len(got)} posts, need 7")
    used: set = set()
    posts = []
    for d in DAYS:
        x = got[d["n"]]
        hook = no_selling(_t(x.get("hook"), LIMITS["hook"]))
        caption = no_selling(_para(x.get("caption") or x.get("text") or x.get("body"), LIMITS["caption"]))
        question = no_selling(_t(x.get("question"), LIMITS["question"]))
        if not hook or len(caption) < 200:
            raise llm.LLMError(f"li_posts: {d['day']} post too short after checks")
        posts.append({
            "n": d["n"], "day": d["day"], "date": (start + timedelta(days=d["n"] - 1)).isoformat(), "type": d["type"],
            "label": d["label"], "format": "document" if d["image"] == "carousel" else "image", "time": d["time"],
            "hook": hook, "caption": caption, "question": question, "hashtags": _tags(x.get("hashtags")),
            "add": [a for a in (_t(a, LIMITS["add"]) for a in as_list(x.get("add"))[:4]) if a],
            "first_comment": no_selling(_t(x.get("first_comment"), LIMITS["first_comment"])),
            "alt": _t(x.get("alt"), LIMITS["alt"]),
            "image_kind": d["image"], "image": clean_image(d["image"], x.get("image"), used, d["n"], f"{hook} {topic}"),
            "posted": False, "posted_at": None})
        for extra in ("Consulting", "SmallBusinessIndia", "BusinessGrowth"):    # at least three hashtags
            if len(posts[-1]["hashtags"]) >= 3:
                break
            if extra.lower() not in {t.lower() for t in posts[-1]["hashtags"]}:
                posts[-1]["hashtags"].append(extra)
    return strip_providers({"theme": _t(raw.get("theme"), LIMITS["theme"]), "posts": posts})


def full_text(p: dict) -> str:
    """The post exactly as it is pasted into LinkedIn: hook, caption, question, hashtags."""
    parts = [p["hook"], p["caption"]]
    if p.get("question"):
        parts.append(p["question"])
    if p.get("hashtags"):
        parts.append(" ".join(f"#{t}" for t in p["hashtags"]))
    return "\n\n".join(x for x in parts if x)


# ------------------------------------------------------------------ test mode ----
def fake_week(k: dict, target: str) -> dict:
    who = target or k.get("target_audience") or "owners of mid-sized manufacturers"
    niche = k.get("niche") or "operations improvement"
    body = ("Most owners notice it in the bank balance first. The orders are there, the team is busy, but the cash "
            "never seems to stay.\n\nThe cause is rarely sales. It is usually [one process] that nobody owns.\n\n"
            "In [year], at a [company type], we found [number]% of the margin leaking in exactly this place. Fixing "
            "it took [number] weeks, not a big project.\n\nHere is the check I run first: pick last month's ten "
            "biggest orders and trace where each one waited longest. The longest wait is where your money sits.\n\n"
            "Run it this week and you will know more than most reports will tell you.")
    images = {
        1: {"kicker": "What I keep seeing", "headline": f"Busy teams, empty bank: the hidden leak in {niche}", "subline": "The cause is rarely sales.", "photo": "ws02"},
        2: {"myth": "More sales will fix the cash problem.", "fact": "Most cash problems start inside the business, in one process nobody owns."},
        3: {"kicker": "Framework", "title": "The Concentration Risk Rule", "subtitle": f"Is it safe for {who} to expand?",
            "steps": [{"title": "List every revenue source", "text": "Clients, products or channels: one line each."},
                      {"title": "Work out each share", "text": "Source ÷ total revenue × 100."},
                      {"title": "Read the zone", "text": "20% or less green, up to 40% orange, above 40% red."},
                      {"title": "Act on red first", "text": "Bring the biggest share down before you expand."}],
            "takeaway": "Expand on many legs, not one."},
        4: {"kicker": "Run this today", "title": "Is your margin leaking?", "points": ["Do you know your top 3 costs this month?", "Does one person own each order end to end?", "Are discounts approved by one person?", "Do you review wastage every week?"]},
        5: {"kicker": "A lesson from my career", "quote": "The problem you are paid to fix is rarely the problem you are told about.", "subline": "From [year] at a [company type]."},
        6: {"question": "Should I hire more salespeople to grow?", "subline": "Not before you know why today's leads don't convert."},
        7: {"kicker": "My view", "headline": f"What the next 2 years mean for {who}", "subline": "Owners who measure weekly will win.", "photo": "of01"},
    }
    posts = [{"n": d["n"], "hook": f"{d['label']}: what {who} miss about {niche}", "caption": body,
              "question": "What would you add from your own business?", "hashtags": ["SmallBusinessIndia", "Operations", "MSME", "Consulting"],
              "add": ["Replace [number] with a figure from your own work", "Name the kind of company, not the company"],
              "first_comment": "If you run the check, note the longest wait: it is a good place to start.",
              "alt": f"Text card: {d['label']}", "image": images[d["n"]]} for d in DAYS]
    return {"theme": f"Where the money really goes in {niche}", "posts": posts}


# ------------------------------------------------------------------ routes ----
def _pub(d: dict) -> dict:
    posts = []
    for p in d.get("posts") or []:
        base = f"/api/li-posts/{d['_id']}"
        files = {"image": f"{base}/image/{p['n']}.png?v={iso(d.get('updated_at') or d['at'])}"}
        if p["image_kind"] == "carousel":
            files["pdf"] = f"{base}/carousel.pdf?v={iso(d.get('updated_at') or d['at'])}"
        posts.append({**p, "text": full_text(p), "files": files})
    return {"id": d["_id"], "niche": d.get("niche"), "target": d.get("target"), "start_date": d.get("start_date"),
            "theme": d.get("theme"), "posts": posts, "posted": sum(1 for p in posts if p.get("posted")),
            "zip": f"/api/li-posts/{d['_id']}/images.zip", "at": iso(d["at"])}


async def _niche_line(k: dict) -> str:
    return k.get("consultant_title") or k.get("niche") or ""


@router.get("")
async def state(user: dict = Depends(user_dep())):
    uid = str(user["_id"])
    k = await knowledge(db(), user)
    w = await db().li_weeks.find_one({"user_id": uid}, sort=[("at", -1)])
    return {"niche": k.get("niche") or None, "target": k.get("target_audience") or "",
            "title": k.get("consultant_title") or "", "week": _pub(w) if w else None, "days": DAYS}


class WeekIn(BaseModel):
    target: str = Field("", max_length=200)
    focus: str = Field("", max_length=200)


@router.post("")
async def make_week(body: WeekIn, user: dict = Depends(user_dep())):
    """A week of posts for this niche. Counts one `li_week` go; any failure gives it back."""
    uid = str(user["_id"])
    k = await knowledge(db(), user)
    who = body.target.strip() or k.get("target_audience") or ""
    if not (k.get("niche") or who):
        raise InvalidInput("Find your niche in Niche Snapshot first, or tell us who you want as clients.", code="target")
    start = week_start()
    topic = f"{k.get('niche', '')} {who} {body.focus}"

    async def work(plan: str):
        raw = await llm.complete_json(task="li_posts", system=SYSTEM, prompt=build_prompt(k, who, body.focus.strip(), start),
                                      fake=lambda: fake_week(k, who), model="fast", max_tokens=7000, timeout=150,
                                      queue_wait=WEBINAR_QUEUE_WAIT)
        out = clean_week(raw, start, topic)
        now = utcnow()
        doc = {"_id": uuid.uuid4().hex, "user_id": uid, "niche": await _niche_line(k), "target": who,
               "focus": body.focus.strip(), "start_date": start.isoformat(), **out, "at": now, "updated_at": now}
        await db().li_weeks.insert_one(doc)
        await events.track(db(), "li_week_made", user_id=uid)
        return _pub(doc)
    return await run_metered(db(), user, "li_week", work, access="li_posts", retry=True)


async def _mine(week_id: str, user: dict) -> dict:
    w = await db().li_weeks.find_one({"_id": week_id, "user_id": str(user["_id"])})
    if not w:
        raise NotFound("Week not found.")
    return w


class PostEdit(BaseModel):
    hook: Optional[str] = Field(None, max_length=LIMITS["hook"])
    caption: Optional[str] = Field(None, max_length=LIMITS["caption"])
    question: Optional[str] = Field(None, max_length=LIMITS["question"])
    hashtags: Optional[list[str]] = Field(None, max_length=8)
    posted: Optional[bool] = None


@router.patch("/{week_id}/posts/{n}")
async def edit_post(week_id: str, n: int, body: PostEdit, user: dict = Depends(user_dep())):
    """The member's own changes (free): the words, the hashtags, or ticking a post as posted."""
    w = await _mine(week_id, user)
    if n not in BY_N:
        raise NotFound("No such day.")
    sets: dict = {}
    if body.hook is not None:
        if not body.hook.strip():
            raise InvalidInput("The first line can't be empty.", code="hook")
        sets["hook"] = " ".join(body.hook.split())
    if body.caption is not None:
        cap = _para(body.caption, LIMITS["caption"])
        if len(cap) < 20:
            raise InvalidInput("The post is too short.", code="caption")
        sets["caption"] = cap
    if body.question is not None:
        sets["question"] = " ".join(body.question.split())
    if body.hashtags is not None:
        sets["hashtags"] = _tags(body.hashtags)
    if body.posted is not None:
        sets["posted"], sets["posted_at"] = body.posted, (utcnow() if body.posted else None)
    if not sets:
        return _pub(w)
    await db().li_weeks.update_one({"_id": week_id, "posts.n": n},
                                   {"$set": {**{f"posts.$.{k}": v for k, v in sets.items()}, "updated_at": utcnow()}})
    return _pub(await db().li_weeks.find_one({"_id": week_id}))


@router.post("/{week_id}/posts/{n}/copied")
async def copied(week_id: str, n: int, user: dict = Depends(user_dep())):
    await _mine(week_id, user)
    await events.track(db(), "li_post_copied", user_id=str(user["_id"]), props={"day": n})
    return {"ok": True}


async def _image_bytes(w: dict, p: dict, owner_name: str) -> bytes:
    kind = p["image_kind"]
    img = p["image"]
    seed = w["user_id"]
    niche = w.get("niche") or ""
    if kind == "carousel":
        return post_images.render("slide", post_images.carousel_pages(img)[0], name=owner_name, niche=niche, seed=seed,
                                  page=(1, len(post_images.carousel_pages(img))))
    photo = await deck_photos.get(db(), img["photo"]) if kind == "photo" else None
    return post_images.render(kind, img, name=owner_name, niche=niche, seed=seed, photo=photo)


def _file(data: bytes, media: str, filename: str, download: bool) -> Response:
    disp = "attachment" if download else "inline"
    return Response(data, media_type=media, headers={
        "Content-Disposition": f"{disp}; filename=\"{filename.encode('ascii', 'ignore').decode()}\"; filename*=UTF-8''{quote(filename)}",
        "Cache-Control": "private, max-age=86400"})


def _fname(w: dict, p: dict, ext: str) -> str:
    return f"LinkedIn post {p['n']} - {p['day']} {p['date']}.{ext}"


@router.get("/{week_id}/image/{n}.png")
async def image(week_id: str, n: int, download: bool = False, user: dict = Depends(user_dep())):
    w = await _mine(week_id, user)
    p = next((x for x in w["posts"] if x["n"] == n), None)
    if not p:
        raise NotFound("No such day.")
    return _file(await _image_bytes(w, p, user.get("name") or ""), "image/png", _fname(w, p, "png"), download)


@router.get("/{week_id}/carousel.pdf")
async def carousel(week_id: str, download: bool = True, user: dict = Depends(user_dep())):
    w = await _mine(week_id, user)
    p = next((x for x in w["posts"] if x["image_kind"] == "carousel"), None)
    if not p:
        raise NotFound("This week has no carousel.")
    data = post_images.carousel_pdf(p["image"], name=user.get("name") or "", niche=w.get("niche") or "", seed=w["user_id"])
    return _file(data, "application/pdf", _fname(w, p, "pdf"), download)


@router.get("/{week_id}/images.zip")
async def all_images(week_id: str, user: dict = Depends(user_dep())):
    """Every picture of the week, the carousel PDF and the post texts, in one download."""
    w = await _mine(week_id, user)
    name = user.get("name") or ""
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        for p in w["posts"]:
            z.writestr(_fname(w, p, "png"), await _image_bytes(w, p, name))
            if p["image_kind"] == "carousel":
                z.writestr(_fname(w, p, "pdf"), post_images.carousel_pdf(p["image"], name=name, niche=w.get("niche") or "",
                                                                         seed=w["user_id"]))
        texts = []
        for p in w["posts"]:
            texts.append(f"===== {p['day']} {p['date']} · {p['label']} · post at {p['time']} =====\n\n{full_text(p)}\n\n"
                         f"First comment: {p.get('first_comment', '')}\nImage alt text: {p.get('alt', '')}\n"
                         + "".join(f"Add: {a}\n" for a in p.get("add") or []))
        z.writestr("Posts.txt", "\n\n".join(texts))
    return _file(buf.getvalue(), "application/zip", f"LinkedIn posts week of {w['start_date']}.zip", True)


async def latest_week(d, uid: str) -> Optional[dict]:
    """For Plan of Action and the coach view: the latest week, short."""
    w = await d.li_weeks.find_one({"user_id": uid}, sort=[("at", -1)])
    if not w:
        return None
    return {"id": w["_id"], "theme": w.get("theme"), "start_date": w.get("start_date"), "posts": len(w.get("posts") or []),
            "posted": sum(1 for p in w.get("posts") or [] if p.get("posted")),
            "best_hook": (w.get("posts") or [{}])[0].get("hook", ""), "at": w["at"]}
