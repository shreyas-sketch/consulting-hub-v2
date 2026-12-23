"""Data access for coaches, their attendees, call ticks and X-Rays.

    users      coach:    {phone, name, role: "coach", status active|revoked, created_by, created_at}
               attendee: {..., role: "user", coach_id?: str, coach_assigned_at?, coach_assigned_by?,
                          coach_calls?: {debrief|followup: {done_at, by}}}
    xrays      {_id, user_id (the attendee), coach_id, by, report: {...}, facts: {...}, at}

The coach of an attendee lives on the attendee's user document, so an attendee always has at most one coach and
moving them is one write.
"""
from __future__ import annotations

import re
from datetime import datetime
from typing import Any, Optional

from bson import ObjectId
from bson.errors import InvalidId

import indexes
from core.repository import Repository
from growth.clock import utcnow

indexes.register("users", [("coach_id", 1)], {"sparse": True})
indexes.register("xrays", [("user_id", 1), ("at", -1)])

ATTENDEE = {"role": {"$in": ["user", None]}}
PAGE = 50


def oid(v: str) -> Optional[ObjectId]:
    try:
        return ObjectId(v)
    except (InvalidId, TypeError):
        return None


class CoachingRepository(Repository):
    # ---------------------------------------------------------------------------------------------- coaches ----
    async def coaches(self) -> list[dict]:
        return [c async for c in self.db.users.find({"role": "coach"}).sort("name", 1)]

    async def coach(self, coach_id: str) -> Optional[dict]:
        _id = oid(coach_id)
        return await self.db.users.find_one({"_id": _id, "role": "coach"}) if _id else None

    async def by_phone(self, phone: str) -> Optional[dict]:
        return await self.db.users.find_one({"phone": phone})

    async def add_coach(self, *, phone: str, name: str, by: str) -> dict:
        doc = {"phone": phone, "name": name, "role": "coach", "status": "active", "created_by": by,
               "created_at": utcnow(), "acquisition": {"source": "staff"}}
        res = await self.db.users.insert_one(doc)
        doc["_id"] = res.inserted_id
        return doc

    async def update_coach(self, coach_id: str, fields: dict) -> None:
        await self.db.users.update_one({"_id": oid(coach_id), "role": "coach"}, {"$set": fields})

    async def counts_by_coach(self) -> dict[str, int]:
        out: dict[str, int] = {}
        async for row in self.db.users.aggregate([{"$match": {"coach_id": {"$type": "string"}}},
                                                   {"$group": {"_id": "$coach_id", "n": {"$sum": 1}}}]):
            out[row["_id"]] = row["n"]
        return out

    # -------------------------------------------------------------------------------------------- attendees ----
    async def attendee(self, user_id: str) -> Optional[dict]:
        _id = oid(user_id)
        return await self.db.users.find_one({"_id": _id, **ATTENDEE}) if _id else None

    async def attendees_page(self, *, q: str = "", coach: str = "all", page: int = 1) -> tuple[list[dict], int]:
        flt: dict[str, Any] = dict(ATTENDEE)
        if q:
            rx = {"$regex": re.escape(q.strip().lstrip("+").replace(" ", "")), "$options": "i"}
            flt["$or"] = [{"phone": rx}, {"name": {"$regex": re.escape(q.strip()), "$options": "i"}}]
        if coach == "none":
            flt["coach_id"] = {"$in": [None]}
        elif coach != "all":
            flt["coach_id"] = coach
        total = await self.db.users.count_documents(flt)
        cur = self.db.users.find(flt).sort("created_at", -1).skip((page - 1) * PAGE).limit(PAGE)
        return [u async for u in cur], total

    async def of_coach(self, coach_id: Optional[str], limit: int = 2000) -> list[dict]:
        """A coach's attendees, newest first. None = every attendee who has a coach (admin)."""
        flt = {**ATTENDEE, "coach_id": coach_id if coach_id else {"$type": "string"}}
        return [u async for u in self.db.users.find(flt).sort("created_at", -1).limit(limit)]

    async def assign(self, user_ids: list[ObjectId], coach_id: Optional[str], by: str) -> int:
        flt = {"_id": {"$in": user_ids}, **ATTENDEE}
        if coach_id:
            upd = {"$set": {"coach_id": coach_id, "coach_assigned_at": utcnow(), "coach_assigned_by": by}}
        else:
            upd = {"$unset": {"coach_id": "", "coach_assigned_at": "", "coach_assigned_by": ""}}
        res = await self.db.users.update_many(flt, upd)
        return res.matched_count

    async def set_call(self, user_id: str, kind: str, done: bool, by: str) -> None:
        if done:
            upd = {"$set": {f"coach_calls.{kind}": {"done_at": utcnow(), "by": by}}}
        else:
            upd = {"$unset": {f"coach_calls.{kind}": ""}}
        await self.db.users.update_one({"_id": oid(user_id)}, upd)

    # ------------------------------------------------------------------------------------- what they did ----
    async def questionnaires(self, user_ids: list[str]) -> dict[str, dict]:
        return {d["_id"]: d async for d in self.db.questionnaires.find({"_id": {"$in": user_ids}})}

    async def questionnaire(self, user_id: str) -> Optional[dict]:
        return await self.db.questionnaires.find_one({"_id": user_id})

    async def activity_summary(self, user_ids: list[str], tool_events: list[str]) -> dict[str, dict]:
        """user_id → {tools: [event names used, and "framework_saved:<framework>" for each case], last: datetime of the latest event of any kind we show}."""
        out: dict[str, dict] = {}
        pipeline = [{"$match": {"user_id": {"$in": user_ids}, "name": {"$in": tool_events}}},
                    {"$group": {"_id": {"user": "$user_id", "name": "$name", "key": "$props.key"}, "last": {"$max": "$ts"}}}]
        async for row in self.db.events.aggregate(pipeline):
            k = row["_id"]
            got = out.setdefault(k["user"], {"tools": [], "last": row["last"]})
            got["tools"] += [k["name"]] + ([f"{k['name']}:{k['key']}"] if k.get("key") else [])
            got["last"] = max(got["last"], row["last"])
        return out

    async def events(self, user_id: str, hide: tuple[str, ...], limit: int = 120) -> list[dict]:
        cur = self.db.events.find({"user_id": user_id, "name": {"$nin": list(hide)}}).sort("ts", -1).limit(limit)
        return [e async for e in cur]

    async def event_counts(self, user_id: str, names: list[str]) -> dict[str, int]:
        out: dict[str, int] = {}
        async for row in self.db.events.aggregate([{"$match": {"user_id": user_id, "name": {"$in": names}}},
                                                   {"$group": {"_id": "$name", "n": {"$sum": 1}}}]):
            out[row["_id"]] = row["n"]
        return out

    async def locked_features(self, user_id: str) -> list[str]:
        """Paid tools the attendee tried to open (a sign of interest the coach can use)."""
        return await self.db.events.distinct("props.feature", {"user_id": user_id, "name": "locked_hit"})

    # ------------------------------------------------------------------------------------------------ x-ray ----
    async def latest_xray(self, user_id: str) -> Optional[dict]:
        return await self.db.xrays.find_one({"user_id": user_id}, sort=[("at", -1)])

    async def xray_times(self, user_ids: list[str]) -> dict[str, datetime]:
        out: dict[str, datetime] = {}
        async for row in self.db.xrays.aggregate([{"$match": {"user_id": {"$in": user_ids}}},
                                                  {"$group": {"_id": "$user_id", "at": {"$max": "$at"}}}]):
            out[row["_id"]] = row["at"]
        return out

    async def plan_times(self, user_ids: list[str]) -> dict[str, datetime]:
        """user id → when their latest Plan of Action was made."""
        out: dict[str, datetime] = {}
        async for row in self.db.plans_of_action.aggregate([{"$match": {"user_id": {"$in": user_ids}}},
                                                            {"$group": {"_id": "$user_id", "at": {"$max": "$at"}}}]):
            out[row["_id"]] = row["at"]
        return out

    async def add_xray(self, doc: dict) -> None:
        await self.db.xrays.insert_one(doc)

    # --------------------------------------------------------------------------- Consulting Direction Report ----
    async def direction(self, user_id: str) -> Optional[dict]:
        return await self.db.direction_reports.find_one({"_id": user_id})

    async def direction_states(self, user_ids: list[str]) -> dict[str, str]:
        """user id → "shared" or "ready" (no entry: not made yet)."""
        out: dict[str, str] = {}
        async for d in self.db.direction_reports.find({"_id": {"$in": user_ids}}, {"shared_at": 1}):
            out[d["_id"]] = "shared" if d.get("shared_at") else "ready"
        return out

    async def set_direction(self, user_id: str, fields: dict) -> None:
        await self.db.direction_reports.update_one({"_id": user_id}, {"$set": fields})
