"""Saved answers → pictures. Every fact and number comes from the person's own answers; nothing here uses AI."""
from __future__ import annotations

import hashlib
from typing import Optional

from util import inr

from ..readiness import KEYS, SKILLS
from ..start import goal_map

# What usually stands between a professional and their first clients. `skill` is the Readiness skill that measures it,
# `have` the questionnaire ticks that show it is in place, `part` the piece of the program that works on it
# (the names and lines of frontend/src/lib/features.js; all in L1).
GAPS = [
    {"key": "diagnosis", "skill": "diagnosis", "have": ("diagnose",), "label": "A way to diagnose", "detail": "Find the real problem behind what an owner says", "icon": "search",
     "part": "Action Hub tools", "gives": "Akshat's tools for your niche, frameworks, pitch and LinkedIn."},
    {"key": "offer", "skill": "offer", "have": (), "label": "A clear offer", "detail": "One line an owner understands and wants", "icon": "badge-check",
     "part": "Offer Card", "gives": "Your one-page offer: who you help, the result, the price."},
    {"key": "clients", "skill": "acquisition", "have": ("first_clients", "conversation"), "label": "Client conversations", "detail": "Talk to people who could pay you", "icon": "messages-square",
     "part": "Pitch Practice", "gives": "Practise your pitch out loud and get feedback."},
    {"key": "pricing", "skill": "pricing", "have": ("fee",), "label": "A confident fee", "detail": "Say your price without dropping it", "icon": "indian-rupee",
     "part": "Group calls with Akshat", "gives": "Two live group calls a month to bring your questions to."},
    {"key": "delivery", "skill": "delivery", "have": ("proposal",), "label": "Proof you can deliver", "detail": "A worked project you can show", "icon": "clipboard-check",
     "part": "Portfolio Project", "gives": "A project a month that becomes a case study."},
    {"key": "visibility", "skill": "visibility", "have": ("linkedin", "website_deck"), "label": "Being known for it", "detail": "Owners find you and see your work", "icon": "megaphone",
     "part": "Career Story Bank", "gives": "A story a week from your career, turned into proof for clients."},
]
SITUATION = {"job": "In a full-time job", "retired": "Retired or about to retire", "between": "Between jobs", "consulting": "Already consulting", "business": "Running my own business"}
YEARS = {"under_10": "under 10 years of experience", "10_15": "10 to 15 years of experience", "15_25": "15 to 25 years of experience", "25_plus": "25+ years of experience"}
INCOME = {"50k_1l": "₹50,000 to ₹1 lakh a month", "1l_2l": "₹1 lakh to ₹2 lakh a month", "2l_5l": "₹2 lakh to ₹5 lakh a month", "5l_plus": "₹5 lakh+ a month"}
DEFAULT_METHOD = {
    "family": "steps", "title": "How I Work", "note": "A starting point. Change the steps to the way you work.",
    "items": [{"label": "Listen", "detail": "Meet the owner and hear the problem", "icon": "ear"}, {"label": "Diagnose", "detail": "Find the real cause in the numbers", "icon": "search"},
              {"label": "Agree the plan", "detail": "A few priorities, in order", "icon": "clipboard-list"}, {"label": "Fix it together", "detail": "Work through it with the team", "icon": "wrench"},
              {"label": "Check the result", "detail": "Compare with where they started", "icon": "chart-line"}]}


def cut(s: str, n: int) -> str:
    """Starts with a capital, and is cut at a whole word, so a long answer never ends in the middle of one."""
    s = " ".join((s or "").split())
    s = s[:1].upper() + s[1:]
    if len(s) <= n:
        return s
    return s[:n - 1].rsplit(" ", 1)[0].rstrip(",;:.") + "…"


def facts(o: dict) -> str:
    return "\n".join(f"{k}: {o[f]}" for k, f in (("Niche", "niche"), ("Clients", "who"), ("Problem", "problem"), ("Result", "result")) if o.get(f))


def method_key(uid: str, o: dict) -> str:
    """A method belongs to a person and the niche it was written for."""
    return f"{uid}:{hashlib.sha256(facts(o).encode()).hexdigest()[:16]}"


def _picture(key: str, kicker: str, say: str, family: str, layout: str, shape: str, data: dict) -> dict:
    return {"key": key, "kicker": kicker, "say": say, "visual": {"family": family, "layout": layout, "shape": shape, "data": data}}


def _item(label: str, detail: str, icon: str, value: str = "") -> dict:
    return {"label": label, "detail": detail, "icon": icon, "value": value}


def who(o: dict, name: str) -> dict:
    rows = [_item("Who I help", cut(o.get("who") or o["niche"], 110), "users")]
    if o.get("problem"):
        rows.append(_item("The problem I solve", cut(o["problem"], 110), "triangle-alert"))
    if o.get("result"):
        rows.append(_item("The result they get", cut(o["result"], 110), "trophy"))
    if len(rows) < 2:
        rows.append(_item("What I do", cut(o["niche"], 110), "target"))
    return _picture("who", "Who you help", "This is the consultant you decided to be today.", "list", "columns", "items",
                    {"title": cut(o.get("title") or o["niche"], 88), "note": cut(name, 80), "centre": "", "before": "", "after": "", "items": rows})


def today(r: dict) -> dict:
    s = r["scores"]
    best = max(SKILLS, key=lambda k: s[k["key"]])
    low = min(SKILLS, key=lambda k: s[k["key"]])
    level = s[best["key"]] == s[low["key"]]
    say = "Your six skills are level. Lifting any one of them moves you forward." if level else f"Your strongest skill is {best['name'].lower()}. The one to work on first is {low['name'].lower()}."
    return _picture("today", "Where you stand today", say, "chart", "radar", "chart",
                    {"title": "Where I Stand Today", "note": f"{r['total']} out of 60 on the six skills of a consultant", "unit": "out of 10",
                     "labels": [k["name"] for k in SKILLS], "series": [{"name": "Today", "values": [s[k] for k in KEYS]}]})


def numbers(g: dict) -> dict:
    m = goal_map(g)
    n = m["clients_per_month"]
    return _picture("numbers", "Your numbers", f"About {m['conversations_per_week']} conversation{'s' if m['conversations_per_week'] != 1 else ''} a week. That is what the goal comes down to.", "funnel", "funnel", "items",
                    {"title": f"{inr(g['monthly_goal_inr'])} a Month", "note": "An estimate from my own numbers, not a promise of income", "centre": "", "before": "", "after": "", "items": [
                        _item("Conversations", "with people who could need you", "messages-square", str(m["conversations_per_month"])),
                        _item("Discovery calls", f"1 for every {g['calls_per_lead']} conversations" if g["calls_per_lead"] > 1 else "1 for every conversation", "phone", str(m["discovery_calls_per_month"])),
                        _item("Client" if n == 1 else "Clients", f"at {inr(g['fee_inr'])} each a month", "handshake", str(n))]})


def method(data: dict) -> dict:
    return _picture("method", "How you work", "This is what you can walk an owner through in your first meeting.", "steps", "stairs", "items", data)


def gaps(r: Optional[dict], have: Optional[list]) -> list[dict]:
    """The 2 to 4 biggest gaps, in the order they are built. Low skill scores and pieces not in place yet count."""
    def weight(g: dict) -> float:
        w = 10 - (r["scores"].get(g["skill"], 5) if r else 5)
        if have is not None and g["have"] and not any(h in have for h in g["have"]):
            w += 3
        return w
    ranked = sorted(GAPS, key=lambda g: (-weight(g), GAPS.index(g)))
    pick = [g for n, g in enumerate(ranked) if n < 2 or (n < 4 and weight(g) >= 4)]
    return [g for g in GAPS if g in pick]


def bridge(q: Optional[dict], g: Optional[dict], picked: list[dict]) -> dict:
    a = q or {}
    now = ", ".join(x for x in (SITUATION.get(a.get("situation")), YEARS.get(a.get("experience"))) if x) or "My experience, and no consulting practice yet"
    if g:
        n = goal_map(g)["clients_per_month"]
        goal = f"My goal: {n} client{'s' if n != 1 else ''} and {inr(g['monthly_goal_inr'])} a month"
    else:
        goal = f"My goal: {INCOME[a['income_goal']]}" if a.get("income_goal") in INCOME else "My goal: a practice of my own"
    return _picture("bridge", "From today to your goal", "These are the pieces between you and your goal. They come from your own answers.", "bridge", "bridge", "items",
                    {"title": "My Bridge", "note": "", "centre": "", "before": cut(now, 70), "after": cut(goal, 70),
                     "items": [_item(x["label"], x["detail"], x["icon"]) for x in picked]})
