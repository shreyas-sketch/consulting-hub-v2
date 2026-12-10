"""HTTP layer for coaches: parse, check who is asking, call the service.

Admin (Admin › Coaches)
GET    /api/admin/coaches                          → {items: [coach], program_offer}
POST   /api/admin/coaches            {name, phone} → coach            (409 phone_in_use / already_coach)
PATCH  /api/admin/coaches/{id}       {name?, active?}                 (409 has_attendees when switching off)
PUT    /api/admin/coaches/program    {program_offer}                  what the X-Ray says the program gives
GET    /api/admin/coaches/attendees  ?q=&coach=all|none|<id>&page=    → {items, total, page, pages}
POST   /api/admin/coaches/assign     {user_ids: [...], coach_id|null} → {assigned}

Coach (and admin) — a coach only ever reaches their own attendees
GET    /api/coach/attendees                ?coach_id= (admin only)    → {coach, items, total}
GET    /api/coach/attendees/{id}                                      → {attendee, questionnaire, results, activity, xray}
GET    /api/coach/attendees/{id}/questionnaire.pdf
POST   /api/coach/attendees/{id}/calls     {kind: debrief|followup, done}
POST   /api/coach/attendees/{id}/xray                                 → makes a new X-Ray (AI)
GET    /api/coach/attendees/{id}/xray                                 → the latest X-Ray
GET    /api/coach/attendees/{id}/xray.pdf
GET    /api/coach/attendees/{id}/report                               → the Consulting Direction Report (made if needed)
PUT    /api/coach/attendees/{id}/report    {edits: {field: value|null}}
POST   /api/coach/attendees/{id}/report/regenerate {keep_edits}
POST   /api/coach/attendees/{id}/report/shared     {shared}
GET    /api/coach/attendees/{id}/report.pdf                           the PDF to share with the attendee
PUT    /api/admin/coaches/report-settings  {direction_report}         event day, times, client size, fee ranges
"""
from __future__ import annotations

from typing import Optional
from urllib.parse import quote

from fastapi import APIRouter, Depends, Query
from fastapi.responses import Response
from pydantic import BaseModel, Field

from core.deps import admin_dep, user_dep
from core.errors import Forbidden

from .schemas import (
    AssignIn,
    CallIn,
    CoachEdit,
    CoachIn,
    DirectionEdit,
    DirectionRegen,
    DirectionSettings,
    DirectionShared,
)
from .service import CoachingService

router = APIRouter(tags=["coaching"])
Admin = Depends(admin_dep())


async def coach_or_admin(user: dict = Depends(user_dep())) -> dict:
    if (user.get("role") or "user") not in ("coach", "admin"):
        raise Forbidden("For coaches only.", code="coach_only")
    return user


Coach = Depends(coach_or_admin)


def get_service() -> CoachingService:
    return CoachingService()


Svc = Depends(get_service)


def _pdf(data: bytes, filename: str) -> Response:
    return Response(data, media_type="application/pdf", headers={
        "Content-Disposition": f"attachment; filename=\"{filename.encode('ascii', 'ignore').decode()}\"; "
                               f"filename*=UTF-8''{quote(filename)}",
        "Cache-Control": "no-store"})


# ================================================================================================== admin ====
class ProgramIn(BaseModel):
    program_offer: str = Field(..., max_length=2000)


@router.get("/admin/coaches")
async def coaches(_: dict = Admin, svc: CoachingService = Svc):
    return await svc.list_coaches()


@router.post("/admin/coaches")
async def add_coach(body: CoachIn, admin: dict = Admin, svc: CoachingService = Svc):
    return await svc.add_coach(admin, body.name, body.phone)


@router.put("/admin/coaches/program")
async def program(body: ProgramIn, _: dict = Admin, svc: CoachingService = Svc):
    return await svc.set_program_offer(body.program_offer)


@router.put("/admin/coaches/report-settings")
async def report_settings(body: DirectionSettings, _: dict = Admin, svc: CoachingService = Svc):
    return await svc.set_direction_settings(body.direction_report)


@router.get("/admin/coaches/attendees")
async def attendees(q: Optional[str] = Query(None, max_length=60), coach: str = Query("all", max_length=40),
                    page: int = Query(1, ge=1, le=10000), _: dict = Admin, svc: CoachingService = Svc):
    return await svc.attendees(q=q or "", coach=coach, page=page)


@router.post("/admin/coaches/assign")
async def assign(body: AssignIn, admin: dict = Admin, svc: CoachingService = Svc):
    return await svc.assign(admin, body.user_ids, body.coach_id)


@router.patch("/admin/coaches/{coach_id}")
async def edit_coach(coach_id: str, body: CoachEdit, _: dict = Admin, svc: CoachingService = Svc):
    return await svc.edit_coach(coach_id, name=body.name, active=body.active)


# ================================================================================================== coach ====
@router.get("/coach/attendees")
async def mine(coach_id: Optional[str] = Query(None, max_length=40), viewer: dict = Coach, svc: CoachingService = Svc):
    return await svc.my_attendees(viewer, coach_id)


@router.get("/coach/attendees/{user_id}")
async def one(user_id: str, viewer: dict = Coach, svc: CoachingService = Svc):
    return await svc.detail(viewer, user_id)


@router.get("/coach/attendees/{user_id}/questionnaire.pdf")
async def questionnaire_pdf(user_id: str, viewer: dict = Coach, svc: CoachingService = Svc):
    return _pdf(*await svc.questionnaire_pdf(viewer, user_id))


@router.post("/coach/attendees/{user_id}/calls")
async def call(user_id: str, body: CallIn, viewer: dict = Coach, svc: CoachingService = Svc):
    return await svc.set_call(viewer, user_id, body.kind, body.done)


@router.post("/coach/attendees/{user_id}/xray")
async def make_xray(user_id: str, viewer: dict = Coach, svc: CoachingService = Svc):
    return await svc.make_xray(viewer, user_id)


@router.get("/coach/attendees/{user_id}/xray")
async def xray(user_id: str, viewer: dict = Coach, svc: CoachingService = Svc):
    return await svc.get_xray(viewer, user_id)


@router.get("/coach/attendees/{user_id}/xray.pdf")
async def xray_pdf(user_id: str, viewer: dict = Coach, svc: CoachingService = Svc):
    return _pdf(*await svc.xray_pdf(viewer, user_id))


@router.get("/coach/attendees/{user_id}/report")
async def report(user_id: str, viewer: dict = Coach, svc: CoachingService = Svc):
    return await svc.report(viewer, user_id)


@router.put("/coach/attendees/{user_id}/report")
async def edit_report(user_id: str, body: DirectionEdit, viewer: dict = Coach, svc: CoachingService = Svc):
    return await svc.edit_report(viewer, user_id, body.edits)


@router.post("/coach/attendees/{user_id}/report/regenerate")
async def regenerate_report(user_id: str, body: DirectionRegen, viewer: dict = Coach, svc: CoachingService = Svc):
    return await svc.regenerate_report(viewer, user_id, body.keep_edits)


@router.post("/coach/attendees/{user_id}/report/shared")
async def share_report(user_id: str, body: DirectionShared, viewer: dict = Coach, svc: CoachingService = Svc):
    return await svc.share_report(viewer, user_id, body.shared)


@router.get("/coach/attendees/{user_id}/report.pdf")
async def report_pdf(user_id: str, viewer: dict = Coach, svc: CoachingService = Svc):
    return _pdf(*await svc.report_pdf(viewer, user_id))
