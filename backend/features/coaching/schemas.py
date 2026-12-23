"""Request bodies and response shapes for coaches and the coach view (never raw Mongo documents)."""
from __future__ import annotations

import re
from typing import Literal, Optional, Union

from pydantic import BaseModel, Field

import plans
from util import inr, iso

from ..questionnaire.schemas import status_of

# The tools a coach checks off for an attendee: the event day's activities, the same ones as Admin › Activity.
# A framework case is its event plus the framework ("framework_saved:market-fit"), see repository.activity_summary.
TOOLS = {"readiness_done": "Readiness Score", "snapshot_run": "Niche Snapshot",
         "framework_saved:market-fit": "Case: Market Fit", "framework_saved:concentration-risk": "Case: Concentration Risk Rule",
         "framework_saved:growth-compass": "Case: Growth Compass", "framework_proposal": "Proposal",
         "linkedin_reviewed": "LinkedIn Review", "goal_saved": "Goal Map", "li_week_made": "LinkedIn Posts",
         "brief_made": "Meeting Brief", "plan_of_action_made": "Plan of Action"}
# Not part of the count (closed on the event day, or a page view), but still what they did: the X-Ray hears about them.
OTHER_TOOLS = {"case_answered": "Live case", "linkedin_checked": "LinkedIn Score", "file_viewed": "My Consulting File"}
TOOL_EVENTS = sorted({k.split(":")[0] for k in (*TOOLS, *OTHER_TOOLS)})

# Activity a coach never needs to see: page loads and login-code plumbing.
HIDDEN = ("page_view", "otp_requested", "otp_failed", "staff_login")


class CoachIn(BaseModel):
    name: str = Field(..., min_length=2, max_length=80)
    phone: str = Field(..., min_length=10, max_length=20)


class CoachEdit(BaseModel):
    name: Optional[str] = Field(None, min_length=2, max_length=80)
    active: Optional[bool] = None


class AssignIn(BaseModel):
    user_ids: list[str] = Field(..., min_length=1, max_length=500)
    coach_id: Optional[str] = Field(None, max_length=40)          # None = take them off their coach


class CallIn(BaseModel):
    kind: Literal["debrief", "followup"]
    done: bool


class DirectionEdit(BaseModel):
    """The coach's changes to the written parts: a value replaces the written one; null (or the written text again)
    goes back to what was written. Lists are one item per line."""
    edits: dict[str, Optional[Union[str, list[str]]]] = Field(..., max_length=20)


class DirectionRegen(BaseModel):
    keep_edits: bool = True


class DirectionShared(BaseModel):
    shared: bool


class DirectionSettings(BaseModel):
    direction_report: dict


def coach(c: dict, attendees: int = 0) -> dict:
    return {"id": str(c["_id"]), "name": c.get("name"), "phone": c.get("phone"),
            "active": (c.get("status") or "active") != "revoked", "attendees": attendees,
            "created_at": iso(c.get("created_at")), "last_login_at": iso(c.get("last_login_at"))}


def calls(u: dict) -> dict:
    c = u.get("coach_calls") or {}
    return {k: iso((c.get(k) or {}).get("done_at")) for k in ("debrief", "followup")}


def attendee_row(u: dict, *, q: Optional[dict], coaches: dict[str, str], activity: Optional[dict] = None,
                 xray_at=None, plan_at=None) -> dict:
    """One line in a list: the admin's assign list and the coach's own list."""
    act = activity or {}
    used = [TOOLS[t] for t in TOOLS if t in (act.get("tools") or [])]
    cid = u.get("coach_id")
    return {"id": str(u["_id"]), "name": u.get("name"), "phone": u.get("phone"), "email": u.get("email"),
            "joined": iso(u.get("created_at")), "last_login_at": iso(u.get("last_login_at")),
            "coach": {"id": cid, "name": coaches.get(cid)} if cid else None,
            "questionnaire": status_of(q), "calls": calls(u), "tools_used": used, "tools_total": len(TOOLS),
            "last_active": iso(act.get("last")), "xray_at": iso(xray_at), "plan_at": iso(plan_at)}


def _plan(p) -> str:
    return plans.LABELS.get(p, str(p or "a plan"))


def _num(v) -> Optional[str]:
    return None if v is None or v == "" else str(v)


def activity_line(name: str, props: dict) -> str:
    """One event in plain words, e.g. "Readiness Score: 38/60", "Tried a paid tool: Website Builder"."""
    p = props or {}
    if name == "signup":
        return "Signed up"
    if name == "login":
        return "Logged in"
    if name == "questionnaire_started":
        return "Started the questionnaire"
    if name == "questionnaire_submitted":
        return "Sent the questionnaire"
    if name == "readiness_done":
        return f"Readiness Score: {p['total']}/60" if _num(p.get("total")) else "Readiness Score done"
    if name == "snapshot_run":
        return f"Niche Snapshot: {p['top_niche']}" if p.get("top_niche") else "Niche Snapshot done"
    if name == "goal_saved":
        g = p.get("monthly_goal_inr")
        return f"Goal Map: {inr(g)} a month" if isinstance(g, (int, float)) and g > 0 else "Goal Map saved"
    if name == "case_answered":
        return f"Solved a case: {p['score']}/10" if _num(p.get("score")) else "Solved a case"
    if name == "brief_made":
        return f"Meeting Brief on {p['company']}" if p.get("company") else "Meeting Brief made"
    if name in ("linkedin_checked", "linkedin_reviewed"):
        what = "LinkedIn Score" if name == "linkedin_checked" else "LinkedIn Review"
        return f"{what}: {p['score']}/100" if _num(p.get("score")) else f"{what} done"
    if name == "file_viewed":
        return "Opened My Consulting File"
    if name == "tool_opened":
        return f"Opened {p['tool']}" if p.get("tool") else "Opened a tool"
    if name == "locked_hit":
        return f"Tried a paid tool: {plans.FEATURE_NAMES.get(p.get('feature'), p.get('feature') or 'a tool')}"
    if name == "limit_hit":
        return f"Used up {plans.FEATURE_NAMES.get(p.get('feature'), p.get('feature') or 'a tool')}"
    if name == "upgrade_viewed":
        return "Looked at the plans"
    if name in ("checkout_opened", "checkout_started"):
        return f"Started paying for {_plan(p.get('plan'))}"
    if name == "payment_captured":
        return f"Paid for {_plan(p.get('plan'))}"
    if name == "subscription_activated":
        return f"{_plan(p.get('plan'))} started"
    if name == "subscription_cancelled":
        return f"Cancelled {_plan(p.get('plan'))}"
    from growth.events import EVENTS
    desc = EVENTS.get(name, name.replace("_", " "))
    return re.sub(r"\s*(\(props[^)]*\)|— client)\s*", " ", desc).strip()


def activity(e: dict) -> dict:
    return {"at": iso(e.get("ts")), "name": e["name"], "text": activity_line(e["name"], e.get("props") or {})}


def xray(doc: Optional[dict]) -> Optional[dict]:
    if not doc:
        return None
    return {"id": doc["_id"], "at": iso(doc["at"]), "report": doc["report"], "facts": doc.get("facts") or {}}
