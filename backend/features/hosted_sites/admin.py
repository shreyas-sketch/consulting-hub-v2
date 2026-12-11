"""Admin › Websites (handoff A10): every hosted site with take-offline, and the review of the 100 layout templates.

Only approved templates are handed to members; while none is approved, all 100 are used. Previews render a template
with fixed sample consultants (engine/samples.json), so layouts compare like for like.
"""
from __future__ import annotations

import json
from pathlib import Path

from fastapi import APIRouter, Depends
from pydantic import BaseModel

from core.deps import admin_dep
from core.errors import InvalidInput, NotFound
from state import db
from util import oid

from . import service as S
from .engine import designs as sd
from .engine.render import render_page, seed_from

router = APIRouter(tags=["website-admin"])
SAMPLES = json.loads((Path(__file__).parent / "engine" / "samples.json").read_text())


class StatusIn(BaseModel):
    status: str


class BatchIn(BaseModel):
    batch: int


class VisibilityIn(BaseModel):
    online: bool


def _who(admin: dict) -> str:
    return admin.get("email") or admin.get("phone") or str(admin.get("_id"))


async def _people(user_ids: list[str]) -> dict:
    ids = [oid(u) for u in user_ids if oid(u)]
    return {str(u["_id"]): u async for u in db().users.find({"_id": {"$in": ids}}, {"name": 1, "email": 1, "phone": 1})}


@router.get("/admin/hosted-sites")
async def admin_sites(_: dict = Depends(admin_dep())):
    rows = await db().hosted_sites.find({"slug": {"$exists": True}}, {"_id": 0, "pages": 0, "answers": 0}).sort("created_at", -1).to_list(5000)
    users = await _people([r["user_id"] for r in rows])
    counts = {c["_id"]: c["n"] async for c in db().site_enquiries.aggregate([{"$group": {"_id": "$site_id", "n": {"$sum": 1}}}])}
    out = []
    for r in rows:
        u = users.get(r["user_id"]) or {}
        out.append({"id": r["id"], "slug": r["slug"], "status": r.get("status"), "industry_label": S.public_view(r)["industry_label"],
                    "online": bool(r.get("online")), "admin_offline": bool(r.get("admin_offline")), "template": r.get("template"),
                    "palette": r.get("palette"), "industry": (r.get("frame") or {}).get("industry"),
                    "name": u.get("name") or r.get("owner_name") or "", "email": u.get("email") or "", "phone": u.get("phone") or "",
                    "extra_pages": len(S.extra_live(r)), "enquiries": counts.get(r["id"], 0), "updated_at": r.get("updated_at"),
                    "loadtest": bool(r.get("loadtest"))})
    return {"sites": out}


@router.post("/admin/hosted-sites/{site_id}/visibility")
async def admin_visibility(site_id: str, body: VisibilityIn, _: dict = Depends(admin_dep())):
    r = await db().hosted_sites.update_one({"id": site_id, "pages": {"$exists": True}},
                                           {"$set": {"online": body.online, "admin_offline": not body.online, "updated_at": S.now()}})
    if not r.matched_count:
        raise NotFound("Website not found.")
    return {"ok": True}


@router.get("/admin/site-templates")
async def admin_site_templates(_: dict = Depends(admin_dep())):
    """The 100 templates, their review status and which members hold each one."""
    status = {r["n"]: r async for r in db().site_template_status.find({}, {"_id": 0})}
    rows = await db().hosted_sites.find({"template": {"$exists": True}, "loadtest": {"$ne": True}},
                                        {"_id": 0, "user_id": 1, "template": 1, "owner_name": 1}).to_list(5000)
    people = await _people([r["user_id"] for r in rows])
    held: dict = {}
    for r in rows:
        u = people.get(r["user_id"]) or {}
        held.setdefault(r["template"], []).append({"name": u.get("name") or r.get("owner_name") or "", "email": u.get("email") or ""})
    pool = await S.approved_templates(db())
    usage = {n: len(held.get(n, [])) for n in (pool or range(1, sd.BUILT + 1))}
    nxt = min(usage, key=lambda n: (usage[n], n)) if usage else None
    return {
        "built": sd.BUILT, "planned": sd.PLANNED, "batch_size": sd.BATCH, "approved": len(pool), "next": nxt,
        "samples": [x["name"] for x in SAMPLES], "pages": list(SAMPLES[0]["pages"].keys()),
        "templates": [{**sd.describe(n), "status": (status.get(n) or {}).get("status", "awaiting"), "assigned": held.get(n, [])}
                      for n in range(1, sd.BUILT + 1)],
    }


@router.get("/admin/site-templates/{n}/preview")
async def admin_site_template_preview(n: int, sample: int = 0, page: str = "home", _: dict = Depends(admin_dep())):
    if not 1 <= n <= sd.BUILT or not 0 <= sample < len(SAMPLES) or page not in SAMPLES[sample]["pages"]:
        raise NotFound("No such template preview.")
    body, _v = render_page(SAMPLES[sample]["pages"][page], seed_from(f"template-{n}"), {"v": 2, "n": n})
    return {"n": n, "html": '<!doctype html><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><body style="margin:0">' + body}


@router.post("/admin/site-templates/approve-batch")
async def admin_approve_batch(body: BatchIn, admin: dict = Depends(admin_dep())):
    """Approve every template of a batch that has not been rejected."""
    nums = [n for n in range((body.batch - 1) * sd.BATCH + 1, body.batch * sd.BATCH + 1) if 1 <= n <= sd.BUILT]
    if not nums:
        raise NotFound("No such batch.")
    rejected = {r["n"] async for r in db().site_template_status.find({"n": {"$in": nums}, "status": "rejected"}, {"_id": 0, "n": 1})}
    t = S.now()
    for n in nums:
        if n not in rejected:
            await db().site_template_status.update_one({"n": n}, {"$set": {"status": "approved", "updated_by": _who(admin), "updated_at": t}}, upsert=True)
    return {"approved": [n for n in nums if n not in rejected], "skipped_rejected": sorted(rejected)}


@router.post("/admin/site-templates/{n}/status")
async def admin_template_status(n: int, body: StatusIn, admin: dict = Depends(admin_dep())):
    if not 1 <= n <= sd.BUILT or body.status not in ("approved", "rejected", "awaiting"):
        raise InvalidInput("Unknown template or status.")
    await db().site_template_status.update_one({"n": n}, {"$set": {"status": body.status, "updated_by": _who(admin), "updated_at": S.now()}},
                                               upsert=True)
    return {"n": n, "status": body.status}
