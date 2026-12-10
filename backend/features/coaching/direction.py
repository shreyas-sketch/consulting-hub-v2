"""The Consulting Direction Report: a 4-page PDF a coach downloads and shares with an attendee before the event,
made from their questionnaire answers (visual reference: Sample_Consulting_Direction_Report_Rajesh_Menon.pdf).

It shows three things: the area their experience points to, who they could work with, and what that work is worth.
Their exact niche is left for the event.

How one report is made, so it is accurate and never invents anything about a person:
  1. Rules work out everything that comes from an answer: the facts, the income line, the fee ranges for their years
     of experience (Admin › Coaches sets them), how many clients reach their goal, the event lines.
  2. Claude writes only the short personal parts (WRITTEN): a tidy role line and "known for", the area, the kind of
     clients, what they pay a consultant for, who hires, and a phrase for the coach's note. Claude never writes a fee.
  3. Every part is checked (lengths, no number that isn't in their answers, no promises, no "!"). A failed check gets
     one retry naming the failures; a part that still fails gets the standard text (FALLBACK) for that part only, and
     the coach sees "standard text used" on it. With AI off, every part is the standard text. A report is always made.
  4. The coach reads it, corrects any written part, downloads the PDF and shares it.

Stored in `direction_reports` {_id: user_id, generated, fallback, flags, problems, edits [{field, value}], version,
source, model, at, by, shared_at}. Made in the background when the questionnaire is sent; opening the attendee makes
it if it isn't there yet.
"""
from __future__ import annotations

import asyncio
import logging
import math
import re
from datetime import datetime
from typing import Any, Optional

import llm
from growth.clock import IST, utcnow

from ..questionnaire.questions import BY_KEY, label_for
from . import direction_prompts as prompts

log = logging.getLogger("direction")

BRAND_PERSON = "AKSHAT DANI"
EVENT_NAME = "One-Day Consulting Event"
EVENT_HOST = "Akshat"

# ------------------------------------------------------------------------------------------ answers → words ----
EXPERIENCE_TEXT = {"under_10": "Under 10 years", "10_15": "10 to 15 years", "15_25": "15 to 25 years", "25_plus": "25+ years"}
GOAL = {  # income_goal → (words, low, high) in rupees a month; high None = open-ended
    "50k_1l": ("₹50,000 to ₹1 lakh", 50_000, 100_000),
    "1l_2l": ("₹1 lakh to ₹2 lakh", 100_000, 200_000),
    "2l_5l": ("₹2 lakh to ₹5 lakh", 200_000, 500_000),
    "5l_plus": ("₹5 lakh or more", 500_000, None),
}
WHY_SUFFIX = {"alongside_job": ", alongside your job", "replace_job": ", in place of your job income",
              "after_retirement": ", as your career after retirement", "freedom": ", with freedom over your time"}
STEP3 = {  # "You build your plan of action", by their situation
    "job": "How to get from where you are today to your first paying client, alongside your job.",
    "retired": "How to get from where you are today to your first paying client, at a pace you choose.",
    "between": "How to get from where you are today to your first paying client, while you decide your next move.",
    "consulting": "How to get from where you are today to more paying clients, with a clearer practice.",
    "business": "How to get from where you are today to your first paying client, alongside your business.",
}

# ----------------------------------------------------------------------------------------------- the fixed text ----
TEXT = {
    "cover_kicker": "PERSONAL REPORT",
    "cover_title": "Consulting Direction Report",
    "cover_sub": "A first look at what your experience could become as a consulting practice.",
    "intro": ("This report is made from the answers you gave when you signed up. It is a first look at three things: "
              "the area you could consult in, who you could work with, and what that work is worth. Treat it as a "
              "direction. Your exact niche is something you define yourself, at the event."),
    "s1": ("Your starting point", "What you told us about yourself."),
    "s2": ("The area your experience points to", "A broad direction, based on your role, your industry and what you are known for."),
    "area_after": "This is a wide area on purpose. It tells you where you could work. It does not yet say what a client would hire you for.",
    "area_box_sub": "Where your experience is strongest.",
    "niche_box": ("To be defined by you", "The one specific problem you solve, and who you solve it for."),
    "niche_note": f"A niche is what clients actually hire a consultant for. Finding yours takes more than a questionnaire, which is why you work it out live with {EVENT_HOST}.",
    "s3": ("Who you could work with", "The kind of clients a consultant with your background typically serves."),
    "s4": ("What you could charge", "Indicative fees for {area_kind} with mid-sized Indian businesses."),
    "fee_why": ("Consultants are paid for the result they help create, not for the hours they put in. That is why one "
                "engagement can be worth this much."),
    "fee_rows": (("MONTHLY RETAINER", "retainer", "a month, for ongoing work with one client"),
                 ("PER PROJECT", "project", "for a three-month project with a defined outcome"),
                 ("PER DAY", "day", "for a day of advisory, a workshop or a review")),
    "fee_disclaimer": ("These are indicative market ranges, not a promise of income. Actual fees depend on the scope of "
                       "work, the size of the client and the results delivered."),
    "s5": "What happens at the event",
    "s5_close": f"This report shows you the direction. At the event, you turn it into a plan, with {EVENT_HOST}, in your own name.",
    "steps": (("You define your niche", "You narrow this area down to one clear line: exactly who you help, and with what."),
              ("You learn how to reach these clients", "Where first clients come from, and how to open the first conversation."),
              ("You build your plan of action", None)),
    "before": ("Read this report once, end to end", "Think about which part of your work you enjoy most",
               "Bring your questions to your coach's call"),
    "note_tail": ("It shows the area, the kind of clients and what the work is worth. Your exact niche is the part we "
                  "work out together at the event. I will call you this evening to walk you through the report."),
}

# ------------------------------------------------------------------------------------- what Claude writes ----
# field → (kind, limit): "chars" limit, "words" limit, or "list" (min items, max items, chars each)
WRITTEN: dict[str, tuple] = {
    "role_line": ("chars", 60),
    "known_for_clean": ("chars", 150),
    "area_line": ("words", 20),
    "area_short": ("chars", 60),
    "area_kind": ("chars", 45),
    "area_why": ("words", 35),
    "client_kind": ("chars", 80),
    "companies": ("list", 3, 4, 80),
    "pay_for": ("list", 3, 3, 70),
    "who_hires": ("chars", 100),
    "experience_phrase": ("chars", 50),
}
FIELDS = tuple(WRITTEN)
AREA_FIELDS = ("area_line", "area_short", "area_kind", "area_why", "client_kind", "companies", "pay_for", "who_hires",
               "experience_phrase")
LABELS = {
    "role_line": "Line under their name (role, industry)", "known_for_clean": "Known for",
    "area_line": "The area (headline)", "area_short": "The area (in the box)", "area_kind": "The kind of consulting (fees line)",
    "area_why": "Why this area", "client_kind": "Who you could work with (headline, before the revenue size)",
    "companies": "The kind of companies (one per line)", "pay_for": "What they pay a consultant for (one per line)",
    "who_hires": "Who hires you", "experience_phrase": "Coach's note: their experience in a few words",
    "coach_note": "A note from the coach",
}
NOTE_MAX = 600
BANNED = re.compile(r"\b(guarantee[sd]?|guaranteed|promise[sd]?|assured?|certainly|definitely)\b|!|—|–", re.I)
MONEY_WORDS = re.compile(r"\b(crores?|lakhs?|rupees?|revenue of|turnover of)\b|₹", re.I)   # Claude never sizes a client or a fee
FLAG_WORDS = {"industry_role_unclear": "Their industry and role answer is unclear: ask them on the call.",
              "known_for_unclear": "Their \"best known for\" answer is unclear: ask them on the call."}


PLACEHOLDERS = {"na", "n/a", "nil", "none", "nothing", "test", "testing", "xyz", "abc", "asdf", "qwerty", "-", ".", "..", "...", "ok", "yes", "no"}
UNCLEAR_ROW = "To fill in with your coach"


def unclear_flags(answers: dict) -> list[str]:
    """Answers code can tell are not real (a placeholder, or letters with no vowel such as "hsbd"), flagged whatever
    the AI says, so a shared report never prints them. Text in other scripts is left to the AI."""
    out = []
    for key, flag in (("industry_role", "industry_role_unclear"), ("known_for", "known_for_unclear")):
        t = " ".join((answers.get(key) or "").split())
        letters = re.findall(r"[^\W\d_]", t)
        latin = re.findall(r"[A-Za-z]", t)
        if (not letters or t.lower().strip(" .!") in PLACEHOLDERS
                or (len(latin) == len(letters) and len(latin) >= 3 and not re.search(r"[aeiouyAEIOUY]", t))):
            out.append(flag)
    return out


def first_name(full: str) -> str:
    return (full or "").split(" ")[0] if full else ""


def proper_name(full: Optional[str]) -> str:
    n = " ".join((full or "").split())
    if n and (n.islower() or n.isupper()):
        n = " ".join(w[:1].upper() + w[1:].lower() for w in n.split(" "))
    return n


def money(r: int) -> str:
    """₹25,000 · ₹1 lakh · ₹1.5 lakh · ₹2 crore (Indian words, as in the sample)."""
    if r >= 10_000_000:
        v = r / 10_000_000
        return f"₹{v:g} crore"
    if r >= 100_000:
        v = round(r / 100_000, 1)
        return f"₹{v:g} lakh"
    s = str(int(r))
    if len(s) > 3:
        head, tail = s[:-3], s[-3:]
        head = re.sub(r"(\d)(?=(\d\d)+$)", r"\1,", head)
        s = f"{head},{tail}"
    return f"₹{s}"


def money_range(lo_hi) -> str:
    lo, hi = lo_hi
    return f"{money(lo)} to {money(hi)}"


WORDS = ("zero", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine", "ten")


def clients_line(goal_key: str, retainer: tuple[int, int]) -> str:
    """How many ongoing clients reach their goal, worked out from the retainer range for their experience."""
    words, lo, hi = GOAL[goal_key]
    rl, rh = retainer
    if hi is not None and hi <= rh:
        return f"At these levels, a single ongoing client can match the {words} a month you are aiming for."
    n_lo, n_hi = max(1, math.ceil(lo / rh)), min(10, max(1, math.ceil(lo / rl)))
    if n_lo == 1:
        return (f"At these levels, one client at the top of this range, or a few at the lower end, can reach the "
                f"{words} a month you are aiming for.")
    if n_lo >= n_hi:
        return f"At these levels, about {WORDS[n_lo]} ongoing clients can reach the {words} a month you are aiming for."
    return f"At these levels, {WORDS[n_lo]} to {WORDS[n_hi]} ongoing clients can reach the {words} a month you are aiming for."


def facts(answers: dict) -> dict:
    """Everything a rule takes from the answers (no AI)."""
    goal_words = GOAL.get(answers.get("income_goal"), ("", 0, None))[0]
    return {
        "situation": answers.get("situation"),
        "situation_text": label_for(BY_KEY["situation"], answers.get("situation")) or "",
        "experience": answers.get("experience"),
        "experience_text": EXPERIENCE_TEXT.get(answers.get("experience"), ""),
        "industry_role": answers.get("industry_role") or "",
        "known_for": answers.get("known_for") or "",
        "paid_before_text": label_for(BY_KEY["paid_before"], answers.get("paid_before")) or "",
        "why_text": label_for(BY_KEY["why"], answers.get("why")) or "",
        "goal_text": goal_words,
        "aiming_for": f"{goal_words} a month from consulting{WHY_SUFFIX.get(answers.get('why'), '')}" if goal_words else "",
        "first_client_text": label_for(BY_KEY["first_client"], answers.get("first_client")) or "",
        "salary_text": salary_text(answers.get("salary")),
    }


def salary_text(value) -> str:
    """The starting-point row for question 3. Empty (no row) for "I'd rather not say" and for questionnaires sent
    before the question existed. Code only: the salary is never sent to the AI."""
    if value in (None, "", "rather_not"):
        return ""
    words = label_for(BY_KEY["salary"], value) or ""
    return words if value == "no_salary" or not words else f"{words} a year"


def input_digits(answers: dict) -> set[str]:
    blob = " ".join(str(v) for v in (answers.get("industry_role"), answers.get("known_for")) if v)
    f = facts(answers)
    blob += " " + " ".join(str(f[k]) for k in ("experience_text", "goal_text", "first_client_text"))
    return set(re.findall(r"\d+", blob))


# ------------------------------------------------------------------------------------------------- checks ----
def _words(s: str) -> int:
    return len(s.split())


def normalise(raw: Any) -> dict:
    """Claude's JSON, shaped (every field present, text tidied, lists of text). Unknown keys are dropped."""
    raw = raw if isinstance(raw, dict) else {}
    out: dict = {}
    for f, spec in WRITTEN.items():
        v = raw.get(f)
        if spec[0] == "list":
            out[f] = [" ".join(str(x).split()) for x in v if str(x).strip()] if isinstance(v, list) else None
        else:
            out[f] = " ".join(str(v).split()) if isinstance(v, str) else None
    out["flags"] = [x for x in raw.get("flags") or [] if x in FLAG_WORDS] if isinstance(raw.get("flags"), list) else []
    return out


def check(out: dict, digits: set[str]) -> dict[str, list[str]]:
    """field → what is wrong with it (missing fields included). Empty when it all passes."""
    bad: dict[str, list[str]] = {}
    flags = set(out.get("flags") or [])
    for f, spec in WRITTEN.items():
        v, p = out.get(f), []
        if v is None:
            bad[f] = ["missing"]
            continue
        if f == "role_line" and "industry_role_unclear" in flags or f == "known_for_clean" and "known_for_unclear" in flags:
            if v:
                p.append("should be empty when flagged unclear")
            if p:
                bad[f] = p
            continue
        items = v if isinstance(v, list) else [v]
        if spec[0] == "list":
            if not spec[1] <= len(items) <= spec[2]:
                p.append(f"needs {spec[1]} to {spec[2]} items, has {len(items)}")
            for x in items:
                if len(x) > spec[3]:
                    p.append(f"an item is over {spec[3]} characters")
        elif not v:
            p.append("empty")
        elif spec[0] == "chars" and len(v) > spec[1]:
            p.append(f"over {spec[1]} characters ({len(v)})")
        elif spec[0] == "words" and _words(v) > spec[1]:
            p.append(f"over {spec[1]} words ({_words(v)})")
        for x in items:
            m = BANNED.search(x) or (MONEY_WORDS.search(x) if f in AREA_FIELDS else None)
            if m:
                p.append(f"uses \"{m.group(0)}\"")
            new = set(re.findall(r"\d+", x)) - digits
            if new:
                p.append(f"has a number not in their answers ({', '.join(sorted(new))})")
        if f == "area_line" and v and not v.endswith("."):
            p.append("must end with a full stop")
        if f in ("area_kind", "who_hires") and v and v[:1].isupper() and not v.split(" ")[0].isupper():
            p.append("must start with a small letter")
        if f == "experience_phrase" and v and not v.lower().startswith("your "):
            p.append("must start with \"your\"")
        if f == "known_for_clean" and v.endswith("."):
            p.append("no full stop at the end")
        if p:
            bad[f] = list(dict.fromkeys(p))
    return bad


# ---------------------------------------------------------------------------------------------- fallbacks ----
FALLBACK = {
    "area_line": "Consulting in the field you know best, for owner-led Indian businesses.",
    "area_short": "The field you know best",
    "area_kind": "consulting",
    "area_why": "Your role, your industry and what you are known for point here.",
    "client_kind": "Owner-led Indian businesses in the industry you have worked in",
    "companies": ["Owner-led companies in the industry you know", "Businesses growing faster than their teams",
                  "Companies facing a problem you have solved before"],
    "pay_for": ["Clarity on a problem they have not been able to solve", "A clear decision on what to do next",
                "An outside view from someone who has done it before"],
    "who_hires": "the owner or managing director.",
    "experience_phrase": "your experience",
}


def fallback(field: str, answers: dict, flags: list[str]) -> Any:
    if field == "role_line":
        return "" if "industry_role_unclear" in flags else (answers.get("industry_role") or "")[:60]
    if field == "known_for_clean":
        return "" if "known_for_unclear" in flags else (answers.get("known_for") or "").rstrip(".")[:150]
    return FALLBACK[field]


def merge(attempts: list[dict], answers: dict, flags: list[str]) -> tuple[dict, list[str]]:
    """Each part from the latest attempt where it passed; otherwise the standard text. The area parts all go to the
    standard text when their industry and role is unclear (there is nothing to base them on)."""
    digits = input_digits(answers)
    out: dict = {}
    used_fallback: list[str] = []
    for f in FIELDS:
        got = None
        if not (f in AREA_FIELDS and "industry_role_unclear" in flags):
            for a in reversed(attempts):
                if f not in check(a, digits):
                    got = a[f]
                    break
        if got is None:
            got = fallback(f, answers, flags)
            used_fallback.append(f)
        out[f] = got
    return out, used_fallback


def standard(answers: dict) -> dict:
    return {f: fallback(f, answers, unclear_flags(answers)) for f in FIELDS}


async def write(answers: dict, name: str) -> dict:
    """Claude's parts for one attendee: one call, one retry naming what failed, then the standard text part by part."""
    payload = prompts.payload(answers, facts(answers), first_name(name))
    digits = input_digits(answers)
    known = unclear_flags(answers)
    if llm.mode() == "off":
        return {"generated": standard(answers), "fallback": list(FIELDS), "flags": known, "problems": [], "source": "standard"}
    attempts: list[dict] = []
    problems: list[dict] = []
    flags: list[str] = []
    prompt = prompts.prompt(payload)
    for n in range(2):
        try:
            raw = await llm.complete_json(task="direction_report", system=prompts.SYSTEM, prompt=prompt,
                                          fake=lambda: prompts.fake(payload), model="strong", max_tokens=1500, timeout=90)
        except llm.LLMError as e:
            log.warning("direction report: AI call %d failed: %s", n + 1, e)
            problems.append({"field": "call", "problems": [str(e)[:200]]})
            continue
        out = normalise(raw)
        out["flags"] = flags = [f for f in FLAG_WORDS if f in set(out["flags"]) | set(known)]
        for flag, field in (("industry_role_unclear", "role_line"), ("known_for_unclear", "known_for_clean")):
            if flag in known:
                out[field] = ""            # code already knows it isn't real: no retry spent on it
        attempts.append(out)
        bad = check(out, digits)
        problems += [{"field": f, "problems": p} for f, p in bad.items()]
        if not bad:
            break
        prompt = prompts.retry(payload, raw, bad)
    flags = flags or known          # the AI call failed both times: code's own flags still apply
    generated, used = merge(attempts, answers, flags)
    return {"generated": generated, "fallback": used, "flags": flags, "problems": problems,
            "source": "ai" if attempts else "standard"}


# --------------------------------------------------------------------------------------- making and storing ----
_running: dict[str, asyncio.Task] = {}
_background: set[asyncio.Task] = set()


async def generate(db, user_id: str, *, by: str = "system", keep_edits: bool = True) -> dict:
    user = await db.users.find_one({"_id": _oid(user_id)}) or {}
    q = await db.questionnaires.find_one({"_id": user_id}) or {}
    if q.get("status") != "submitted":
        raise LookupError("questionnaire not sent")
    old = await db.direction_reports.find_one({"_id": user_id}) or {}
    made = await write(q.get("answers") or {}, proper_name(user.get("name")))
    doc = {"_id": user_id, **made, "edits": old.get("edits", []) if keep_edits else [],
           "version": int(old.get("version") or 0) + 1, "at": utcnow(), "by": by, "shared_at": old.get("shared_at")}
    await db.direction_reports.replace_one({"_id": user_id}, doc, upsert=True)
    return doc


async def ensure(db, user_id: str) -> Optional[dict]:
    """The kept report, or a new one (one at a time per attendee). None when the questionnaire isn't sent."""
    doc = await db.direction_reports.find_one({"_id": user_id})
    if doc:
        return doc
    task = _running.get(user_id)
    if not task or task.done():
        task = asyncio.ensure_future(generate(db, user_id))
        _running[user_id] = task
        task.add_done_callback(lambda _t, k=user_id: _running.pop(k, None) if _running.get(k) is _t else None)
    try:
        return await asyncio.shield(task)
    except LookupError:
        return None


def after_submit(db, user_id: str) -> None:
    """Starts the report as soon as the questionnaire is sent, so it is ready when the coach opens the attendee."""
    async def run():
        try:
            await ensure(db, user_id)
        except Exception:  # noqa: BLE001  the coach's page makes it again when opened
            log.exception("direction report for %s failed", user_id)
    t = asyncio.ensure_future(run())
    _background.add(t)
    t.add_done_callback(_background.discard)


async def drain() -> None:
    """Waits for reports being made in the background (tests)."""
    while _background:
        await asyncio.gather(*list(_background), return_exceptions=True)


def _oid(user_id: str):
    from .repository import oid
    return oid(user_id) or user_id


# --------------------------------------------------------------------------------------------------- edits ----
def edits_of(doc: dict) -> dict:
    return {e["field"]: e["value"] for e in doc.get("edits") or []}


def edit_problem(field: str, value) -> Optional[str]:
    """What is wrong with a coach's edit, or None. Coaches may use numbers; they may not leave a part empty."""
    if field == "coach_note":
        return None if isinstance(value, str) and value.strip() and len(value) <= NOTE_MAX else f"Write the note (up to {NOTE_MAX} characters)."
    spec = WRITTEN.get(field)
    if not spec:
        return "This part can't be edited."
    if spec[0] == "list":
        if not isinstance(value, list) or not 2 <= len(value) <= 5:
            return "Give 2 to 5 lines."
        if any(len(x) > spec[3] + 40 for x in value):
            return f"Keep each line under {spec[3] + 40} characters."
        return None
    if not isinstance(value, str):
        return "Write some text."
    if not value.strip() and field not in ("role_line", "known_for_clean"):
        return "This part can't be empty."
    limit = spec[1] if spec[0] == "chars" else spec[1] * 8
    if len(value) > limit + 40:
        return f"Keep it under {limit + 40} characters."
    return None


def clean_edit(field: str, value):
    if isinstance(value, list):
        return [" ".join(str(x).split()) for x in value if str(x).strip()]
    return " ".join(str(value).split()) if field != "coach_note" else str(value).strip()


# ------------------------------------------------------------------------------------------------ assembly ----
def _date(dt: datetime) -> str:
    d = dt.astimezone(IST) if dt.tzinfo else dt
    return f"{d.day} {d.strftime('%B %Y')}"


def document(doc: dict, *, answers: dict, user: dict, coach_name: Optional[str], cfg: dict, brand: str) -> dict:
    """Everything the PDF and the coach's screen show, with the coach's edits applied."""
    f = facts(answers)
    w = {**doc["generated"], **{k: v for k, v in edits_of(doc).items() if k != "coach_note"}}
    full = proper_name(user.get("name")) or "Attendee"
    fees = cfg["fees"].get(f["experience"]) or cfg["fees"]["15_25"]
    retainer = tuple(fees["retainer"])
    note = edits_of(doc).get("coach_note") or f"{first_name(full)}, this is a first look at where {w['experience_phrase']} could take you as a consultant. {TEXT['note_tail']}"
    steps = [(t, d or STEP3.get(f["situation"], STEP3["job"])) for t, d in TEXT["steps"]]
    when = ", ".join(x for x in (cfg["event_date"], f"{cfg['event_start']} to {cfg['event_end']}" if cfg["event_start"] else "", cfg["where"]) if x)
    return {
        "full_name": full, "first_name": first_name(full), "coach_name": coach_name or "",
        "prepared_on": _date(doc["at"]), "event_date": cfg["event_date"], "event_when": when + ".",
        "facts": f, "w": w, "text": {**TEXT, "brand": BRAND_PERSON, "event_name": EVENT_NAME, "brand_app": brand},
        "starting": [row for row in [
            ("Role and industry", w["role_line"] or UNCLEAR_ROW), ("Experience", f["experience_text"]),
            ("Current salary", f["salary_text"]), ("Best known for", w["known_for_clean"] or UNCLEAR_ROW),
            ("What you are aiming for", f["aiming_for"])] if row[1]],
        "client_line": f"{w['client_kind']} with {cfg['client_size']}." if cfg.get("client_size") else f"{w['client_kind']}.",
        "fee_sub": TEXT["s4"][1].format(area_kind=w["area_kind"]),
        "fee_main": money_range(retainer),
        "fee_rows": [(lbl, money_range(tuple(fees[k])), sub) for lbl, k, sub in TEXT["fee_rows"]],
        "clients_line": clients_line(answers.get("income_goal"), retainer) if answers.get("income_goal") in GOAL else "",
        "steps": steps,
        "ready": (f"A laptop, with your {brand} login working",
                  f"{cfg['event_start']} to {cfg['event_end']} fully blocked." + (f" Lunch is from {cfg['lunch']}." if cfg.get("lunch") else ""),
                  "A notebook and a pen", "Your phone nearby, so your coach can reach you"),
        "note": note,
        "filename": "Consulting_Direction_Report_" + ("_".join(re.sub(r"[^\w]", "", p) for p in full.split()) or "Attendee") + ".pdf",
    }


def view(doc: dict, d: dict) -> dict:
    """What the coach's screen needs: the written parts (with their state) and the document."""
    edits = edits_of(doc)
    fields = [{"field": k, "label": LABELS[k], "value": d["w"][k], "generated": doc["generated"][k],
               "edited": k in edits, "standard": k in (doc.get("fallback") or []), "list": WRITTEN[k][0] == "list"}
              for k in FIELDS]
    fields.append({"field": "coach_note", "label": LABELS["coach_note"], "value": d["note"], "generated": None,
                   "edited": "coach_note" in edits, "standard": False, "list": False})
    return {"version": doc.get("version"), "at": doc["at"].isoformat() if hasattr(doc.get("at"), "isoformat") else doc.get("at"),
            "source": doc.get("source"), "shared_at": doc["shared_at"].isoformat() if hasattr(doc.get("shared_at"), "isoformat") else None,
            "flags": [FLAG_WORDS[x] for x in doc.get("flags") or []], "standard_count": len(doc.get("fallback") or []),
            "fields": fields,
            "preview": {"area": d["w"]["area_line"], "clients": d["client_line"], "fees": d["fee_main"],
                        "clients_line": d["clients_line"]}}
