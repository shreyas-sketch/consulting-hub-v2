"""Feature switches with full control from Admin › Features.

Every switch can be set in the admin panel; the admin setting wins over the server
environment variable, which stays as the default. Settings live in Mongo
(`feature_flags`) and are cached in-process; the process refreshes the cache
every 30 s, so a toggle
takes effect within about a minute everywhere — no redeploy.
"""
from __future__ import annotations

import logging
import os
import time
from typing import Optional

_ON = ("1", "true", "yes", "on")
log = logging.getLogger("core.flags")
_cache: dict = {"at": 0.0, "values": {}}
REFRESH_SECONDS = 30

# key → (label, group, description, default when neither admin nor env sets it, env aliases)
FLAGS: dict[str, tuple] = {
    "WHATSAPP_OTP": ("WhatsApp OTP", "Login", "Send login codes on WhatsApp (AiSensy). Off: SMS only.", False, ("OTP_WHATSAPP_ENABLED",)),
    "WEBINAR_TOOLS": ("Webinar tools for free accounts", "Webinar", "Let free accounts use each webinar tool once (Readiness Score, Niche Snapshot, live case, Meeting Brief, LinkedIn Review, LinkedIn Posts, Plan of Action).", True, ()),
    "EVENT_DAY": ("Event day: only the event's tools", "Webinar", "Every account except the team's gets only the one-day event's tools, whatever its plan: Readiness Score, Niche Snapshot, Cases (the three frameworks and their proposals), LinkedIn Review, Goal Map, LinkedIn Posts, Meeting Brief and Plan of Action. The Presentation Builder and the Website tab are open to every account too, on any plan. Everything else is closed and left out of the menu, with no upgrade offered. Turn off after the event.", True, ()),
    "EVENT_QUESTIONNAIRE": ("Event questionnaire", "Webinar", "Send free accounts to the 11-question questionnaire straight after sign-up, until they submit it. Off: nobody is sent to it.", True, ()),
    "PRESENTATION_FOR_ALL": ("Presentation Builder for every plan that includes it", "Tools", "Off: only the team and the people opened in Admin › Members can use the Presentation Builder.", False, ()),
    "WEBSITE_FOR_ALL": ("Website tab for every account", "Tools", "Off: only the team and the people opened in Admin › Members can build or change a website (sites already live stay live).", False, ()),
    "LINKEDIN_REWRITES": ("LinkedIn rewrites", "Tools", "Write new headline and About text for paid members.", True, ()),
    "WHATSAPP_ALERTS": ("Alerts on WhatsApp", "Alerts", "Also send inbox alerts on WhatsApp (needs AiSensy templates).", False, ()),
}


def _env(key: str) -> Optional[bool]:
    for n in (key, *FLAGS.get(key, (None,) * 5)[4]):
        v = os.environ.get(n)
        if v is not None and v.strip() != "":
            return v.strip().lower() in _ON
    return None


def is_on(key: str) -> bool:
    """Admin setting → environment variable → built-in default."""
    v = _cache["values"].get(key)
    if v is not None:
        return bool(v)
    e = _env(key)
    if e is not None:
        return e
    return bool(FLAGS.get(key, (None, None, None, False))[3])


async def refresh(db, force: bool = False) -> None:
    if not force and time.time() - _cache["at"] < REFRESH_SECONDS:
        return
    try:
        _cache["values"] = {d["_id"]: bool(d["on"]) async for d in db.feature_flags.find({"on": {"$exists": True}})
                            if d["_id"] in FLAGS}
        _cache["at"] = time.time()
    except Exception:  # noqa: BLE001 — a DB blip keeps the last known values
        log.warning("feature flags refresh failed", exc_info=True)


async def set_flag(db, key: str, on: Optional[bool], by: str) -> None:
    if key not in FLAGS:
        raise KeyError(key)
    if on is None:                       # back to the environment/default
        await db.feature_flags.delete_one({"_id": key})
    else:
        from growth.clock import utcnow
        await db.feature_flags.replace_one({"_id": key}, {"_id": key, "on": bool(on), "by": by, "at": utcnow()}, upsert=True)
    await refresh(db, force=True)


def listing() -> list[dict]:
    out = []
    for k, (label, group, desc, default, _) in FLAGS.items():
        admin = _cache["values"].get(k)
        env = _env(k)
        out.append({"key": k, "label": label, "group": group, "description": desc, "on": is_on(k),
                    "source": "admin" if admin is not None else "environment" if env is not None else "default"})
    return out
