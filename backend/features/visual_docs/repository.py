"""Data access for Visual Builder documents.

    visual_docs    {_id, user_id, title, blocks: [{id, type: text, text} | {id, type: visual, visual, from}], at, updated_at}
    visual_sets    {_id, user_id, doc_id, block_id, text, want, ideas: [{family, shape, data}], at}   one per use of a visual
    visual_brands  {_id: user_id, name, colors, bg, font, look, updated_at}
"""
from __future__ import annotations

from typing import Optional

from core.repository import Repository
from growth.clock import utcnow

SETS_KEPT = 20          # the newest sets of a document that its page brings back


class VisualDocRepository(Repository):
    async def count(self, user_id: str) -> int:
        return await self.db.visual_docs.count_documents({"user_id": user_id})

    async def listing(self, user_id: str) -> list[dict]:
        return [x async for x in self.db.visual_docs.find({"user_id": user_id}).sort("updated_at", -1).limit(200)]

    async def get(self, user_id: str, doc_id: str) -> Optional[dict]:
        return await self.db.visual_docs.find_one({"_id": doc_id, "user_id": user_id})

    async def add(self, doc: dict) -> None:
        await self.db.visual_docs.insert_one(doc)

    async def save(self, user_id: str, doc_id: str, title: str, blocks: list[dict]) -> bool:
        res = await self.db.visual_docs.update_one({"_id": doc_id, "user_id": user_id},
                                                   {"$set": {"title": title, "blocks": blocks, "updated_at": utcnow()}})
        return res.matched_count > 0

    async def remove(self, user_id: str, doc_id: str) -> None:
        await self.db.visual_sets.delete_many({"doc_id": doc_id, "user_id": user_id})
        await self.db.visual_docs.delete_one({"_id": doc_id, "user_id": user_id})

    async def option(self, user_id: str) -> Optional[dict]:
        """The niche option they chose in Niche Snapshot."""
        snap = await self.db.snapshots.find_one({"user_id": user_id}, sort=[("at", -1)])
        opts = (snap or {}).get("options") or []
        return opts[min(int(snap.get("chosen") or 0), len(opts) - 1)] if opts else None

    async def method(self, key: str) -> Optional[dict]:
        return ((await self.db.practice_methods.find_one({"_id": key})) or {}).get("data")

    async def add_set(self, row: dict) -> None:
        await self.db.visual_sets.insert_one(row)

    async def sets(self, user_id: str, doc_id: str) -> list[dict]:
        return [x async for x in self.db.visual_sets.find({"doc_id": doc_id, "user_id": user_id}).sort("at", -1).limit(SETS_KEPT)]

    async def brand(self, user_id: str) -> Optional[dict]:
        return await self.db.visual_brands.find_one({"_id": user_id})

    async def save_brand(self, user_id: str, body: dict) -> None:
        await self.db.visual_brands.update_one({"_id": user_id}, {"$set": {**body, "user_id": user_id, "updated_at": utcnow()}}, upsert=True)
