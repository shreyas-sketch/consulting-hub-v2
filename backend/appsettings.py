"""Admin-editable app settings (one Mongo document, cached briefly).

    settings {_id: "app", live_case_id, group_session: {title, when, link}, support_whatsapp, program_offer}

`live_case_id` is the case shown on the webinar ("One live case"). Change it in Admin before each webinar.
`program_offer` is what Akshat's program gives, in plain words. Coaches' X-Ray reports use it for "what you'll miss"
(Admin › Coaches), so the AI never has to guess what the program includes.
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
    "program_offer": (
        "L1, ₹5,000 + GST a month: the 4-3-2-1 action program (month 1, day by day, with a coach), group calls with "
        "Akshat with recordings and workbooks, session recap packs, the 18 Action Hub tools, Akshat AI, Offer Card, "
        "Career Story Bank, Industry Insight Pack, Portfolio Project, Pitch Practice on video and Research Notebook. "
        "It also includes everything in the ₹1,999 plan: a weekly case from real news, Presentation Builder, Visual "
        "Builder, Website Builder, Listen mode, Doc Reader, Progress Report and Support."),
}
PROGRAM_OFFER_MAX = 2000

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
    if "support_whatsapp" in patch:
        clean["support_whatsapp"] = _text(patch["support_whatsapp"], 20)
    if "program_offer" in patch:
        offer = _text(patch["program_offer"], PROGRAM_OFFER_MAX)
        if len(offer) < 20:
            raise _bad("program_offer", "Describe the program in a sentence or two.")
        clean["program_offer"] = offer
    if clean:
        await db.settings.update_one({"_id": "app"}, {"$set": clean}, upsert=True)
    _cache["value"] = None
    return await get(db)


def reset_cache() -> None:
    _cache["value"] = None
