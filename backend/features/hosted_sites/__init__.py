"""Website tab (handoff: Website_Tab_Handoff.md). Every member answers a few questions (or reuses their finalized
Niche Blueprint) and gets a live 4-page site at /i/<name>: Home, About, Services, Contact, written by Claude in one
of 100 layout templates with a colour set that suits their industry (one of 53). No two members look alike.
L2 Mentorship adds up to 14 extra pages and paste-ready Employz.ai code for their own domain.

    service.py   queue, writers, build, rendering, views
    copy.py      what Claude is told, and the checks every reply passes before it goes live
    engine/      the design engine (vendored from the source hub)
    admin.py     Admin › Websites: every hosted site, template review

Member (login):   GET /my-website · GET /my-website/slug-available · POST /my-website/build
                  POST|DELETE /my-website/asset/{photo|logo} · POST /my-website/visibility · POST /my-website/colours
                  POST /my-website/pages · DELETE /my-website/pages/{key} · GET /my-website/employz · GET /my-website/enquiries
                  GET /my-website/preview/{page} (the owner's preview: sample testimonials until real ones exist)
Public:           GET /i/{slug}[/{page}] (the site itself) · GET /api/public/sites/{slug}/page/{page}
                  GET /api/public/site-assets/{site_id}/{kind} · POST /api/public/sites/{slug}/enquiry
It replaces the older Website Builder (features/website.py) in the menu; that one still serves its /s/<name> sites.
"""
from __future__ import annotations

import hashlib
import logging
import re
import uuid
from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends, File, Request, UploadFile
from fastapi.responses import HTMLResponse, Response
from pydantic import BaseModel, Field

import indexes
import media
import plans
from core.deps import user_dep
from core.errors import BadRequest, Conflict, Forbidden, InvalidInput, Locked, NotFound, TooManyRequests
from growth import events
from notify import service as notify_service
from state import db

from . import service as S
from .admin import router as admin_router
from .engine import industries as si
from .engine import pages as sp

log = logging.getLogger("hosted_sites")
router = APIRouter(tags=["website"])
public_router = APIRouter(tags=["website-public"])
router.include_router(admin_router)

indexes.register("hosted_sites", [("id", 1)], {"unique": True})
indexes.register("hosted_sites", [("user_id", 1)], {"unique": True})
indexes.register("hosted_sites", [("slug", 1)], {"unique": True, "partialFilterExpression": {"slug": {"$type": "string"}}})
for _f in ("tpl_pal", "ind_pal", "ind_tpl"):          # the no-two-alike rules (handoff A5), even when 10 builds finish together
    indexes.register("hosted_sites", [(_f, 1)], {"unique": True, "partialFilterExpression": {_f: {"$type": "string"}},
                                                 "name": f"uniq_{_f}"})
indexes.register("hosted_sites", [("status", 1), ("queued_at", 1)])
indexes.register("site_page_jobs", [("status", 1), ("queued_at", 1)])
indexes.register("site_enquiries", [("site_id", 1), ("created_at", -1)])
indexes.register("site_enquiries", [("ip_hash", 1), ("created_at", -1)])
indexes.register("site_template_status", [("n", 1)], {"unique": True})

events.register("hosted_site_build", "Website: a member pressed Create / Rebuild (props.rebuild)")
events.register("hosted_site_live", "Website: a site went live after writing (props.rebuild, industry)")
events.register("hosted_site_enquiry", "Website: a visitor sent the enquiry form")
# Enquiries reuse the inbox kind "site_lead" (registered by features.website) and its approved WhatsApp template.

ENQ_PER_IP_HOUR = 5
ENQ_PER_SITE_DAY = 100


class Answers(BaseModel):
    display_name: str = Field(default="", max_length=80)
    what_you_do: str = Field(default="", max_length=2000)
    services: str = Field(default="", max_length=3000)
    proof: str = Field(default="", max_length=3000)
    about: str = Field(default="", max_length=3000)
    email: str = Field(default="", max_length=120)
    phone: str = Field(default="", max_length=30)
    linkedin: str = Field(default="", max_length=200)
    city: str = Field(default="", max_length=80)
    booking_url: str = Field(default="", max_length=300)
    use_niche: bool = True


class BuildIn(BaseModel):
    slug: str = Field(max_length=80)
    answers: Answers


class PageIn(BaseModel):
    key: str
    answers: dict = Field(default_factory=dict)


class VisibilityIn(BaseModel):
    online: bool


class EnquiryIn(BaseModel):
    name: str = Field(min_length=2, max_length=80)
    email: str = Field(min_length=5, max_length=120, pattern=r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
    phone: str = Field(default="", max_length=30)
    message: str = Field(min_length=5, max_length=2000)
    website: str = Field(default="", max_length=200)  # honeypot: real visitors never see it


def _uid(user: dict) -> str:
    return str(user["_id"])


async def _mine(user: dict):
    return await db().hosted_sites.find_one({"user_id": _uid(user)}, {"_id": 0})


async def _ensure(user: dict) -> dict:
    doc = await _mine(user)
    if not doc:
        doc = {"id": str(uuid.uuid4()), "user_id": _uid(user), "owner_name": user.get("name") or "", "status": "draft",
               "online": False, "created_at": S.now(), "updated_at": S.now()}
        try:
            await db().hosted_sites.insert_one(dict(doc))
        except Exception:  # noqa: BLE001 — a double click made it in the same instant
            doc = await _mine(user)
    return doc


async def _view(user: dict) -> dict:
    doc = await _mine(user)
    n = await db().site_enquiries.count_documents({"site_id": doc["id"]}) if doc else 0
    return {"site": S.public_view(doc, n, await S.position_of(db(), doc))}


async def _need_mentee(user: dict, what: str) -> None:
    if not await S.is_mentee(db(), user):
        raise Locked(f"{what} are part of the L2 Mentorship.", feature="website_extras", plan_needed="l2")


async def _open(user: dict = Depends(user_dep())) -> dict:
    """Building or changing a website: only while the team has the Website tab open for this person (Admin ›
    Members › Open tools, or Admin › Switches › "Website tab for every account"). Live sites stay live."""
    await plans.require(db(), user, "my_website")
    return user


# ---------------------------------------------------------------------------------------------------- member ----
@router.get("/my-website")
async def my_website(user: dict = Depends(user_dep())):
    mentee = await S.is_mentee(db(), user)
    return {"employz": mentee, "page_types": sp.types_view() if mentee else [], **(await _view(user)),
            "has_niche": bool(await S.niche_of(db(), user)), "default_name": user.get("name") or "",
            "default_email": user.get("email") or ""}


@router.get("/my-website/slug-available")
async def slug_available(slug: str = "", user: dict = Depends(user_dep())):
    s = S.clean_slug(slug[:80])
    problem = S.slug_problem(s)
    if not problem and await db().hosted_sites.find_one({"slug": s, "user_id": {"$ne": _uid(user)}}, {"_id": 0, "id": 1}):
        problem = "That name is already taken."
    return {"slug": s, "available": not problem, "message": problem}


@router.post("/my-website/build")
async def build_website(body: BuildIn, user: dict = Depends(_open)):
    slug = S.clean_slug(body.slug)
    problem = S.slug_problem(slug)
    if problem:
        raise InvalidInput(problem, code="slug")
    if await db().hosted_sites.find_one({"slug": slug, "user_id": {"$ne": _uid(user)}}, {"_id": 0, "id": 1}):
        raise Conflict("That website name is already taken.", code="slug_taken")
    a = {k: (v.strip() if isinstance(v, str) else v) for k, v in body.answers.model_dump().items()}
    niche = await S.niche_of(db(), user)
    if not (niche and a["use_niche"]) and len(a["what_you_do"]) < 30:
        raise InvalidInput("Tell us what you do and who you help (at least a sentence or two).", code="what_you_do")
    if not a["email"] and not a["phone"]:
        raise InvalidInput("Add an email or a phone number so visitors can reach you.", code="contact")
    for key in ("linkedin", "booking_url"):
        if a[key] and not re.match(r"^https?://", a[key], re.I):
            a[key] = "https://" + a[key]
        if a[key] and not re.match(r"^https?://[^\s<>\"']+$", a[key], re.I):
            raise InvalidInput("That link doesn't look right. Paste the full address.", code=key)
    doc = await _ensure(user)
    if doc.get("status") in ("queued", "building"):
        raise Conflict("Your website is already being written. Please wait a minute.", code="busy")
    a["display_name"] = a["display_name"] or user.get("name") or ""
    t = S.now()
    fresh = {"slug": slug, "answers": a, "owner_name": user.get("name") or "", "status": "queued", "queued_at": t, "attempts": 0,
             "first_started_at": None, "live_at": None, "error": None, "updated_at": t}
    if user.get("loadtest"):
        fresh["loadtest"] = True
    from pymongo.errors import DuplicateKeyError
    try:
        await db().hosted_sites.update_one({"id": doc["id"]}, {"$set": fresh})
    except DuplicateKeyError:  # someone took the name in the same instant
        raise Conflict("That website name is already taken.", code="slug_taken") from None
    await events.track(db(), "hosted_site_build", user_id=_uid(user), props={"rebuild": bool(doc.get("pages"))})
    return await _view(user)


@router.post("/my-website/asset/{kind}")
async def upload_asset(kind: str, file: UploadFile = File(...), user: dict = Depends(_open)):
    if kind not in ("photo", "logo"):
        raise NotFound("Unknown upload.")
    if file.content_type not in S.IMAGE_TYPES:
        raise BadRequest("Upload a PNG, JPG or WebP image.", code="type")
    data = await file.read(S.MAX_IMAGE + 1)
    if not data or len(data) > S.MAX_IMAGE:
        raise BadRequest("The image must be under 5 MB.", code="size")
    doc = await _ensure(user)
    old = ((doc.get("assets") or {}).get(kind) or {}).get("blob")
    blob = await media.save_blob(db(), user_id=_uid(user), kind=f"hosted_site_{kind}", content_type=file.content_type,
                                 data=data, name=f"{kind}.{S.IMAGE_TYPES[file.content_type]}", public=True)
    v = uuid.uuid4().hex[:8]
    await db().hosted_sites.update_one({"id": doc["id"]}, {"$set": {f"assets.{kind}": {"blob": blob, "type": file.content_type, "v": v},
                                                                    "updated_at": S.now()}})
    await media.delete_blob(db(), old)
    return await _view(user)


@router.delete("/my-website/asset/{kind}")
async def remove_asset(kind: str, user: dict = Depends(_open)):
    if kind not in ("photo", "logo"):
        raise NotFound("Unknown upload.")
    doc = await _mine(user)
    if doc:
        await db().hosted_sites.update_one({"id": doc["id"]}, {"$unset": {f"assets.{kind}": ""}, "$set": {"updated_at": S.now()}})
        await media.delete_blob(db(), ((doc.get("assets") or {}).get(kind) or {}).get("blob"))
    return await _view(user)


@router.post("/my-website/visibility")
async def set_visibility(body: VisibilityIn, user: dict = Depends(_open)):
    doc = await _mine(user)
    if not doc or not doc.get("pages"):
        raise BadRequest("Build your website first.", code="no_site")
    if body.online and doc.get("admin_offline"):
        raise Forbidden("This website was taken offline by the Desk team. Please contact them.", code="admin_offline")
    await db().hosted_sites.update_one({"id": doc["id"]}, {"$set": {"online": body.online, "updated_at": S.now()}})
    return await _view(user)


@router.post("/my-website/pages")
async def add_page(body: PageIn, user: dict = Depends(_open)):
    await _need_mentee(user, "Extra pages")
    if body.key not in sp.PAGE_TYPES:
        raise InvalidInput("Choose a page from the list.", code="key")
    doc = await _mine(user)
    if not doc or doc.get("status") != "live" or not doc.get("template"):
        raise BadRequest("Extra pages can be added once your website is live.", code="not_live")
    entry = (doc.get("extra") or {}).get(body.key) or {}
    if entry.get("status") in ("queued", "building"):
        raise Conflict("This page is already being written.", code="busy")
    ids = {q["id"] for q in sp.PAGE_TYPES[body.key][3]}
    answers = {k: str(v).strip()[:3000] for k, v in body.answers.items() if k in ids and str(v).strip()}
    field, t = f"extra.{body.key}", S.now()
    if body.key == "privacy":  # a standard page: no writing needed
        name = doc["answers"].get("display_name") or doc.get("owner_name") or "the consultant"
        await db().hosted_sites.update_one({"id": doc["id"]}, {"$set": {
            field: {"answers": answers, "status": "live", "sections": sp.privacy_sections(name, doc["answers"], answers.get("business", "")),
                    "seo": f"Privacy policy and terms of use for the website of {name}."}, "updated_at": t}})
    else:
        job = str(uuid.uuid4())
        await db().site_page_jobs.delete_many({"site_id": doc["id"], "key": body.key})
        await db().hosted_sites.update_one({"id": doc["id"]}, {"$set": {f"{field}.answers": answers, f"{field}.status": "queued",
                                                                        f"{field}.job": job, f"{field}.error": None}})
        await db().site_page_jobs.insert_one({"id": job, "site_id": doc["id"], "key": body.key, "status": "queued", "queued_at": t, "attempts": 0})
    return await _view(user)


@router.delete("/my-website/pages/{key}")
async def remove_page(key: str, user: dict = Depends(_open)):
    doc = await _mine(user)
    if not doc or key not in sp.PAGE_TYPES or key not in (doc.get("extra") or {}):
        raise NotFound("Page not found.")
    await db().site_page_jobs.delete_many({"site_id": doc["id"], "key": key})
    await db().hosted_sites.update_one({"id": doc["id"]}, {"$unset": {f"extra.{key}": ""}, "$set": {"updated_at": S.now()}})
    return await _view(user)


@router.post("/my-website/colours")
async def different_colours(user: dict = Depends(_open)):
    """Next colour set of the member's industry that no site in that industry or on that template has, and this site has not had."""
    from pymongo.errors import DuplicateKeyError
    doc = await _mine(user)
    if not doc or doc.get("status") != "live" or doc.get("design_v") != 2:
        raise BadRequest("Different colours are available once your website is live.", code="not_live")
    industry, n = doc["frame"]["industry"], doc["template"]
    seen = set(doc.get("colours_seen") or []) | {si.pal_key(doc["palette"])}
    for _ in range(6):
        others = [si.pal_key(r["palette"]) async for r in db().hosted_sites.find(
            {"id": {"$ne": doc["id"]}, "palette": {"$exists": True}, "$or": [{"frame.industry": industry}, {"template": n}]}, {"_id": 0, "palette": 1})]
        blocked = set(others) | seen
        pal = next(p for p in (si.palette(industry, k) for k in range(100000)) if si.pal_key(p) not in blocked)
        key = si.pal_key(pal)
        try:
            await db().hosted_sites.update_one({"id": doc["id"]}, {"$set": {"palette": pal, "tpl_pal": f"{n}:{key}", "ind_pal": f"{industry}:{key}",
                                                                            "updated_at": S.now()},
                                                                   "$addToSet": {"colours_seen": {"$each": sorted(seen)}}})
            return await _view(user)
        except DuplicateKeyError:
            continue
    raise Conflict("Please try again.", code="retry")


@router.get("/my-website/employz")
async def employz_code(origin: str = "", user: dict = Depends(_open)):
    await _need_mentee(user, "The Employz.ai code and extra pages")
    if not (re.fullmatch(r"https://[A-Za-z0-9.-]+(:\d+)?", origin) or re.fullmatch(r"http://(localhost|127\.0\.0\.1)(:\d+)?", origin)):
        raise BadRequest("Open this page from the Desk's own address.", code="origin")
    doc = await _mine(user)
    if not doc or not doc.get("pages") or not doc.get("template"):
        raise NotFound("Create your website first.")
    return {"pages": S.employz_pages(doc, origin)}


@router.get("/my-website/enquiries")
async def my_enquiries(user: dict = Depends(user_dep())):
    doc = await _mine(user)
    if not doc:
        return {"enquiries": []}
    rows = await db().site_enquiries.find({"site_id": doc["id"]}, {"_id": 0, "ip_hash": 0, "site_id": 0}).sort("created_at", -1).to_list(500)
    return {"enquiries": rows}


# ---------------------------------------------------------------------------------------------------- public ----
async def _public_page(slug: str, page: str) -> HTMLResponse:
    site = await db().hosted_sites.find_one({"slug": (slug or "").lower()[:60]}, {"_id": 0})
    if not site or not site.get("online") or not site.get("pages") or not site.get("template") or page not in S.all_pages(site):
        return HTMLResponse(S.NOT_FOUND, status_code=404)
    return HTMLResponse(S.render_site_page(site, page), headers={"Cache-Control": "no-cache"})


@router.get("/my-website/preview/{page}", response_class=HTMLResponse)
async def preview_page(page: str, user: dict = Depends(user_dep())):
    """The member's own site as the builder previews it: like the public page, plus sample testimonials on the home
    page until real ones exist. Shown whether or not the site is online, since only its owner sees it."""
    site = await _mine(user)
    if not site or not site.get("pages") or not site.get("template") or page not in S.all_pages(site):
        return HTMLResponse(S.NOT_FOUND, status_code=404)
    return HTMLResponse(S.render_site_page(site, page, preview=True), headers={"Cache-Control": "no-store"})


@public_router.get("/i/{slug}", response_class=HTMLResponse, include_in_schema=False)
async def site_home(slug: str):
    return await _public_page(slug, "home")


@public_router.get("/i/{slug}/{page}", response_class=HTMLResponse, include_in_schema=False)
async def site_page(slug: str, page: str):
    return await _public_page(slug, page)


@router.get("/public/sites/{slug}/page/{page}", response_class=HTMLResponse)
async def public_page(slug: str, page: str):
    return await _public_page(slug, page)


@router.get("/public/site-assets/{site_id}/{kind}")
async def public_asset(site_id: str, kind: str):
    site = await db().hosted_sites.find_one({"id": site_id}, {"_id": 0, "assets": 1})
    a = ((site or {}).get("assets") or {}).get(kind)
    blob = await media.get_blob(db(), a["blob"]) if a else None
    if not blob:
        raise NotFound()
    return Response(content=bytes(blob["data"]), media_type=a["type"], headers={"Cache-Control": "public, max-age=86400"})


@router.post("/public/sites/{slug}/enquiry")
async def public_enquiry(slug: str, body: EnquiryIn, request: Request):
    site = await db().hosted_sites.find_one({"slug": slug.lower()[:60], "online": True}, {"_id": 0, "id": 1, "user_id": 1, "slug": 1})
    if not site:
        raise NotFound("Website not found.")
    if body.website:
        return {"ok": True}
    from accounts.routes import client_ip
    ip_hash = hashlib.sha256(f"{client_ip(request)}|hosted-site-enquiry".encode()).hexdigest()[:20]
    hour = (datetime.now(timezone.utc) - timedelta(hours=1)).isoformat()
    day = (datetime.now(timezone.utc) - timedelta(days=1)).isoformat()
    if (await db().site_enquiries.count_documents({"ip_hash": ip_hash, "created_at": {"$gte": hour}}) >= ENQ_PER_IP_HOUR
            or await db().site_enquiries.count_documents({"site_id": site["id"], "created_at": {"$gte": day}}) >= ENQ_PER_SITE_DAY):
        raise TooManyRequests("Too many messages. Please try again later.")
    row = {"id": str(uuid.uuid4()), "site_id": site["id"], "name": body.name.strip(), "email": body.email.strip(), "phone": body.phone.strip(),
           "message": body.message.strip(), "ip_hash": ip_hash, "created_at": S.now()}
    recent = await db().site_enquiries.count_documents({"site_id": site["id"], "created_at": {"$gte": hour}})
    await db().site_enquiries.insert_one(row)
    try:   # every message in the inbox; WhatsApp at most once an hour per site, so a burst can't flood the phone
        await notify_service.alert(db(), site["user_id"], "site_lead", "New message from your website",
                                   f"{row['name']} ({row['email']}): {row['message'][:300]}", link="/app/website",
                                   whatsapp=recent == 0)
    except Exception:  # noqa: BLE001 — the message is saved; an alert problem must not lose it
        log.warning("hosted site enquiry alert failed", exc_info=True)
    await events.track(db(), "hosted_site_enquiry", user_id=site["user_id"])
    return {"ok": True}
