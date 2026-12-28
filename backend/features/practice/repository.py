"""Data access for Practice in Pictures.

    practice_methods {_id: "<user_id>:<niche hash>", user_id, data, at}     "how I work", written once for each niche
"""
from __future__ import annotations

from typing import Optional

from core.repository import Repository
from growth.clock import utcnow


class PracticeRepository(Repository):
    async def saved(self, user_id: str) -> dict:
        """What the other tools saved: the chosen niche option, the latest readiness, the goal, the questionnaire."""
        snap = await self.db.snapshots.find_one({"user_id": user_id}, sort=[("at", -1)])
        opts = (snap or {}).get("options") or []
        option = opts[min(int(snap.get("chosen") or 0), len(opts) - 1)] if opts else None
        quest = await self.db.questionnaires.find_one({"_id": user_id}) or {}
        return {"option": option if option and option.get("niche") else None,
                "readiness": await self.db.readiness.find_one({"user_id": user_id}, sort=[("at", -1)]),
                "goal": await self.db.goals.find_one({"_id": user_id}),
                "answers": quest.get("answers") or None}

    async def method(self, key: str) -> Optional[dict]:
        return await self.db.practice_methods.find_one({"_id": key})

    async def methods(self, user_id: str) -> int:
        return await self.db.practice_methods.count_documents({"user_id": user_id})

    async def save_method(self, key: str, user_id: str, data: dict) -> None:
        await self.db.practice_methods.replace_one({"_id": key}, {"_id": key, "user_id": user_id, "data": data, "at": utcnow()}, upsert=True)
