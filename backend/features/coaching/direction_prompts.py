"""What Claude is asked for in the Consulting Direction Report (features/coaching/direction.py), and the deterministic
fake used in tests and QA mode. Claude writes short personal lines only; every fee and count comes from rules."""
from __future__ import annotations

import json
import re

SYSTEM = """You write short lines for a personal document called a Consulting Direction Report.
The reader is a senior working professional in India who has signed up for a one-day consulting event
run by Akshat Dani. The report is a first look at three things: the broad area they could consult in,
the kind of clients they could work with, and (worked out separately, not by you) what that work is worth.
It gives no advice and makes no promises. Their exact niche is left for the event: never name a niche.

You receive their questionnaire answers as JSON. Return ONLY a JSON object with these keys:
  role_line, known_for_clean, area_line, area_short, area_kind, area_why, client_kind,
  companies, pay_for, who_hires, experience_phrase, flags

RULES FOR EVERYTHING YOU WRITE
- Base everything on their industry, role and what they are known for. Never add an achievement,
  employer, client, qualification or personality trait that is not in the input.
- Never write a number, an amount, a fee, a revenue size or a time period. Those are added by the
  document itself. No ₹, lakh or crore anywhere except where the person typed them in known_for.
- Plain, warm, direct English. Short phrases. No buzzwords, no exclamation marks, no emojis, no dashes
  used as punctuation. Never "guarantee", "promise", "certainly" or "definitely".
- If they typed in another language, keep role_line and known_for_clean as typed; write the rest in English.

role_line: their role, then their industry, separated by a comma, e.g. "Regional Sales Head, Pharma".
  Spelling and capitals fixed, nothing added. Max 60 characters.
known_for_clean: their known_for answer with spelling and capitals fixed, not reworded. Starts with a
  capital, no full stop at the end. Max 150 characters.
area_line: one sentence naming the broad area of consulting their experience points to, and for which
  kind of businesses. Ends with a full stop. Max 20 words. Broad on purpose: an area, not a niche.
area_short: the same area in a few words for a small box, e.g. "Sales and growth consulting, pharma and
  healthcare". Max 60 characters, no full stop.
area_kind: the kind of consulting only, all small letters, e.g. "sales and growth consulting". Max 45 characters.
area_why: one sentence on why their role and what they are known for point to this area, addressed to
  "you". Max 35 words. Do not repeat area_line.
client_kind: the kind of client company in a few words, starting with a capital, without any size or
  number, e.g. "Owner-led pharma and healthcare companies". Max 80 characters. The document adds the
  revenue size after it.
companies: 3 or 4 short lines, each a kind of company that typically hires a consultant with this
  background. Max 80 characters each. Specific to their industry. No company names.
pay_for: exactly 3 short lines: what those clients pay a consultant like this for. Max 70 characters each.
who_hires: who inside such a company hires the consultant, all small letters except titles that need
  capitals, ending with a full stop, e.g. "the owner or managing director, or the national sales head."
  Max 100 characters.
experience_phrase: a few words for the coach's note, completing "this is a first look at where ___ could
  take you as a consultant", starting with "your", e.g. "your years in pharma sales". Max 50 characters.
flags: a list. Add "industry_role_unclear" if industry_role is empty, a placeholder (like "na", "...")
  or does not describe an industry or role; then return role_line as an empty string and still fill the
  other fields as best you can. Add "known_for_unclear" if known_for is empty, a placeholder or
  meaningless; then return known_for_clean as an empty string. Otherwise an empty list.

WORKED EXAMPLE (do not reuse its wording for other people)
Input:
{"first_name": "Rajesh", "situation": "In a full-time job", "experience": "15 to 25 years",
 "industry_role": "Pharma, Regional Sales Head", "known_for": "Turning around loss-making territories",
 "paid_before": "Never", "why": "Income alongside my job"}
Output:
{"role_line": "Regional Sales Head, Pharma",
 "known_for_clean": "Turning around loss-making territories",
 "area_line": "Sales and growth consulting, for pharma and healthcare businesses.",
 "area_short": "Sales and growth consulting, pharma and healthcare",
 "area_kind": "sales and growth consulting",
 "area_why": "Your years as a Regional Sales Head, and what you are known for, point here.",
 "client_kind": "Owner-led pharma and healthcare companies",
 "companies": ["Mid-sized pharma manufacturers with their own field force",
               "Nutraceutical, OTC and wellness brands growing their distribution",
               "Medical device and diagnostics companies building regional sales teams",
               "Pharma distributors expanding into new territories"],
 "pay_for": ["Clarity on why sales are not growing the way they should",
             "A clear decision on what to do next",
             "An outside view from someone who has done it before"],
 "who_hires": "the owner or managing director, or the national sales head.",
 "experience_phrase": "your years in pharma sales",
 "flags": []}"""


def payload(answers: dict, f: dict, first: str) -> dict:
    return {"first_name": first, "situation": f["situation_text"], "experience": f["experience_text"],
            "industry_role": answers.get("industry_role") or "", "known_for": answers.get("known_for") or "",
            "paid_before": f["paid_before_text"], "why": f["why_text"]}


def prompt(p: dict) -> str:
    return "Their answers:\n" + json.dumps(p, ensure_ascii=False)


def retry(p: dict, raw, bad: dict[str, list[str]]) -> str:
    lines = "\n".join(f"- {k}: {'; '.join(v)}" for k, v in bad.items())
    return (prompt(p) + "\n\nYour previous answer was:\n" + json.dumps(raw, ensure_ascii=False)
            + "\n\nThese fields failed the rules:\n" + lines + "\nReturn the whole JSON object again with them fixed.")


def _clean(s: str) -> str:
    s = " ".join((s or "").split()).strip(" .")
    return s[:1].upper() + s[1:] if s else ""


def fake(p: dict) -> dict:
    """Deterministic stand-in (tests and QA mode): built only from the answers, so it passes the checks."""
    raw = p.get("industry_role") or ""
    parts = [x.strip() for x in re.split(r"[,/|]", raw) if x.strip()]
    usable = len(re.sub(r"[^A-Za-z]", "", raw)) >= 3
    industry, role = (parts[0], parts[-1]) if len(parts) > 1 else (raw.strip(), raw.strip())
    known = p.get("known_for") or ""
    known_ok = len(re.sub(r"[^A-Za-z]", "", known)) >= 3
    ind = industry.lower() or "your industry"
    return {
        "role_line": f"{_clean(role)}, {_clean(industry)}"[:60] if usable and len(parts) > 1 else (_clean(raw)[:60] if usable else ""),
        "known_for_clean": _clean(known)[:150] if known_ok else "",
        "area_line": f"Business consulting, for {ind} businesses."[:150],
        "area_short": f"Business consulting, {ind}"[:60],
        "area_kind": "business consulting",
        "area_why": "Your role, and what you are known for, point here.",
        "client_kind": f"Owner-led {ind} companies"[:80],
        "companies": [f"Mid-sized {ind} companies"[:80], f"Growing {ind} businesses"[:80], f"Family-run {ind} firms"[:80]],
        "pay_for": ["Clarity on what is holding growth back", "A clear decision on what to do next",
                    "An outside view from someone who has done it before"],
        "who_hires": "the owner or managing director.",
        "experience_phrase": f"your years in {ind}"[:50] if usable else "your experience",
        "flags": ([] if usable else ["industry_role_unclear"]) + ([] if known_ok else ["known_for_unclear"]),
    }
