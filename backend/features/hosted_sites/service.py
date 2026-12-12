"""Hosted member websites: the queue, the writers, rendering and the views the tab and admin read (handoff A3-A8).

A build request sets status=queued. WRITERS tasks per worker claim the oldest queued site atomically (so several
workers never take the same one), write it with two Claude calls in parallel, and publish it. A sweeper puts sites
stuck in "building" back in line. Extra pages (L2) are jobs in site_page_jobs, written by the same writers when no
site is waiting.

    hosted_sites    {id, user_id, owner_name, slug, answers, status, online, admin_offline?, queued_at, attempts,
                     build_started_at, first_started_at, live_at, published_at, updated_at, created_at, error,
                     last_error, frame, pages, template, palette, design_v, tpl_pal, ind_pal, ind_tpl, colours_seen,
                     assets {photo|logo: {blob, type, v}}, extra {<key>: {answers, status, job, sections, seo, error}}}
    site_enquiries  {id, site_id, name, email, phone, message, ip_hash, created_at}
    site_page_jobs  {id, site_id, key, status, queued_at, attempts, build_started_at}
    site_template_status {n, status approved|rejected|awaiting, updated_by, updated_at}

Times are ISO strings (UTC), as in the source hub, so queue order and staleness compare as text.
"""
from __future__ import annotations

import asyncio
import html
import logging
import os
import re
from datetime import datetime, timedelta, timezone
from typing import Optional

from pymongo import ReturnDocument
from pymongo.errors import DuplicateKeyError

import llm
import plans
from util import oid

from . import copy as C
from .engine import designs as sd
from .engine import industries as si
from .engine import pages as sp
from .engine.assets import photo_library_md
from .engine.render import render_page, seed_from

log = logging.getLogger("hosted_sites")

PAGES = ["home", "about", "services", "contact"]
LABELS = {"home": "Home", "about": "About", "services": "Services", "contact": "Contact"}
SLUG_RE = re.compile(r"^[a-z0-9](?:[a-z0-9-]{1,38})[a-z0-9]$")
RESERVED = {"admin", "api", "login", "register", "website", "test", "www", "home", "about", "contact", "app", "i", "s"}
IMAGE_TYPES = {"image/png": "png", "image/jpeg": "jpg", "image/webp": "webp"}
MAX_IMAGE = 5 * 1024 * 1024
BUILD_STALE = timedelta(minutes=12)
WRITERS = int(os.environ.get("SITE_WRITERS", "8"))   # per worker; the hub runs 2 workers, so 16 sites at once (2 AI calls each)
MAX_ATTEMPTS = 3
FAILED = "We could not write your website this time. Please try again."


def now() -> str:
    return datetime.now(timezone.utc).isoformat()


def clean_slug(raw: str) -> str:
    return re.sub(r"-{2,}", "-", re.sub(r"[^a-z0-9-]", "-", (raw or "").strip().lower())).strip("-")


def slug_problem(slug: str) -> Optional[str]:
    if not SLUG_RE.match(slug):
        return "Use 3 to 40 letters, numbers or hyphens."
    if slug in RESERVED:
        return "That name is reserved. Please pick another."
    return None


# ------------------------------------------------------------------------------------------------- hub hooks ----
async def niche_of(db, user: dict) -> Optional[str]:
    """The member's finalized Niche Blueprint (Starting Point / Define Your Niche), or None."""
    if not user.get("_id"):
        return None
    from features.knowledge import knowledge
    try:
        return (await knowledge(db, user)).get("blueprint") or None
    except Exception:  # noqa: BLE001 — a missing niche must never stop a website
        log.warning("niche lookup failed", exc_info=True)
        return None


async def is_mentee(db, user: dict) -> bool:
    """Extra pages and the Employz.ai code: L2 Mentorship (admins count as L2)."""
    return plans.plan_allows((await plans.effective_plan(db, user))["plan"], "website_extras")


async def approved_templates(db) -> list[int]:
    return sorted([r["n"] async for r in db.site_template_status.find({"status": "approved"}, {"_id": 0, "n": 1})
                   if 1 <= r["n"] <= sd.BUILT])


async def owner(db, site: dict) -> dict:
    return await db.users.find_one({"_id": oid(site["user_id"])}) or {"name": site.get("owner_name") or ""}


async def ask(kind: str, system: str, prompt: str, fake) -> dict:
    """One JSON reply: Sonnet (a background task, so it may take its time), Haiku if Sonnet fails."""
    task = f"hosted_site_{kind.split(':')[0]}"
    try:
        return await llm.complete_json(task=task, system=system, prompt=prompt, fake=fake, model="strong", timeout=150,
                                       queue_wait=300)
    except llm.LLMError as e:
        log.warning("Hosted site copy on the strong model failed (%s); writing it on the fast model", e)
        return await llm.complete_json(task=task, system=system, prompt=prompt, fake=fake, model="fast", timeout=90,
                                       queue_wait=300)


async def write(kind: str, system: str, material: str, task: str, check, fake) -> dict:
    last: Exception = ValueError("no reply")
    for _ in range(2):
        try:
            return check(await ask(kind, system, f"{material}\n\n{task}", fake))
        except (ValueError, KeyError, TypeError, llm.LLMError) as e:
            last = e
            log.warning("Hosted site: unusable copy (%s) - asking again", e)
    raise last


# ------------------------------------------------------------------------------------------------ rendering ----
def contact_rows(a: dict) -> list:
    rows = []
    if a.get("booking_url"):
        rows.append({"icon": "calendar", "label": "Book a call", "value": "Pick a time that suits you", "url": a["booking_url"]})
    if a.get("phone"):
        digits = re.sub(r"[^\d]", "", a["phone"])
        rows.append({"icon": "whatsapp", "label": "WhatsApp", "value": a["phone"], "url": f"https://wa.me/{digits}"})
    if a.get("email"):
        rows.append({"icon": "mail", "label": "Email", "value": a["email"], "url": f"mailto:{a['email']}"})
    if a.get("linkedin"):
        rows.append({"icon": "linkedin", "label": "LinkedIn", "value": "Connect on LinkedIn", "url": a["linkedin"]})
    if a.get("city"):
        rows.append({"icon": "pin", "label": "Based in", "value": a["city"]})
    return rows


def extra_live(site: dict) -> list:
    ex = site.get("extra") or {}
    return [k for k in sp.ORDER if (ex.get(k) or {}).get("sections")]


def all_pages(site: dict) -> list:
    return PAGES + extra_live(site)


def page_label(page: str) -> str:
    return LABELS.get(page) or sp.label(page)


def nav_items(site: dict, href) -> list:
    """Up to six items in a row; with more pages than that, the extra pages sit under More."""
    extras = extra_live(site)

    def item(p):
        return {"label": page_label(p), "path": href(p)}
    if len(extras) <= 2:
        return [item(p) for p in PAGES[:3] + extras + ["contact"]]
    return [item(p) for p in PAGES] + [{"label": "More", "more": [item(p) for p in extras]}]


def asset_url(site: dict, kind: str, origin: str = "") -> Optional[str]:
    a = (site.get("assets") or {}).get(kind)
    return f"{origin}/api/public/site-assets/{site['id']}/{kind}?v={a['v']}" if a else None


def page_spec(site: dict, page: str, export_origin: Optional[str] = None, preview: bool = False) -> dict:
    """export_origin set = the Employz.ai version: links are /about etc. on the member's own domain, images load from the hub.
    preview = the member's own view in the builder: the home page shows sample testimonials until real ones exist."""
    slug, a, f = site["slug"], site["answers"], site["frame"]
    base = "" if export_origin else f"/i/{slug}"
    photo = asset_url(site, "photo", export_origin or "")
    source = site["pages"][page] if page in PAGES else site["extra"][page]["sections"]
    sections = [dict(s) for s in source]
    if preview and page == "home":
        sections = C.with_sample_testimonials(sections)
    for s in sections:
        if s.get("type") == "contact":
            s["rows"] = contact_rows(a)
        if s.get("type") in ("hero", "story") and photo:
            s["photo"] = photo
    look = ({"industry": "general", "_design": si.design(f["industry"], site["palette"])} if site.get("design_v") == 2
            else {"industry": f["industry"], "_palette": site["palette"]})
    return {
        "page": page, "page_label": page_label(page), **look, "niche": f.get("niche"), "mood": f.get("mood"),
        "brand": {"name": a.get("display_name") or site.get("owner_name") or "Consultant", "tagline": f.get("tagline"),
                  "logo_url": asset_url(site, "logo", export_origin or ""), "photo_url": photo},
        "cta": {"label": f.get("cta_label") or "Book a call", "url": a.get("booking_url") or f"{base}/contact"},
        "nav": nav_items(site, lambda p: f"/{p}" if export_origin else base if p == "home" else f"{base}/{p}"),
        "footer": {"line": f.get("footer_line"), "strip": f.get("strip"), "strip_sub": f.get("strip_sub"),
                   "contact": {"email": a.get("email"), "whatsapp": a.get("phone"), "linkedin": a.get("linkedin"),
                               "location": a.get("city")}},
        "sections": sections,
    }


ENQUIRY_FORM = """<section class="ed-sec hs-enq" id="enquiry"><div class="ed-wrap"><form class="hs-form" data-slug="{slug}" novalidate>
<h2>Send a message</h2><p class="hs-sub">Write a few lines about what you need. {name} will reply personally.</p>
<div class="hs-grid"><label>Your name<input name="name" required maxlength="80" autocomplete="name" data-testid="enquiry-name-input"></label>
<label>Email<input name="email" type="email" required maxlength="120" autocomplete="email" data-testid="enquiry-email-input"></label></div>
<label>Phone (optional)<input name="phone" maxlength="30" autocomplete="tel" data-testid="enquiry-phone-input"></label>
<label>Message<textarea name="message" required rows="5" maxlength="2000" data-testid="enquiry-message-input"></textarea></label>
<input name="website" tabindex="-1" autocomplete="off" class="hs-hp" aria-hidden="true">
<button type="submit" data-testid="enquiry-submit-button">Send message</button><p class="hs-msg" role="status" data-testid="enquiry-status"></p></form></div></section>
<style>.ed-site .hs-form{{max-width:720px;margin:0 auto;padding:clamp(1.4rem,4vw,2.6rem);background:var(--mist);border-radius:var(--rc);display:grid;gap:1rem}}
.ed-site .hs-form h2{{font-family:var(--display);font-size:clamp(1.6rem,3.4vw,2.3rem);line-height:1.15;color:var(--ink)}}.ed-site .hs-sub{{color:var(--muted)}}
.ed-site .hs-grid{{display:grid;gap:1rem;grid-template-columns:repeat(auto-fit,minmax(220px,1fr))}}
.ed-site .hs-form label{{display:grid;gap:.4rem;font-size:.85rem;font-weight:600;color:var(--text)}}
.ed-site .hs-form input,.ed-site .hs-form textarea{{font:inherit;font-weight:400;padding:.8rem .95rem;border:1px solid rgba(0,0,0,.16);border-radius:calc(var(--rc) / 2);background:#fff;color:var(--text);width:100%}}
.ed-site .hs-form input:focus,.ed-site .hs-form textarea:focus{{outline:2px solid var(--accent);outline-offset:1px}}
.ed-site .hs-form button{{justify-self:start;font:inherit;font-weight:700;padding:.9rem 1.6rem;border:0;border-radius:var(--r);background:var(--accent);color:var(--onacc,#fff);cursor:pointer;transition:transform .15s ease,opacity .15s ease}}
.ed-site .hs-form button:hover{{transform:translateY(-1px)}}.ed-site .hs-form button:disabled{{opacity:.6;cursor:wait}}
.ed-site .hs-hp{{position:absolute!important;left:-9999px;width:1px!important;height:1px;opacity:0}}.ed-site .hs-msg{{font-weight:600;min-height:1.4em}}.ed-site .hs-msg.ok{{color:#16794c}}.ed-site .hs-msg.bad{{color:#c0392b}}</style>
<script>(function(){{var f=document.querySelector('.hs-form');if(!f)return;var m=f.querySelector('.hs-msg'),b=f.querySelector('button');
f.addEventListener('submit',function(e){{e.preventDefault();var d={{}};new FormData(f).forEach(function(v,k){{d[k]=String(v).trim()}});
if(d.name.length<2||!/^[^@\\s]+@[^@\\s]+\\.[^@\\s]+$/.test(d.email)||d.message.length<5){{m.className='hs-msg bad';m.textContent='Please add your name, a valid email and a short message.';return}}
b.disabled=true;m.className='hs-msg';m.textContent='Sending...';
fetch('/api/public/sites/'+f.dataset.slug+'/enquiry',{{method:'POST',headers:{{'Content-Type':'application/json'}},body:JSON.stringify(d)}}).then(function(r){{
if(r.ok){{f.reset();m.className='hs-msg ok';m.textContent='Thank you. Your message has been sent.'}}else if(r.status===429){{m.className='hs-msg bad';m.textContent='Too many messages just now. Please try again later.'}}
else{{m.className='hs-msg bad';m.textContent='Could not send your message. Please try again.'}}}}).catch(function(){{m.className='hs-msg bad';m.textContent='Could not send your message. Please try again.'}}).then(function(){{b.disabled=false}})}})}})();</script>"""


MORE_CSS = """<style>.ed-site .ed-nav>a{white-space:nowrap}.ed-site .ed-more{position:relative;display:inline-flex}.ed-site .ed-more-btn{cursor:pointer;opacity:.85;font:inherit;display:inline-flex;align-items:center;gap:.3rem}
.ed-site .ed-more-btn::after{content:"";width:.4em;height:.4em;border-right:2px solid currentColor;border-bottom:2px solid currentColor;transform:rotate(45deg) translateY(-2px)}
.ed-site .ed-more-list{display:none;position:absolute;right:0;top:100%;z-index:30;min-width:210px;padding:.5rem 1rem;background:#fff;color:#1c1c1c;border-radius:12px;box-shadow:0 18px 40px -18px rgba(0,0,0,.45);text-align:left;text-transform:none;letter-spacing:0;font-size:.92rem;font-variant:normal}
.ed-site .ed-more:hover .ed-more-list,.ed-site .ed-more:focus-within .ed-more-list{display:block}
.ed-site .ed-head .ed-nav .ed-more-list a{display:block !important;width:auto !important;margin:0 !important;padding:.55rem 0 !important;border:0 !important;background:transparent !important;color:inherit !important;opacity:1 !important;white-space:nowrap}
.ed-site .ed-head .ed-nav .ed-more-list a::before,.ed-site .ed-head .ed-nav .ed-more-list a::after{content:none !important;display:none !important}
.ed-site .ed-head .ed-nav .ed-more-list a:hover{text-decoration:underline}
@media(max-width:860px){.ed-site .ed-more{display:block;width:100%}.ed-site .ed-more-btn{display:none}.ed-site .ed-more-list{display:block;position:static;background:transparent;color:inherit;box-shadow:none;padding:0;min-width:0;font-size:inherit}
.ed-site .ed-head .ed-nav .ed-more-list a{padding:.8rem 0 !important;border-bottom:1px solid rgba(255,255,255,.1) !important}}</style>"""
FORM_NOTE = "<!-- Employz.ai FORM: add a native Employz.ai Form element directly below this code block -->"


def page_body(site: dict, page: str, export_origin: Optional[str] = None, preview: bool = False) -> tuple:
    spec = page_spec(site, page, export_origin, preview)
    body, _v = render_page(spec, seed_from(site["user_id"]), {"v": 2, "n": site["template"]})
    if extra_live(site):
        body += MORE_CSS
    return spec, body


def page_title(site: dict, page: str, name: str) -> str:
    return f"{name} | {site['frame'].get('tagline') or ''}" if page == "home" else f"{page_label(page)} | {name}"


def page_meta(site: dict, page: str) -> str:
    f = site["frame"]
    return str(((site.get("extra") or {}).get(page) or {}).get("seo") or f.get("meta_description") or f.get("footer_line") or "")


def render_site_page(site: dict, page: str, preview: bool = False) -> str:
    spec, body = page_body(site, page, preview=preview)
    body = body.replace(FORM_NOTE, "")
    if page in ("contact", "free-resources"):
        body = body.replace("</main>", ENQUIRY_FORM.format(slug=site["slug"], name=html.escape(spec["brand"]["name"])) + "</main>", 1)
    return (f'<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">'
            f'<title>{html.escape(page_title(site, page, spec["brand"]["name"]))}</title><meta name="description" content="{html.escape(page_meta(site, page))}">'
            f'<base target="_top"></head><body style="margin:0">{body}</body></html>')


def employz_pages(site: dict, origin: str) -> list:
    out = []
    for page in all_pages(site):
        spec, code = page_body(site, page, origin)
        if page == "free-resources" and FORM_NOTE not in code:
            code += FORM_NOTE
        out.append({"page": page, "label": page_label(page), "path": page, "code": code,
                    "seo_title": page_title(site, page, spec["brand"]["name"])[:60], "meta_description": page_meta(site, page)[:155]})
    return out


NOT_FOUND = ('<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Website not found</title></head>'
             '<body style="margin:0;min-height:100vh;display:grid;place-items:center;font-family:system-ui,sans-serif;background:#f6f4ef;color:#1c1c1c;text-align:center;padding:2rem">'
             '<div data-testid="site-not-found"><h1 style="font-size:1.8rem;margin:0 0 .5rem">This website is not available</h1><p style="color:#646464;margin:0">The address may be wrong, or the owner has taken the site offline.</p></div></body></html>')


def public_view(site: Optional[dict], enquiries: int = 0, position: Optional[int] = None) -> Optional[dict]:
    """What the tab receives. Never the enquirers' IPs, never other members' data."""
    if not site:
        return None
    status = site.get("status") or "draft"
    assets = site.get("assets") or {}
    industry = (site.get("frame") or {}).get("industry")
    return {"id": site["id"], "slug": site.get("slug"), "status": status, "online": bool(site.get("online")), "has_pages": bool(site.get("pages")),
            "admin_offline": bool(site.get("admin_offline")),
            "answers": site.get("answers") or {}, "template": site.get("template"), "palette": site.get("palette"),
            "industry": industry, "industry_label": si.label(industry) if site.get("design_v") == 2 else industry,
            "error": site.get("error") if status == "failed" else None, "position": position if status == "queued" else None,
            "photo": bool(assets.get("photo")), "logo": bool(assets.get("logo")), "asset_v": {k: v["v"] for k, v in assets.items() if v},
            "updated_at": site.get("updated_at"), "enquiries": enquiries,
            "extra_pages": [{"key": k, "label": sp.label(k), "status": e.get("status"), "live": bool(e.get("sections")), "answers": e.get("answers") or {},
                             "error": e.get("error") if e.get("status") == "failed" else None}
                            for k in sp.ORDER for e in [(site.get("extra") or {}).get(k)] if e],
            "can_recolour": status == "live" and site.get("design_v") == 2,
            "sample_testimonials": bool(site.get("pages")) and not C.has_testimonials((site.get("pages") or {}).get("home"))}


# ------------------------------------------------------------------------------------------------- building ----
async def design_for(db, site: dict, industry: str) -> dict:
    """Template + colour set for a first build. The unique indexes make the rules hold even if two builds finish together."""
    pool = ([] if site.get("loadtest") else await approved_templates(db)) or list(range(1, sd.BUILT + 1))
    for _ in range(8):
        existing = [{"industry": (r.get("frame") or {}).get("industry"), "template": r["template"], "pal": si.pal_key(r["palette"])}
                    async for r in db.hosted_sites.find({"template": {"$exists": True}, "palette": {"$exists": True}, "id": {"$ne": site["id"]}},
                                                        {"_id": 0, "frame.industry": 1, "template": 1, "palette": 1})]
        n, pal = si.allocate(industry, existing, pool, seed_from(site["user_id"]))
        keys = {"tpl_pal": f"{n}:{si.pal_key(pal)}", "ind_pal": f"{industry}:{si.pal_key(pal)}"}
        if not any(e["industry"] == industry and e["template"] == n for e in existing):
            keys["ind_tpl"] = f"{industry}:{n}"
        try:
            await db.hosted_sites.update_one({"id": site["id"]}, {"$set": {"template": n, "palette": pal, "design_v": 2,
                                                                           "frame.industry": industry, **keys}})
            return {"template": n, "palette": pal}
        except DuplicateKeyError:
            continue
    raise RuntimeError("could not reserve a design")


async def build(db, site: dict) -> None:
    site_id, answers = site["id"], site["answers"]
    try:
        user = await owner(db, site)
        system = C.SYSTEM + photo_library_md()
        material = C.brief(user, answers, await niche_of(db, user))

        def home_ok(d: dict) -> dict:
            d["home"] = C.valid_sections(d.get("home"), "hero")
            return d

        def rest_ok(d: dict) -> dict:
            return {"about": C.valid_sections(d.get("about"), "story"), "services": C.valid_sections(d.get("services"), "offers"),
                    "contact": C.valid_sections(d.get("contact"), "contact")}

        head, rest = await asyncio.gather(write("home", system, material, C.HOME_TASK, home_ok, lambda: C.fake_home(material)),
                                          write("rest", system, material, C.REST_TASK, rest_ok, lambda: C.fake_rest(material)))
        frame = C.scrub({k: head.get(k) for k in ("niche", "mood", "tagline", "cta_label", "footer_line", "strip", "strip_sub", "meta_description")})
        if site.get("template"):  # rebuild: the design and colours stay
            frame["industry"] = (site.get("frame") or {}).get("industry") or "general"
        else:
            frame["industry"] = si.normalise(head.get("industry"))
            await design_for(db, site, frame["industry"])
        t = now()
        industry = frame["industry"]
        frame = {**C.soften(frame, material), "industry": industry}
        pages = {k: (C.soften(v, material) or v) for k, v in {"home": head["home"], **rest}.items()}
        pages["home"] = C.home_sections(pages["home"], pages, material)  # About, FAQ, and testimonials from real quotes
        update = {"frame": frame, "pages": pages, "status": "live", "online": not site.get("admin_offline"), "error": None,
                  "updated_at": t, "live_at": t}
        if not site.get("published_at"):
            update["published_at"] = t
        await db.hosted_sites.update_one({"id": site_id}, {"$set": update})
        from growth import events
        await events.track(db, "hosted_site_live", user_id=site["user_id"], props={"rebuild": bool(site.get("published_at")),
                                                                                    "industry": industry})
    except Exception as e:  # noqa: BLE001
        again = site.get("attempts", 1) < MAX_ATTEMPTS
        log.warning("Hosted site build failed for %s (attempt %s, %s: %s)%s", site_id, site.get("attempts"), type(e).__name__,
                    str(e)[:200], " - back in line" if again else "")
        await db.hosted_sites.update_one({"id": site_id}, {"$set": {"status": "queued", "last_error": type(e).__name__, "updated_at": now()} if again else
                                                           {"status": "failed", "last_error": type(e).__name__, "error": FAILED, "updated_at": now()}})


async def build_extra(db, job: dict) -> None:
    """Writes one extra page in the site's own design. Its answers are part of the material, so their figures pass the filter."""
    key, field = job["key"], f"extra.{job['key']}"
    site = await db.hosted_sites.find_one({"id": job["site_id"]}, {"_id": 0})
    entry = ((site or {}).get("extra") or {}).get(key)
    if not site or not entry:
        await db.site_page_jobs.delete_one({"id": job["id"]})
        return
    try:
        user = await owner(db, site)
        given = "\n\n".join(f"{q['label']}\n{entry['answers'][q['id']]}" for q in sp.PAGE_TYPES[key][3] if entry["answers"].get(q["id"]))
        material = (C.brief(user, site["answers"], await niche_of(db, user))
                    + "\n\nMATERIAL FOR THIS PAGE (their own words):\n" + (given or "(nothing given)"))

        def ok(d: dict) -> dict:
            secs = [x for x in (d.get("sections") if isinstance(d.get("sections"), list) else [])
                    if isinstance(x, dict) and str(x.get("type") or "").lower() in C.SECTIONS]
            if len(secs) < 2 or str(secs[0].get("type")).lower() not in sp.PAGE_TYPES[key][2] or not secs[0].get("headline"):
                raise ValueError("page does not open as briefed")
            if not given and any(str(x.get("type")).lower() in ("testimonials", "pricing") for x in secs):
                raise ValueError("quotes or fees without material")
            return {"sections": secs, "seo": str(d.get("seo") or "")}

        d = await write(f"page:{key}", C.SYSTEM + photo_library_md(), material,
                        f'MODE: "{"MATERIAL GIVEN" if given else "NO MATERIAL"}"\n' + sp.task(key), ok, lambda: C.fake_page(material, key))
        secs = C.soften(d["sections"], material)
        if len(secs) < 2:
            raise ValueError("page too thin")
        await db.hosted_sites.update_one({"id": site["id"], f"{field}.job": job["id"]},
                                         {"$set": {f"{field}.sections": secs, f"{field}.seo": C.soften(d["seo"], material)[:155],
                                                   f"{field}.status": "live", f"{field}.error": None, "updated_at": now()}})
        await db.site_page_jobs.delete_one({"id": job["id"]})
    except Exception as e:  # noqa: BLE001
        again = job.get("attempts", 1) < MAX_ATTEMPTS
        log.warning("Extra page %s failed for %s (attempt %s, %s: %s)", key, site["id"], job.get("attempts"), type(e).__name__, str(e)[:160])
        if again:
            await db.site_page_jobs.update_one({"id": job["id"]}, {"$set": {"status": "queued"}})
        else:
            await db.site_page_jobs.delete_one({"id": job["id"]})
            await db.hosted_sites.update_one({"id": site["id"], f"{field}.job": job["id"]},
                                             {"$set": {f"{field}.status": "failed", f"{field}.error": "We could not write this page. Please try again."}})


async def work_once(db) -> bool:
    """Claim and write the oldest waiting site (or, when none waits, the oldest extra page). False = nothing to do."""
    t = now()
    doc = await db.hosted_sites.find_one_and_update({"status": "queued"}, {"$set": {"status": "building", "build_started_at": t}, "$inc": {"attempts": 1}},
                                                    sort=[("queued_at", 1)], return_document=ReturnDocument.AFTER)
    if not doc:
        job = await db.site_page_jobs.find_one_and_update({"status": "queued"}, {"$set": {"status": "building", "build_started_at": t}, "$inc": {"attempts": 1}},
                                                          sort=[("queued_at", 1)], return_document=ReturnDocument.AFTER)
        if not job:
            return False
        job.pop("_id", None)
        await build_extra(db, job)
        return True
    doc.pop("_id", None)                # (no projection on the claim: mongomock returns None with one)
    if not doc.get("first_started_at"):
        await db.hosted_sites.update_one({"id": doc["id"]}, {"$set": {"first_started_at": t}})
    await build(db, doc)
    return True


async def drain(db, limit: int = 50) -> int:
    """Tests and QA: write everything waiting, here and now."""
    n = 0
    while n < limit and await work_once(db):
        n += 1
    return n


async def requeue(db, stale_only: bool) -> None:
    """Half-written websites (hub restarted, or a writer hung) go back to the front of the line."""
    q: dict = {"status": "building"}
    if stale_only:
        q["build_started_at"] = {"$lt": (datetime.now(timezone.utc) - BUILD_STALE).isoformat()}
    async for d in db.hosted_sites.find(q, {"_id": 0, "id": 1, "attempts": 1}):
        if stale_only and d.get("attempts", 0) >= MAX_ATTEMPTS:
            await db.hosted_sites.update_one({"id": d["id"], "status": "building"}, {"$set": {"status": "failed", "error": FAILED, "updated_at": now()}})
        else:
            await db.hosted_sites.update_one({"id": d["id"], "status": "building"}, {"$set": {"status": "queued"}, "$inc": {"attempts": 0 if stale_only else -1}})
    pq: dict = {"status": "building"}
    if stale_only:
        pq["build_started_at"] = q["build_started_at"]
    await db.site_page_jobs.update_many(pq, {"$set": {"status": "queued"}})


_TASKS: set = set()


async def _writer(db) -> None:
    while True:
        try:
            if not await work_once(db):
                await asyncio.sleep(1.5)
        except asyncio.CancelledError:
            raise
        except Exception:  # noqa: BLE001
            log.exception("Hosted site writer error")
            await asyncio.sleep(3)


async def _sweeper(db) -> None:
    while True:
        await asyncio.sleep(45)
        try:
            await requeue(db, True)
        except Exception:  # noqa: BLE001
            log.exception("Hosted site sweeper error")


async def start(db, *, requeue_building: bool = True) -> None:
    """On app start (server._on_startup): put half-built sites back in line, then start the writers and the sweeper.
    With several workers the first one to start re-queues; a site another worker is writing right now would be
    written twice at worst, never lost."""
    if requeue_building:
        await requeue(db, False)
    for coro in [_writer(db) for _ in range(WRITERS)] + [_sweeper(db)]:
        t = asyncio.get_running_loop().create_task(coro)
        _TASKS.add(t)
        t.add_done_callback(_TASKS.discard)
    log.info("hosted site writers started (%s)", WRITERS)


def stop() -> None:
    for t in list(_TASKS):
        t.cancel()


async def position_of(db, doc: Optional[dict]) -> Optional[int]:
    if not doc or doc.get("status") != "queued":
        return None
    return 1 + await db.hosted_sites.count_documents({"status": "queued", "queued_at": {"$lt": doc.get("queued_at") or ""}})
