"""Data access for the questionnaire.

    questionnaires {_id: user_id, answers: {key: value | [values]}, status: draft|submitted,
                    started_at, updated_at, submitted_at?}

One document per member. Every write is a single conditional upsert on `status != submitted`: once submitted, the
upsert collides with the existing `_id` (DuplicateKeyError), so nothing can change the answers afterwards, and two
submits at the same moment can't both win.
"""
from __future__ import annotations

from typing import Optional

from pymongo.errors import DuplicateKeyError

from core.repository import Repository
from growth.clock import utcnow

OPEN = {"status": {"$ne": "submitted"}}


class AlreadySubmitted(Exception):
    pass


class QuestionnaireRepository(Repository):
    async def get(self, user_id: str) -> Optional[dict]:
        return await self.db.questionnaires.find_one({"_id": user_id})

    async def save_draft(self, user_id: str, answers: dict, cleared: list[str]) -> dict:
        now = utcnow()
        update: dict = {"$set": {"status": "draft", "updated_at": now, **{f"answers.{k}": v for k, v in answers.items()}},
                        "$setOnInsert": {"started_at": now}}
        if cleared:
            update["$unset"] = {f"answers.{k}": "" for k in cleared}
        try:
            await self.db.questionnaires.update_one({"_id": user_id, **OPEN}, update, upsert=True)
        except DuplicateKeyError:
            raise AlreadySubmitted from None
        return await self.get(user_id) or {}

    async def submit(self, user_id: str, answers: dict) -> dict:
        now = utcnow()
        try:
            await self.db.questionnaires.update_one(
                {"_id": user_id, **OPEN},
                {"$set": {"answers": answers, "status": "submitted", "submitted_at": now, "updated_at": now},
                 "$setOnInsert": {"started_at": now}},
                upsert=True)
        except DuplicateKeyError:
            raise AlreadySubmitted from None
        return await self.get(user_id) or {}
