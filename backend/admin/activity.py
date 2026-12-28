"""Admin › Activity: how many participants have done each activity of the event day, and who.

Participants are member accounts (not admins or coaches), optionally only those who signed up between two IST days.
An activity counts once per person, from the event the tool records when it's done (a person who did a case
twice counts once). Built for the team to follow the room on the day: the page refreshes itself.

    GET /admin/activity?start=&end=                         counts per activity
    GET /admin/activity/people?key=&done=&start=&end=       who has (or hasn't) done one activity
    GET /admin/activity.csv?start=&end=                     one row per participant, one column per activity

Team viewers (role "viewer") see this page and nothing else of the admin panel. An admin adds them by phone; they sign
in with an OTP like everyone else and land here.

    GET    /admin/viewers                  admin only: the team viewers
    POST   /admin/viewers  {name, phone}   admin only: add (a new account, or an existing member account switched over)
    DELETE /admin/viewers/{id}             admin only: remove (a switched-over member goes back to a member account)
"""
from __future__ import annotations

import csv
import io
from datetime import date, datetime, timedelta
from typing import Optional

from fastapi import APIRouter, Depends, Query
from fastapi.responses import Response
from pydantic import BaseModel, Field

from accounts.phone import InvalidPhone, normalise_in_mobile
from auth import get_current_user
from core.deps import admin_dep
from core.errors import BadRequest, Conflict, Forbidden, InvalidInput, NotFound
from growth import events
from growth.clock import IST, as_utc, utcnow
from state import db
from util import iso, oid

router = APIRouter(prefix="/admin", tags=["admin"])
Admin = Depends(admin_dep())
TEAM_ROLES = ("admin", "viewer")


async def require_viewer(user: dict = Depends(get_current_user)) -> dict:
    """The team: admins, and team viewers (Activity only)."""
    if (user.get("role") or "user") not in TEAM_ROLES:
        raise Forbidden("For the team only.", code="admin_only")
    return user


Viewer = Depends(require_viewer)
events.register("viewer_added", "Admin added a team viewer (props.by, switched)")
events.register("viewer_removed", "Admin removed a team viewer (props.by)")

# (key, label, group, event names, props that must match). In the order of the event day.
ACTIVITIES: list[tuple[str, str, str, tuple[str, ...], Optional[dict]]] = [
    ("questionnaire", "Answered the questionnaire", "Before the Desk", ("questionnaire_submitted",), None),
    ("readiness", "Readiness Score", "Event day", ("readiness_done",), None),
    ("niche", "Niche Snapshot", "Event day", ("snapshot_run",), None),
    ("case_market_fit", "Case: Market Fit", "Event day", ("framework_saved",), {"key": "market-fit"}),
    ("case_concentration", "Case: Concentration Risk Rule", "Event day", ("framework_saved",), {"key": "concentration-risk"}),
    ("case_growth", "Case: Growth Compass", "Event day", ("framework_saved",), {"key": "growth-compass"}),
    ("proposal", "Generated a proposal", "Event day", ("framework_proposal",), None),
    ("linkedin_review", "LinkedIn Review", "Event day", ("linkedin_reviewed",), None),
    ("goal", "Goal Map", "Event day", ("goal_saved",), None),
    ("li_posts", "LinkedIn Posts", "Event day", ("li_week_made",), None),
    ("brief", "Meeting Brief", "Event day", ("brief_made",), None),
    ("plan", "Plan of Action", "Event day", ("plan_of_action_made",), None),
    ("visual", "Visual Builder", "After the event day tools", ("visual_made",), None),
    ("practice", "Practice in Pictures", "After the event day tools", ("practice_opened",), None),
    ("practice_seen", "Watched Practice in Pictures to the end", "After the event day tools", ("practice_seen",), None),
    ("program_click", "Tapped the program button", "After the event day tools", ("program_clicked",), None),
    ("deck", "Presentation Builder", "Opened by the team", ("deck_made",), None),
    ("website", "Website Builder", "Opened by the team", ("hosted_site_build",), None),
]
KEYS = {a[0] for a in ACTIVITIES}
EVENT_DAY = [a[0] for a in ACTIVITIES if a[2] == "Event day"]
MAX_PEOPLE = 2000


def _day(v: Optional[str], what: str) -> Optional[date]:
    if not v:
        return None
    try:
        return date.fromisoformat(v)
    except ValueError:
        raise BadRequest(f"The {what} date isn't a date.") from None


def _utc(v) -> Optional[datetime]:
    return as_utc(v) if isinstance(v, datetime) else None


def _ist_start(d: date) -> datetime:
    return datetime(d.year, d.month, d.day, tzinfo=IST)


async def _participants(start: Optional[str], end: Optional[str]) -> dict[str, dict]:
    """user_id → user, for member accounts that signed up in the window (every one when no window)."""
    a, b = _day(start, "start"), _day(end, "end")
    if a and b and a > b:
        raise BadRequest("The start date must be on or before the end date.")
    flt: dict = {"role": {"$nin": ["admin", "coach", "viewer"]}, "phone": {"$exists": True}}
    when: dict = {}
    if a:
        when["$gte"] = as_utc(_ist_start(a))
    if b:
        when["$lt"] = as_utc(_ist_start(b + timedelta(days=1)))
    if when:
        flt["created_at"] = when
    return {str(u["_id"]): u async for u in db().users.find(flt, {"name": 1, "phone": 1, "created_at": 1})}


async def _done(ids: set[str]) -> dict[str, dict[str, datetime]]:
    """activity key → {user_id: when they first did it}."""
    names = sorted({n for a in ACTIVITIES for n in a[3]})
    out: dict[str, dict[str, datetime]] = {a[0]: {} for a in ACTIVITIES}
    if not ids:
        return out
    by_name: dict[str, list[tuple[str, Optional[dict]]]] = {}
    for key, _, _, evs, props in ACTIVITIES:
        for n in evs:
            by_name.setdefault(n, []).append((key, props))
    cur = db().events.find({"name": {"$in": names}, "user_id": {"$in": list(ids)}}, {"name": 1, "user_id": 1, "ts": 1, "props": 1})
    async for e in cur:
        p = e.get("props") or {}
        for key, need in by_name.get(e["name"], []):
            if need and any(p.get(k) != v for k, v in need.items()):
                continue
            seen = out[key].get(e["user_id"])
            ts = _utc(e.get("ts"))
            if seen is None or (ts and ts < seen):
                out[key][e["user_id"]] = ts
    return out


@router.get("/activity")
async def activity(start: Optional[str] = None, end: Optional[str] = None, _: dict = Viewer):
    people = await _participants(start, end)
    done = await _done(set(people))
    n = len(people)
    any_ = set().union(*(set(v) for k, v in done.items() if k != "questionnaire")) if done else set()
    everything = set(people)
    for k in EVENT_DAY:
        everything &= set(done[k])
    rows = [{"key": k, "label": label, "group": group, "users": len(done[k]),
             "pct": round(len(done[k]) * 100 / n) if n else 0} for k, label, group, _, _ in ACTIVITIES]
    return {"participants": n, "did_any": len(any_), "did_everything": len(everything),
            "event_day_count": len(EVENT_DAY), "rows": rows, "updated_at": iso(utcnow())}


@router.get("/activity/people")
async def activity_people(key: str, done: bool = True, start: Optional[str] = None, end: Optional[str] = None,
                          q: str = Query("", max_length=80), _: dict = Viewer):
    if key not in KEYS:
        raise BadRequest("Unknown activity.")
    people = await _participants(start, end)
    did = (await _done(set(people)))[key]
    ids = [u for u in people if (u in did) == done]
    ql = q.strip().lower()
    rows = []
    for u in ids:
        p = people[u]
        if ql and ql not in (p.get("name") or "").lower() and ql not in (p.get("phone") or ""):
            continue
        rows.append({"id": u, "name": p.get("name") or "", "phone": p.get("phone") or "",
                     "joined": iso(p.get("created_at")), "at": iso(did.get(u))})
    rows.sort(key=lambda r: (r["at"] or r["joined"] or ""), reverse=True)
    label = next(a[1] for a in ACTIVITIES if a[0] == key)
    return {"key": key, "label": label, "done": done, "total": len(rows), "items": rows[:MAX_PEOPLE]}


@router.get("/activity.csv")
async def activity_csv(start: Optional[str] = None, end: Optional[str] = None, _: dict = Viewer):
    from admin.routes import csv_safe
    people = await _participants(start, end)
    done = await _done(set(people))
    buf = io.StringIO()
    w = csv.writer(buf)
    w.writerow(["Name", "Phone", "Signed up (IST)", *[a[1] for a in ACTIVITIES], "Activities done"])
    for u, p in sorted(people.items(), key=lambda x: _utc(x[1].get("created_at")) or utcnow()):
        marks = ["yes" if u in done[a[0]] else "" for a in ACTIVITIES]
        joined = _utc(p.get("created_at"))
        w.writerow([csv_safe(p.get("name") or ""), csv_safe(p.get("phone") or ""),
                    joined.astimezone(IST).strftime("%d %b %Y %H:%M") if joined else "", *marks, marks.count("yes")])
    name = f"activity-{start or 'all'}-{end or 'now'}.csv"
    return Response(buf.getvalue(), media_type="text/csv", headers={"Content-Disposition": f'attachment; filename="{name}"'})


# ------------------------------------------------------------------------------------------------ team viewers ----
def _viewer(u: dict) -> dict:
    return {"id": str(u["_id"]), "name": u.get("name") or "", "phone": u.get("phone") or "",
            "active": (u.get("status") or "active") != "revoked", "switched": bool(u.get("viewer_was")),
            "added_at": iso(u.get("viewer_since") or u.get("created_at")), "last_login_at": iso(u.get("last_login_at"))}


@router.get("/viewers")
async def viewers(_: dict = Admin):
    cur = db().users.find({"role": "viewer"}).sort("name", 1)
    return {"items": [_viewer(u) async for u in cur]}


class ViewerIn(BaseModel):
    name: str = Field(..., min_length=1, max_length=80)
    phone: str = Field(..., max_length=20)


@router.post("/viewers")
async def add_viewer(body: ViewerIn, admin: dict = Admin):
    try:
        phone = normalise_in_mobile(body.phone)
    except InvalidPhone as e:
        raise InvalidInput(str(e), code="phone") from None
    d = db()
    now = utcnow()
    u = await d.users.find_one({"phone": phone})
    role = (u or {}).get("role") or "user"
    if u and role == "admin":
        raise Conflict("This number is an admin already: admins see Activity too.", code="already_admin")
    if u and role == "coach":
        raise Conflict("This number is a coach. Use the teammate's other number.", code="phone_in_use")
    if u and role == "viewer" and (u.get("status") or "active") != "revoked":
        raise Conflict("This number is a team viewer already.", code="already_viewer")
    if u and role == "viewer":                                # removed before: back on
        await d.users.update_one({"_id": u["_id"]}, {"$set": {"status": "active", "name": body.name.strip(), "viewer_since": now}})
    elif u:                                                   # a member account (e.g. signed up to try the Desk)
        await d.users.update_one({"_id": u["_id"]}, {"$set": {"role": "viewer", "viewer_was": role, "viewer_since": now,
                                                               "name": body.name.strip()}})
    else:
        res = await d.users.insert_one({"phone": phone, "name": body.name.strip(), "role": "viewer", "status": "active",
                                        "created_by": str(admin["_id"]), "created_at": now, "viewer_since": now,
                                        "acquisition": {"source": "staff"}})
        u = {"_id": res.inserted_id}
    await events.track(d, "viewer_added", user_id=str(u["_id"]), props={"by": str(admin["_id"]), "switched": bool(u.get("phone"))})
    return _viewer(await d.users.find_one({"_id": u["_id"]}))


@router.delete("/viewers/{viewer_id}")
async def remove_viewer(viewer_id: str, admin: dict = Admin):
    d = db()
    u = await d.users.find_one({"_id": oid(viewer_id), "role": "viewer"}) if oid(viewer_id) else None
    if not u:
        raise NotFound("Team viewer not found.")
    if u.get("viewer_was"):                                   # was a member account: give it back
        await d.users.update_one({"_id": u["_id"]}, {"$set": {"role": u["viewer_was"]}, "$unset": {"viewer_was": ""}})
    else:
        await d.users.update_one({"_id": u["_id"]}, {"$set": {"status": "revoked"}})
    await events.track(d, "viewer_removed", user_id=viewer_id, props={"by": str(admin["_id"])})
    return {"ok": True}
