"""Plan of Action: one plan in the member's name, built from everything they did on the Desk, on screen and as a PDF.

1. What you have now   Readiness Score, niche, solved cases and proposals, LinkedIn score, income goal, LinkedIn posts,
                       Meeting Brief. Anything skipped shows as "Still to do": the plan never breaks on a gap.
2. What comes next     the pieces of a launch-ready practice: a full Niche Blueprint (value proposition and elevator
                       pitch), their own framework, a deck and a website, LinkedIn rebuilt, their first book, pricing
                       and a sales funnel. Each with why it matters for them and the first step.
3. In what order       those pieces as numbered steps with a time for each.

The AI writes parts 2 and 3 for this member. If the AI is busy or fails, the plan is still made from a fixed version
(the whole room generates it in the same five minutes), so it always comes out.

plans_of_action {_id, user_id, name, have: [item], next: [piece], steps: [step], summary, ai, at}
Meter `poa` (opened by the free `plan_of_action` feature). Coaches open an attendee's plan from the coach area.
"""
from __future__ import annotations

import uuid
from datetime import date
from io import BytesIO
from typing import Any, Optional
from urllib.parse import quote
from xml.sax.saxutils import escape

from fastapi import APIRouter, Depends
from fastapi.responses import Response

import indexes
import llm
from core.deps import user_dep
from core.errors import Forbidden, NotFound
from growth import events
from growth.clock import IST, utcnow
from state import db
from util import inr, iso

from .common import NO_VENDOR, as_dict, as_list, run_metered, strip_providers, text
from .knowledge import knowledge

router = APIRouter(tags=["plan-of-action"])
indexes.register("plans_of_action", [("user_id", 1), ("at", -1)])
events.register("plan_of_action_made", "Plan of Action generated (props.done: items done of 7)")

TODO = "Still to do"
FW_NAMES = {"market-fit": "Market Fit", "concentration-risk": "Concentration Risk Rule", "growth-compass": "Growth Compass"}

# What comes next: the pieces of a launch-ready practice, in the default order, with the default time for each.
PIECES = [
    {"key": "blueprint", "title": "Your full Niche Blueprint", "when": "Week 1",
     "why": "Everything else is written from it: who you help, the result, your value proposition and your elevator pitch.",
     "first": "Write your value proposition: I help [who] achieve [result] by solving [problem]. Say it out loud ten times."},
    {"key": "linkedin", "title": "Your LinkedIn, rebuilt", "when": "Week 2",
     "why": "It is where an owner checks you before saying yes to a call.",
     "first": "Change your headline to your value proposition and rewrite the first two lines of your About section."},
    {"key": "framework", "title": "Your own framework", "when": "Weeks 2-3",
     "why": "A named method makes you the expert with a way of working, not one more person with experience.",
     "first": "Write down the 3-5 steps you always follow when you fix this problem, and give the method a name."},
    {"key": "pricing", "title": "Your pricing", "when": "Week 3",
     "why": "A clear fee you can say without dropping it is the difference between a chat and a client.",
     "first": "Pick the fee for your first project from your Goal Map and practise saying it."},
    {"key": "deck", "title": "Your client deck", "when": "Week 4",
     "why": "Ten slides that walk an owner from their problem to your way of fixing it make the first meeting easy.",
     "first": "Turn one solved case into a deck: the problem, the framework, what you found, the next step."},
    {"key": "website", "title": "Your website", "when": "Week 4",
     "why": "A simple site gives your posts and your messages somewhere to point, and makes you look established.",
     "first": "Write the home page headline from your value proposition."},
    {"key": "funnel", "title": "Your sales funnel", "when": "Weeks 5-6",
     "why": "A steady way from a post to a conversation to a proposal brings clients every month, not by luck.",
     "first": "List 20 people in your network who run or manage a business like your ideal client's."},
    {"key": "book", "title": "Your first book", "when": "Months 2-4",
     "why": "A short book on your niche is the strongest proof of expertise you can hand an owner.",
     "first": "Write the ten questions owners in your niche ask most: those are your chapters."},
]
PIECE_KEYS = [p["key"] for p in PIECES]
BY_KEY = {p["key"]: p for p in PIECES}


# ------------------------------------------------------------------ part 1: what you have now ----
async def gather(d, user: dict) -> dict:
    """Everything the member made today, each item done or "Still to do". Never raises on a missing piece."""
    from .li_posts import latest_week
    from .linkedin_review import latest_linkedin
    from .start import goal_map
    uid = str(user["_id"])
    items: list[dict] = []

    def add(key, label, value=None, detail="", link=""):
        items.append({"key": key, "label": label, "done": value is not None, "value": value if value is not None else TODO,
                      "detail": detail, "link": link})

    r = await d.readiness.find_one({"user_id": uid}, sort=[("at", -1)])
    add("readiness", "Readiness Score", f"{r['total']} / 60" if r else None, (r or {}).get("band", ""), "/app/readiness")

    snap = await d.snapshots.find_one({"user_id": uid}, sort=[("at", -1)])
    opt = None
    if snap and snap.get("options"):
        ch = snap.get("chosen")
        opt = snap["options"][ch] if isinstance(ch, int) and 0 <= ch < len(snap["options"]) else snap["options"][0]
    add("niche", "Your niche", (opt or {}).get("niche") or None if opt else None,
        f"For {opt['who']}" if opt and opt.get("who") else "", "/app/start")

    cases = []
    async for f in d.fw_responses.find({"user_id": uid}):
        if f.get("grade") is None:
            continue
        base = f.get("key") or f["_id"].split(":")[1]
        name = FW_NAMES.get(base, base) + (" (your own client)" if f.get("own") else "")
        cases.append({"name": name, "proposal": bool(f.get("proposal") or f.get("proposals_made"))})
    props = sum(1 for c in cases if c["proposal"])
    add("cases", "Solved cases and proposals",
        f"{len(cases)} solved, {props} proposal{'s' if props != 1 else ''}" if cases else None,
        ", ".join(c["name"] for c in cases), "/app/cases")

    li = await latest_linkedin(d, uid)
    add("linkedin", "LinkedIn score", f"{li['score']} / 100" if li and li.get("score") is not None else None,
        (li or {}).get("verdict") or "", "/app/linkedin")

    g = await d.goals.find_one({"_id": uid})
    gm = goal_map(g) if g else None
    add("goal", "Income goal", f"{inr(g['monthly_goal_inr'])} a month" if g else None,
        f"{gm['clients_per_month']} client{'s' if gm['clients_per_month'] != 1 else ''} a month at {inr(g['fee_inr'])} each" if gm else "",
        "/app/goal-map")

    w = await latest_week(d, uid)
    week_of = date.fromisoformat(w["start_date"]).strftime("%-d %b") if w and w.get("start_date") else ""
    add("posts", "LinkedIn posts", f"{w['posts']} posts for the week of {week_of}" if w else None,
        w["theme"] or "" if w else "", "/app/linkedin-posts")

    b = await d.briefs.find_one({"user_id": uid}, sort=[("at", -1)])
    add("brief", "Meeting Brief", (b.get("input") or {}).get("company") if b else None, "", "/app/brief")
    return {"items": items, "done": sum(1 for i in items if i["done"]), "niche": (opt or {}).get("niche") or "",
            "who": (opt or {}).get("who") or "", "goal": gm, "readiness": r}


# ------------------------------------------------------------------ parts 2 and 3: the AI ----
SYSTEM = (
    "You are Akshat Dani's senior coach. You help experienced Indian professionals, mostly still in jobs, build a "
    "consulting practice alongside their work. You write a member's Plan of Action at the end of a one-day event: "
    "specific to their niche and what they did today, warm, direct, practical. Plain Indian business English, second "
    "person, no buzzwords, no hype, no emojis. Never invent achievements, clients or numbers: use only what is "
    "given. " + NO_VENDOR
)


def plan_prompt(name: str, have: dict, k: dict) -> str:
    rows = "\n".join(f"- {i['label']}: {i['value']}{(' (' + i['detail'] + ')') if i['detail'] else ''}" for i in have["items"])
    pieces = "\n".join(f"- {p['key']}: {p['title']}" for p in PIECES)
    return (
        f"MEMBER: {name or 'the member'}\nWHAT THEY HAVE NOW (from the Desk today):\n{rows}\n"
        f"Value proposition so far: {k.get('value_proposition') or 'not written yet'}\n\n"
        "Write their Plan of Action.\n"
        "summary: 2-3 sentences: where they stand today and the one thing that matters most next (≤500 characters).\n"
        f"next: for EACH of these 8 pieces, why it matters for THIS member and their niche (≤220) and the first step "
        f"they take, concrete enough to do this week (≤220):\n{pieces}\n"
        "Anything they skipped today (Still to do) is part of the first steps where it fits.\n"
        "order: the 8 piece keys in the order they should build them, each with when (like 'Week 1', 'Weeks 2-3', "
        "'Months 2-4'; the whole plan within 4 months, at 5-6 hours a week alongside a job) and one line on what done "
        "looks like (≤160).\n"
        'JSON: {"summary": "", "next": [{"key": "", "why": "", "first": ""}], "order": [{"key": "", "when": "", "done": ""}]}'
    )


def default_plan(have: dict) -> dict:
    """The plan without AI: still specific where it can be (the niche, the goal)."""
    niche = have.get("niche")
    goal = have.get("goal")
    s = (f"You start with a clear niche: {niche}. " if niche else "Your first job is to settle your niche in Niche Snapshot. ")
    if goal:
        s += f"Your goal of {inr(goal['monthly_goal_inr'])} a month means {goal['clients_per_month']} client(s) at {inr(goal['fee_inr'])}. "
    s += "Build the pieces below in order, a few hours a week alongside your job."
    return {"summary": s,
            "next": [{"key": p["key"], "why": p["why"], "first": p["first"]} for p in PIECES],
            "order": [{"key": p["key"], "when": p["when"], "done": ""} for p in PIECES]}


def clean_plan(raw: Any) -> dict:
    raw = as_dict(raw)
    nxt = {}
    for x in as_list(raw.get("next")):
        x = as_dict(x)
        k = str(x.get("key") or "").strip().lower()
        if k in BY_KEY and k not in nxt and text(x.get("why"), 260) and text(x.get("first"), 260):
            nxt[k] = {"key": k, "why": text(x.get("why"), 260), "first": text(x.get("first"), 260)}
    order, seen = [], set()
    for x in as_list(raw.get("order")):
        x = as_dict(x) if isinstance(x, dict) else {"key": x}
        k = str(x.get("key") or "").strip().lower()
        if k in BY_KEY and k not in seen:
            seen.add(k)
            order.append({"key": k, "when": text(x.get("when"), 30) or BY_KEY[k]["when"], "done": text(x.get("done"), 180)})
    if len(nxt) < 6 or len(order) < 6:
        raise llm.LLMError(f"plan_of_action: incomplete ({len(nxt)} pieces, {len(order)} steps)")
    for p in PIECES:                                        # anything the AI left out, from the fixed version
        nxt.setdefault(p["key"], {"key": p["key"], "why": p["why"], "first": p["first"]})
        if p["key"] not in seen:
            order.append({"key": p["key"], "when": p["when"], "done": ""})
    return strip_providers({"summary": text(raw.get("summary"), 600), "next": [nxt[k] for k in PIECE_KEYS], "order": order})


def assemble(have: dict, p: dict) -> dict:
    nxt = [{**BY_KEY[x["key"]], **x} for x in p["next"]]
    for x in nxt:
        x.pop("when", None)
    steps = [{"n": i + 1, "key": o["key"], "title": BY_KEY[o["key"]]["title"], "when": o["when"],
              "do": next(x["first"] for x in p["next"] if x["key"] == o["key"]), "done": o.get("done", "")}
             for i, o in enumerate(p["order"])]
    return {"summary": p["summary"], "have": have["items"], "next": nxt, "steps": steps}


# ------------------------------------------------------------------ the PDF ----
def plan_pdf(doc: dict, brand: str) -> bytes:
    from reportlab.lib import colors
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.styles import ParagraphStyle
    from reportlab.lib.units import mm
    from reportlab.platypus import KeepTogether, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

    from .coaching.direction_pdf import SB, B, R, _fonts
    _fonts()
    INK, GREY, GOLD, LINE = colors.HexColor("#14213D"), colors.HexColor("#5B6475"), colors.HexColor("#B7862B"), colors.HexColor("#E3E6EC")

    def st(size=10.5, font=R, color=INK, lead=None, **kw):
        return ParagraphStyle(f"s{size}{font}", fontName=font, fontSize=size, leading=lead or size * 1.45, textColor=color, **kw)
    E = lambda s: escape(str(s or ""))  # noqa: E731
    buf = BytesIO()
    pdf = SimpleDocTemplate(buf, pagesize=A4, leftMargin=18 * mm, rightMargin=18 * mm, topMargin=16 * mm, bottomMargin=16 * mm,
                            title=f"Plan of Action - {doc.get('name') or ''}", author=brand)
    at = doc["at"].astimezone(IST).strftime("%d %B %Y") if hasattr(doc.get("at"), "astimezone") else ""
    f: list = [Paragraph(E(brand).upper(), st(8.5, SB, GOLD)), Spacer(1, 4),
               Paragraph("Plan of Action", st(24, B, INK, 30)),
               Paragraph(f"{E(doc.get('name'))}{' · ' + E(at) if at else ''}", st(11, R, GREY)), Spacer(1, 10)]
    if doc.get("summary"):
        f += [Paragraph(E(doc["summary"]), st(11.5, R, INK, 17)), Spacer(1, 12)]

    def head(n, t):
        return [Spacer(1, 6), Paragraph(f"<font color='#B7862B'>{n}</font>&nbsp;&nbsp;{E(t)}", st(14, B, INK, 19)), Spacer(1, 6)]

    f += head("1", "What you have now")
    rows = []
    for i in doc["have"]:
        val = f"<font color='#9AA1AE'>{TODO}</font>" if not i["done"] else f"<b>{E(i['value'])}</b>"
        det = f"<br/><font size='8.8' color='#5B6475'>{E(i['detail'])}</font>" if i.get("detail") and i["done"] else ""
        rows.append([Paragraph(E(i["label"]), st(9.8, SB, GREY)), Paragraph(val + det, st(10.2, R, INK))])
    t = Table(rows, colWidths=[50 * mm, None])
    t.setStyle(TableStyle([("VALIGN", (0, 0), (-1, -1), "TOP"), ("LINEBELOW", (0, 0), (-1, -1), 0.5, LINE),
                           ("TOPPADDING", (0, 0), (-1, -1), 5), ("BOTTOMPADDING", (0, 0), (-1, -1), 6)]))
    f += [t, Spacer(1, 10)]

    f += head("2", "What comes next")
    for x in doc["next"]:
        f.append(KeepTogether([Paragraph(E(x["title"]), st(11, B, INK)),
                               Paragraph(E(x["why"]), st(10, R, INK)),
                               Paragraph(f"<b>First step:</b> {E(x['first'])}", st(10, R, GREY)), Spacer(1, 7)]))

    f += head("3", "In what order")
    rows = [[Paragraph(f"<b>{s['n']}</b>", st(12, B, GOLD)),
             Paragraph(f"<b>{E(s['title'])}</b><br/>{E(s['do'])}" + (f"<br/><font color='#5B6475'>Done when: {E(s['done'])}</font>" if s.get("done") else ""), st(10, R, INK)),
             Paragraph(E(s["when"]), st(9.6, SB, GREY))] for s in doc["steps"]]
    t = Table(rows, colWidths=[10 * mm, None, 28 * mm])
    t.setStyle(TableStyle([("VALIGN", (0, 0), (-1, -1), "TOP"), ("LINEBELOW", (0, 0), (-1, -1), 0.5, LINE),
                           ("TOPPADDING", (0, 0), (-1, -1), 6), ("BOTTOMPADDING", (0, 0), (-1, -1), 7)]))
    f.append(t)
    pdf.build(f)
    return buf.getvalue()


# ------------------------------------------------------------------ routes ----
def _pub(d: dict) -> dict:
    return {"id": d["_id"], "name": d.get("name"), "summary": d.get("summary"), "have": d["have"], "next": d["next"],
            "steps": d["steps"], "ai": d.get("ai", False), "pdf": f"/api/plan-of-action/{d['_id']}.pdf", "at": iso(d["at"])}


@router.get("/plan-of-action")
async def state(user: dict = Depends(user_dep())):
    uid = str(user["_id"])
    have = await gather(db(), user)
    p = await db().plans_of_action.find_one({"user_id": uid}, sort=[("at", -1)])
    return {"have": have["items"], "done": have["done"], "plan": _pub(p) if p else None}


@router.post("/plan-of-action")
async def make(user: dict = Depends(user_dep())):
    """Generate the plan. Counts one `poa` go. Always comes out: the fixed version stands in if the AI can't answer."""
    uid = str(user["_id"])
    k = await knowledge(db(), user)
    have = await gather(db(), user)
    name = user.get("name") or ""

    async def work(plan: str):
        ai = True
        try:
            p = clean_plan(await llm.complete_json(task="plan_of_action", system=SYSTEM, prompt=plan_prompt(name, have, k),
                                                   fake=lambda: default_plan(have), model="fast", max_tokens=2600,
                                                   timeout=90, queue_wait=45))
        except llm.LLMError:
            p, ai = default_plan(have), False
        doc = {"_id": uuid.uuid4().hex, "user_id": uid, "name": name, **assemble(have, p), "ai": ai, "at": utcnow()}
        await db().plans_of_action.insert_one(doc)
        await events.track(db(), "plan_of_action_made", user_id=uid, props={"done": have["done"]})
        return _pub(doc)
    return await run_metered(db(), user, "poa", work, access="plan_of_action", retry=True)


def _pdf_response(doc: dict) -> Response:
    from core.settings import settings
    data = plan_pdf(doc, settings.brand_name)
    fn = f"Plan of Action - {doc.get('name') or 'me'}.pdf"
    return Response(data, media_type="application/pdf", headers={
        "Content-Disposition": f"attachment; filename=\"{fn.encode('ascii', 'ignore').decode()}\"; filename*=UTF-8''{quote(fn)}",
        "Cache-Control": "no-store"})


@router.get("/plan-of-action/{plan_id}.pdf")
async def pdf(plan_id: str, user: dict = Depends(user_dep())):
    d = await db().plans_of_action.find_one({"_id": plan_id, "user_id": str(user["_id"])})
    if not d:
        raise NotFound("Plan not found.")
    return _pdf_response(d)


async def _coach_reach(viewer: dict, user_id: str) -> None:
    """Admin: anyone. A coach: only their own attendees (the coach area's own rule)."""
    if (viewer.get("role") or "user") not in ("coach", "admin"):
        raise Forbidden("For coaches only.", code="coach_only")
    from .coaching.service import CoachingService
    await CoachingService()._attendee_for(viewer, user_id)


@router.get("/coach/attendees/{user_id}/plan-of-action")
async def coach_view(user_id: str, viewer: dict = Depends(user_dep())):
    """A coach (their own attendees) or admin opens an attendee's latest Plan of Action before the call."""
    await _coach_reach(viewer, user_id)
    d = await db().plans_of_action.find_one({"user_id": user_id}, sort=[("at", -1)])
    return {"plan": _pub(d) | {"pdf": f"/api/coach/attendees/{user_id}/plan-of-action.pdf"} if d else None}


@router.get("/coach/attendees/{user_id}/plan-of-action.pdf")
async def coach_pdf(user_id: str, viewer: dict = Depends(user_dep())):
    await _coach_reach(viewer, user_id)
    d = await db().plans_of_action.find_one({"user_id": user_id}, sort=[("at", -1)])
    if not d:
        raise NotFound("No Plan of Action yet.")
    return _pdf_response(d)


async def latest_plan_time(d, uid: str) -> Optional[str]:
    p = await d.plans_of_action.find_one({"user_id": uid}, sort=[("at", -1)], projection={"at": 1})
    return iso(p["at"]) if p else None
