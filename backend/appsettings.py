"""Admin-editable app settings (one Mongo document, cached briefly).

    settings {_id: "app", live_case_id, group_session: {title, when, link}, support_whatsapp, program_offer,
              program_button: {title, label, link},
              direction_report: {event_date, event_start, event_end, lunch, where, client_size, fees}}

`live_case_id` is the case shown on the webinar ("One live case"). Change it in Admin before each webinar.
`program_offer` is what Akshat's program gives, in plain words. Coaches' X-Ray reports use it for "what you'll miss"
(Admin › Coaches), so the AI never has to guess what the program includes.
`program_button` is the button at the end of Practice in Pictures. Without a link it opens the L1 plan in the app.
`direction_report` is what every Consulting Direction Report fills in from the batch (Admin › Coaches): the event day
and times, the client size line, and the indicative fee ranges for each experience band (rupees). The report never
lets the AI write a fee: these ranges are the only source.
`group_session` is Akshat's group session for account holders who didn't buy L1 — shown on their home screen.
"""
from __future__ import annotations

import time
from copy import deepcopy

from core.errors import BadRequest

DEFAULTS: dict = {
    "live_case_id": "retail-chain-margins",
    "group_session": {"title": "Group session with Akshat", "when": "", "link": ""},
    "support_whatsapp": "",
    "program_button": {"title": "Build this with Akshat", "label": "See the program", "link": ""},
    "program_offer": (
        "L1, ₹5,000 + GST a month: the 4-3-2-1 action program (month 1, day by day, with a coach), group calls with "
        "Akshat with recordings and workbooks, session recap packs, the 18 Action Hub tools, Akshat AI, Offer Card, "
        "Career Story Bank, Industry Insight Pack, Portfolio Project, Pitch Practice on video and Research Notebook. "
        "It also includes everything in the ₹1,999 plan: a weekly case from real news, Presentation Builder, Visual "
        "Builder, Website Builder, Listen mode, Doc Reader, Progress Report and Support."),
    "direction_report": {
        "event_date": "Sunday, 10 January 2027", "event_start": "11:00 am", "event_end": "6:00 pm",
        "lunch": "1:00 to 2:00", "where": "on Zoom", "client_size": "₹5 crore to ₹200 crore in revenue",
        # rupees: retainer a month, a three-month project, a day. Only 15 to 25 years is from the sample report;
        # the other bands are starting points for Akshat to confirm.
        "fees": {
            "under_10": {"retainer": [50_000, 150_000], "project": [150_000, 500_000], "day": [10_000, 25_000]},
            "10_15": {"retainer": [75_000, 300_000], "project": [200_000, 1_000_000], "day": [15_000, 50_000]},
            "15_25": {"retainer": [100_000, 500_000], "project": [300_000, 1_500_000], "day": [25_000, 75_000]},
            "25_plus": {"retainer": [200_000, 800_000], "project": [500_000, 2_500_000], "day": [50_000, 150_000]},
        },
    },
}
PROGRAM_OFFER_MAX = 2000
FEE_BANDS = ("under_10", "10_15", "15_25", "25_plus")
FEE_KINDS = ("retainer", "project", "day")

_cache: dict = {"at": 0.0, "value": None}
TTL = 20


async def get(db) -> dict:
    if _cache["value"] is not None and time.time() - _cache["at"] < TTL:
        return deepcopy(_cache["value"])
    doc = await db.settings.find_one({"_id": "app"}) or {}
    out = deepcopy(DEFAULTS)
    for k in DEFAULTS:
        if k in doc and doc[k] is not None:
            out[k] = doc[k]
    _cache.update(at=time.time(), value=out)
    return deepcopy(out)


def _bad(field: str, msg: str):
    return BadRequest(msg, code="bad_setting", field=field)


def _text(v, n: int) -> str:
    return str(v or "").strip()[:n]


async def update(db, patch: dict) -> dict:
    """Raises 400 {code: bad_setting} for a case id that doesn't exist or a link that isn't a web link."""
    if not isinstance(patch, dict):
        raise _bad("settings", "Settings must be an object.")
    clean: dict = {}
    if patch.get("live_case_id"):
        from features import cases
        cid = _text(patch["live_case_id"], 80)
        if not await cases.get_case(db, cid):
            raise _bad("live_case_id", "That case doesn't exist. Pick one from the list.")
        clean["live_case_id"] = cid
    if isinstance(patch.get("group_session"), dict):
        g = patch["group_session"]
        link = _text(g.get("link"), 300)
        if link and not link.startswith(("https://", "http://")):
            raise _bad("group_session.link", "The session link must start with https://")
        clean["group_session"] = {"title": _text(g.get("title"), 120) or DEFAULTS["group_session"]["title"],
                                  "when": _text(g.get("when"), 60), "link": link}
    if isinstance(patch.get("program_button"), dict):
        b, base = patch["program_button"], DEFAULTS["program_button"]
        link = _text(b.get("link"), 300)
        if link and not link.startswith("https://"):
            raise _bad("program_button.link", "The program link must start with https://")
        clean["program_button"] = {"title": _text(b.get("title"), 80) or base["title"], "label": _text(b.get("label"), 40) or base["label"], "link": link}
    if "support_whatsapp" in patch:
        clean["support_whatsapp"] = _text(patch["support_whatsapp"], 20)
    if "program_offer" in patch:
        offer = _text(patch["program_offer"], PROGRAM_OFFER_MAX)
        if len(offer) < 20:
            raise _bad("program_offer", "Describe the program in a sentence or two.")
        clean["program_offer"] = offer
    if isinstance(patch.get("direction_report"), dict):
        clean["direction_report"] = _direction(patch["direction_report"], (await get(db))["direction_report"])
    if clean:
        await db.settings.update_one({"_id": "app"}, {"$set": clean}, upsert=True)
    _cache["value"] = None
    return await get(db)


def _direction(d: dict, current: dict) -> dict:
    """A partial change keeps the rest as it is."""
    out = deepcopy(current)
    for k, n in (("event_date", 60), ("event_start", 20), ("event_end", 20), ("lunch", 40), ("where", 40), ("client_size", 80)):
        if k in d:
            out[k] = _text(d[k], n)
    if not out["event_date"]:
        raise _bad("direction_report.event_date", "Type the event day, for example Sunday, 10 January 2027.")
    fees = d.get("fees")
    if fees is not None:
        if not isinstance(fees, dict):
            raise _bad("direction_report.fees", "Fees must be a table.")
        for band in FEE_BANDS:
            for kind in FEE_KINDS:
                v = (fees.get(band) or {}).get(kind)
                try:
                    lo, hi = int(v[0]), int(v[1])
                except (TypeError, ValueError, IndexError):
                    raise _bad(f"direction_report.fees.{band}.{kind}", "Give each fee as two amounts in rupees.") from None
                if not 1_000 <= lo <= hi <= 100_000_000:
                    raise _bad(f"direction_report.fees.{band}.{kind}", "Each fee needs a low and a high amount, low first.")
                out["fees"][band][kind] = [lo, hi]
    return out


def reset_cache() -> None:
    _cache["value"] = None
