"""Rules for coaches. No HTTP here.

Admin adds coaches (name + mobile) and assigns attendees to them, many at a time. A coach logs in with the same mobile
code as everyone else; their account has role "coach", so the app opens the coach area instead of the member app.

A coach sees only their own attendees: the questionnaire (on screen and as a PDF), everything the attendee did on the
Desk, two call ticks (debrief before the event, follow-up after) and the X-Ray, an AI-written PDF to prepare a
follow-up call. Admin can open any attendee. Someone else's attendee answers 404, as if it didn't exist.
"""
from __future__ import annotations

import asyncio
import logging
import uuid
from datetime import timedelta
from typing import Optional

import appsettings
import llm
import plans
from accounts.phone import InvalidPhone, normalise_in_mobile
from core.errors import Conflict, InvalidInput, NotFound, TooManyRequests
from core.settings import settings
from growth import events
from growth.clock import utcnow
from util import inr, iso

from .. import file as consulting_file
from ..common import as_dict, as_list, busy_error, strip_providers, text, text_list
from ..questionnaire.questions import BY_KEY
from ..questionnaire.schemas import for_admin as questionnaire_words
from . import direction, direction_pdf, pdf, prompts, schemas
from .repository import PAGE, CoachingRepository, oid

log = logging.getLogger("coaching")
XRAY_GAP = timedelta(minutes=1)          # one X-Ray per attendee a minute: a double tap doesn't pay for two
REPORT_GAP = timedelta(seconds=30)       # "Write it again" at most twice a minute per attendee
NOT_FOUND = "Attendee not found."


def _is_admin(viewer: dict) -> bool:
    return (viewer.get("role") or "user") == "admin"


class CoachingService:
    def __init__(self, repo: Optional[CoachingRepository] = None) -> None:
        self.repo = repo or CoachingRepository()

    @property
    def db(self):
        return self.repo.db

    async def _coach_names(self) -> dict[str, str]:
        return {str(c["_id"]): c.get("name") or c.get("phone") for c in await self.repo.coaches()}

    # ================================================================================================ admin ====
    async def list_coaches(self) -> dict:
        counts = await self.repo.counts_by_coach()
        s = await appsettings.get(self.db)
        return {"items": [schemas.coach(c, counts.get(str(c["_id"]), 0)) for c in await self.repo.coaches()],
                "program_offer": s["program_offer"], "direction_report": s["direction_report"]}

    async def add_coach(self, admin: dict, name: str, phone: str) -> dict:
        try:
            phone = normalise_in_mobile(phone)
        except InvalidPhone as e:
            raise InvalidInput(str(e), code="phone") from None
        existing = await self.repo.by_phone(phone)
        if existing:
            role = existing.get("role") or "user"
            if role == "coach":
                raise Conflict("This number is already a coach.", code="already_coach")
            raise Conflict("This number already has an account on the app, so it can't be a coach. "
                           "Use the coach's other number.", code="phone_in_use")
        c = await self.repo.add_coach(phone=phone, name=name.strip(), by=str(admin["_id"]))
        await events.track(self.db, "coach_added", user_id=str(c["_id"]), props={"by": str(admin["_id"])})
        return schemas.coach(c)

    async def edit_coach(self, coach_id: str, *, name: Optional[str], active: Optional[bool]) -> dict:
        c = await self.repo.coach(coach_id)
        if not c:
            raise NotFound("Coach not found.")
        fields: dict = {}
        if name is not None:
            fields["name"] = name.strip()
        if active is False:
            n = (await self.repo.counts_by_coach()).get(coach_id, 0)
            if n:
                raise Conflict(f"Move this coach's {n} attendee{'s' if n != 1 else ''} to another coach first.",
                               code="has_attendees", attendees=n)
            fields["status"] = "revoked"            # can't log in any more (auth refuses revoked accounts)
        elif active is True:
            fields["status"] = "active"
        if fields:
            await self.repo.update_coach(coach_id, fields)
        counts = await self.repo.counts_by_coach()
        return schemas.coach(await self.repo.coach(coach_id), counts.get(coach_id, 0))

    async def set_direction_settings(self, patch: dict) -> dict:
        s = await appsettings.update(self.db, {"direction_report": patch})
        return {"direction_report": s["direction_report"]}

    async def set_program_offer(self, offer: str) -> dict:
        s = await appsettings.update(self.db, {"program_offer": offer})
        return {"program_offer": s["program_offer"]}

    async def attendees(self, *, q: str, coach: str, page: int) -> dict:
        users, total = await self.repo.attendees_page(q=q, coach=coach, page=page)
        ids = [str(u["_id"]) for u in users]
        qs = await self.repo.questionnaires(ids)
        names = await self._coach_names()
        return {"items": [schemas.attendee_row(u, q=qs.get(str(u["_id"])), coaches=names) for u in users],
                "total": total, "page": page, "pages": max(1, -(-total // PAGE))}

    async def assign(self, admin: dict, user_ids: list[str], coach_id: Optional[str]) -> dict:
        if coach_id:
            c = await self.repo.coach(coach_id)
            if not c:
                raise NotFound("Coach not found.")
            if (c.get("status") or "active") == "revoked":
                raise Conflict("This coach is switched off. Switch them on first.", code="coach_inactive")
        ids = [i for i in (oid(x) for x in dict.fromkeys(user_ids)) if i]
        if not ids:
            raise InvalidInput("Pick at least one attendee.", code="user_ids")
        n = await self.repo.assign(ids, coach_id, str(admin["_id"]))
        await events.track(self.db, "coach_assigned", user_id=str(admin["_id"]),
                           props={"coach_id": coach_id, "n": n})
        return {"assigned": n, "coach_id": coach_id}

    # ================================================================================================ coach ====
    async def _attendee_for(self, viewer: dict, user_id: str) -> dict:
        a = await self.repo.attendee(user_id)
        if not a or (not _is_admin(viewer) and a.get("coach_id") != str(viewer["_id"])):
            raise NotFound(NOT_FOUND)
        return a

    async def my_attendees(self, viewer: dict, coach_id: Optional[str] = None) -> dict:
        """The coach's own list. Admin: one coach's list (coach_id), or every attendee who has a coach."""
        cid = coach_id if _is_admin(viewer) else str(viewer["_id"])
        users = await self.repo.of_coach(cid)
        ids = [str(u["_id"]) for u in users]
        qs = await self.repo.questionnaires(ids)
        acts = await self.repo.activity_summary(ids, schemas.TOOL_EVENTS)
        xr = await self.repo.xray_times(ids)
        made = await self.repo.plan_times(ids)
        reports = await self.repo.direction_states(ids)
        names = await self._coach_names()
        rows = [schemas.attendee_row(u, q=qs.get(i), coaches=names, activity=acts.get(i), xray_at=xr.get(i),
                                     plan_at=made.get(i))
                | {"report": reports.get(i)} for u, i in zip(users, ids)]
        return {"coach": {"id": cid, "name": names.get(cid) if cid else None} if cid else None,
                "items": rows, "total": len(rows)}

    async def detail(self, viewer: dict, user_id: str) -> dict:
        a = await self._attendee_for(viewer, user_id)
        names = await self._coach_names()
        q = questionnaire_words(await self.repo.questionnaire(user_id))
        acts = (await self.repo.activity_summary([user_id], schemas.TOOL_EVENTS)).get(user_id)
        made = await consulting_file.build(self.db, a)
        made.pop("knowledge", None)
        plan = await plans.effective_plan(self.db, a)
        return {"attendee": schemas.attendee_row(a, q=await self.repo.questionnaire(user_id), coaches=names,
                                                 activity=acts) | {"plan": plans.LABELS[plan["plan"]]},
                "questionnaire": q, "results": made,
                "activity": [schemas.activity(e) for e in await self.repo.events(user_id, schemas.HIDDEN)],
                "xray": schemas.xray(await self.repo.latest_xray(user_id))}

    async def set_call(self, viewer: dict, user_id: str, kind: str, done: bool) -> dict:
        await self._attendee_for(viewer, user_id)
        await self.repo.set_call(user_id, kind, done, str(viewer["_id"]))
        await events.track(self.db, "coach_call_ticked", user_id=user_id,
                           props={"kind": kind, "done": done, "by": str(viewer["_id"])})
        return {"calls": schemas.calls(await self.repo.attendee(user_id))}

    def _person(self, a: dict) -> dict:
        return {"name": a.get("name"), "phone": a.get("phone"), "email": a.get("email"), "joined": iso(a.get("created_at"))}

    async def questionnaire_pdf(self, viewer: dict, user_id: str) -> tuple[bytes, str]:
        a = await self._attendee_for(viewer, user_id)
        names = await self._coach_names()
        q = questionnaire_words(await self.repo.questionnaire(user_id))
        data = pdf.questionnaire_pdf(brand=settings.brand_name, person=self._person(a),
                                     coach_name=names.get(a.get("coach_id")), q=q)
        return data, _filename("Questionnaire", a)

    # ------------------------------------------------------------------------------------------------ x-ray ----
    async def _facts(self, a: dict) -> dict:
        """Everything the X-Ray may say about the attendee, from their own data only."""
        uid = str(a["_id"])
        q = questionnaire_words(await self.repo.questionnaire(uid))
        answered = {x["title"]: x["answer"] for x in q["questions"] if x["answer"] not in (None, "", [])}
        have_q = BY_KEY["have"]
        ticked = next((x["value"] for x in q["questions"] if x["key"] == "have"), None) or []
        options = [(v, lbl) for v, lbl in have_q["options"] if v != have_q["none"]]
        missing = [lbl for v, lbl in options if v not in ticked] if ticked else []
        made = await consulting_file.build(self.db, a)
        acts = (await self.repo.activity_summary([uid], schemas.TOOL_EVENTS)).get(uid) or {}
        known = {**schemas.TOOLS, **schemas.OTHER_TOOLS}
        used = [known[t] for t in known if t in (acts.get("tools") or [])]
        signals = await self.repo.event_counts(uid, ["locked_hit", "upgrade_viewed", "checkout_opened", "limit_hit"])
        tried = sorted({plans.FEATURE_NAMES.get(f, f) for f in await self.repo.locked_features(uid) if f})

        lines: list[str] = []
        r = made.get("readiness")
        if r:
            lines.append(f"Readiness Score {r['total']}/60 ({r['band']})")
        niche = made.get("niche")
        if niche:
            lines.append(f"Niche chosen: {niche.get('title') or niche.get('niche')}"
                         + (f". \"{niche['value_prop']}\"" if niche.get("value_prop") else ""))
        g = made.get("goal")
        if g:
            lines.append(f"Goal Map: {inr(g['monthly_goal_inr'])} a month at {inr(g['fee_inr'])} per client "
                         f"= {g['clients_per_month']} clients a month (their estimate)")
        for c in made.get("cases") or []:
            lines.append(f"Case \"{c['title']}\": {c['overall']}/10")
        li = made.get("linkedin")
        if li and li.get("score") is not None:
            lines.append(f"{li.get('label') or 'LinkedIn'}: {li['score']}/100")
        for b in made.get("briefs") or []:
            company = (b.get("input") or {}).get("company")
            if company:
                lines.append(f"Meeting Brief on {company}")
        plan = await plans.effective_plan(self.db, a)
        return {
            "name": a.get("name") or "Not given",
            "questionnaire_status": q["status"],
            "questionnaire": answered,
            "already_has": [lbl for v, lbl in options if v in ticked],
            "still_missing_from_questionnaire": missing,
            "tools_used": used,
            "tools_not_used": [t for t in schemas.TOOLS.values() if t not in used],
            "results_lines": lines,
            "interest": {"paid_tools_tried": tried, "looked_at_plans": signals.get("upgrade_viewed", 0),
                         "started_to_pay": signals.get("checkout_opened", 0)},
            "plan_now": plans.LABELS[plan["plan"]],
        }

    async def make_xray(self, viewer: dict, user_id: str) -> dict:
        a = await self._attendee_for(viewer, user_id)
        last = await self.repo.latest_xray(user_id)
        if last and utcnow() - _utc(last["at"]) < XRAY_GAP:
            raise TooManyRequests("An X-Ray was just made for this attendee. Open it, or wait a minute.", code="xray_wait")
        facts = await self._facts(a)
        program = (await appsettings.get(self.db))["program_offer"]
        try:
            raw = as_dict(await llm.complete_json(task="coach_xray", system=prompts.SYSTEM,
                                                  prompt=prompts.prompt(facts, program),
                                                  fake=lambda: prompts.fake(facts, program),
                                                  model="strong", max_tokens=2000, timeout=90))
            report = _read_report(raw)
        except llm.LLMError as e:
            raise busy_error(e, "coach_xray") from None
        doc = {"_id": uuid.uuid4().hex, "user_id": user_id, "coach_id": a.get("coach_id"), "by": str(viewer["_id"]),
               "report": report, "facts": facts, "at": utcnow()}
        await self.repo.add_xray(doc)
        await events.track(self.db, "xray_made", user_id=user_id, props={"by": str(viewer["_id"])})
        return schemas.xray(doc)

    async def get_xray(self, viewer: dict, user_id: str) -> dict:
        await self._attendee_for(viewer, user_id)
        x = await self.repo.latest_xray(user_id)
        if not x:
            raise NotFound("No X-Ray yet. Make one first.", code="no_xray")
        return schemas.xray(x)

    async def xray_pdf(self, viewer: dict, user_id: str) -> tuple[bytes, str]:
        a = await self._attendee_for(viewer, user_id)
        x = await self.repo.latest_xray(user_id)
        if not x:
            raise NotFound("No X-Ray yet. Make one first.", code="no_xray")
        names = await self._coach_names()
        q = questionnaire_words(await self.repo.questionnaire(user_id))
        acts = [schemas.activity(e) for e in await self.repo.events(user_id, schemas.HIDDEN, limit=40)]
        data = pdf.xray_pdf(brand=settings.brand_name, person=self._person(a), coach_name=names.get(a.get("coach_id")),
                            made_at=iso(x["at"]), report=x["report"], facts=x.get("facts") or {},
                            questions=q["questions"], activity=acts)
        return data, _filename("X-Ray", a)


    # ------------------------------------------------------------------------- Consulting Direction Report ----
    async def _report(self, viewer: dict, user_id: str, doc: Optional[dict] = None) -> tuple[dict, dict, dict]:
        """(attendee, stored report, the document as the PDF shows it). 404 no_questionnaire until it is sent."""
        a = await self._attendee_for(viewer, user_id)
        doc = doc or await direction.ensure(self.db, user_id)
        if not doc:
            raise NotFound("The report is made from the questionnaire, and they haven't sent it yet.", code="no_questionnaire")
        q = await self.repo.questionnaire(user_id) or {}
        names = await self._coach_names()
        cfg = (await appsettings.get(self.db))["direction_report"]
        d = direction.document(doc, answers=q.get("answers") or {}, user=a, coach_name=names.get(a.get("coach_id")),
                               cfg=cfg, brand=settings.brand_name)
        return a, doc, d

    async def _report_view(self, viewer: dict, user_id: str, doc: Optional[dict] = None) -> dict:
        _, doc, d = await self._report(viewer, user_id, doc)
        _, pages = await asyncio.to_thread(direction_pdf.render, d)
        return direction.view(doc, d) | {"pages": pages, "overflow": pages > 4}

    async def report(self, viewer: dict, user_id: str) -> dict:
        return await self._report_view(viewer, user_id)

    async def edit_report(self, viewer: dict, user_id: str, edits: dict) -> dict:
        _, doc, _ = await self._report(viewer, user_id)
        kept = direction.edits_of(doc)
        for field, value in edits.items():
            if field != "coach_note" and field not in direction.WRITTEN:
                raise InvalidInput("This part can't be edited.", code="edit", field=field)
            if value is None or (isinstance(value, (str, list)) and not value and field in ("coach_note",)):
                kept.pop(field, None)
                continue
            if isinstance(value, str) and direction.WRITTEN.get(field, ("",))[0] == "list":
                value = [x for x in value.split("\n")]
            value = direction.clean_edit(field, value)
            bad = direction.edit_problem(field, value)
            if bad:
                raise InvalidInput(f"{direction.LABELS[field]}: {bad}", code="edit", field=field)
            if field != "coach_note" and value == doc["generated"].get(field):
                kept.pop(field, None)              # the written text again: no edit
            else:
                kept[field] = value
        await self.repo.set_direction(user_id, {"edits": [{"field": k, "value": v} for k, v in kept.items()]})
        await events.track(self.db, "report_edited", user_id=user_id, props={"by": str(viewer["_id"]), "fields": sorted(edits)})
        return await self._report_view(viewer, user_id, await self.repo.direction(user_id))

    async def regenerate_report(self, viewer: dict, user_id: str, keep_edits: bool) -> dict:
        await self._attendee_for(viewer, user_id)
        old = await self.repo.direction(user_id)
        if old and utcnow() - _utc(old["at"]) < REPORT_GAP:
            raise TooManyRequests("The report was just written. Wait a few seconds and try again.", code="report_wait")
        try:
            doc = await direction.generate(self.db, user_id, by=str(viewer["_id"]), keep_edits=keep_edits)
        except LookupError:
            raise NotFound("The report is made from the questionnaire, and they haven't sent it yet.", code="no_questionnaire") from None
        await events.track(self.db, "report_written", user_id=user_id, props={"by": str(viewer["_id"]), "source": doc["source"]})
        return await self._report_view(viewer, user_id, doc)

    async def share_report(self, viewer: dict, user_id: str, shared: bool) -> dict:
        await self._report(viewer, user_id)
        await self.repo.set_direction(user_id, {"shared_at": utcnow() if shared else None})
        if shared:
            await events.track(self.db, "report_shared", user_id=user_id, props={"by": str(viewer["_id"])})
        return await self._report_view(viewer, user_id, await self.repo.direction(user_id))

    async def report_pdf(self, viewer: dict, user_id: str) -> tuple[bytes, str]:
        _, _, d = await self._report(viewer, user_id)
        data, _ = await asyncio.to_thread(direction_pdf.render, d)
        return data, d["filename"]


def _utc(dt):
    from growth.clock import as_utc
    return as_utc(dt)


def _filename(kind: str, a: dict) -> str:
    who = "".join(ch for ch in (a.get("name") or a.get("phone") or "attendee") if ch.isalnum() or ch in " -").strip()
    return f"{kind} - {who or 'attendee'}.pdf"


def _read_report(raw: dict) -> dict:
    """The AI's X-Ray, checked field by field. Missing essentials → LLMError (the coach sees "busy, try again")."""
    miss = []
    for m in as_list(raw.get("what_they_will_miss"))[:6]:
        if isinstance(m, dict) and text(m.get("item"), 160):
            miss.append({"item": text(m.get("item"), 160), "why_it_matters": text(m.get("why_it_matters"), 300)})
        elif isinstance(m, str) and m.strip():
            miss.append({"item": text(m, 160), "why_it_matters": ""})
    b = as_dict(raw.get("their_blocker"))
    report = {
        "headline": text(raw.get("headline"), 200),
        "where_they_are": text(raw.get("where_they_are"), 900),
        "what_they_built": text_list(raw.get("what_they_built"), 8, 240),
        "still_missing": text_list(raw.get("still_missing"), 8, 240),
        "what_they_will_miss": miss,
        "their_blocker": {"blocker": text(b.get("blocker"), 200), "answer": text(b.get("answer"), 500)},
        "call_opening": text(raw.get("call_opening"), 500),
        "talking_points": text_list(raw.get("talking_points"), 6, 240),
        "next_step": text(raw.get("next_step"), 300),
    }
    if not (report["headline"] and report["where_they_are"] and report["call_opening"] and miss):
        raise llm.LLMError(f"coach_xray: incomplete ({sorted(k for k, v in report.items() if not v)})")
    return strip_providers(report)
