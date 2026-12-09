"""HTTP layer for the questionnaire: parse, call the service, return its dict.

GET  /api/questionnaire                 → {questions, done_message, status, due, answers, submitted_at}
PUT  /api/questionnaire                 {answers: {key: value}}  → saves what's given so far (draft)
POST /api/questionnaire/submit          {answers: {all 10}}      → submits once; 409 already_submitted after that
GET  /api/admin/questionnaire/{user_id} → the answers in words, read-only (admin)
"""
from __future__ import annotations

from fastapi import APIRouter, Depends

from core.deps import admin_dep, user_dep

from .schemas import AnswersIn
from .service import QuestionnaireService

router = APIRouter(tags=["questionnaire"])
CurrentUser = Depends(user_dep())
Admin = Depends(admin_dep())


def get_service() -> QuestionnaireService:
    return QuestionnaireService()


@router.get("/questionnaire")
async def mine(user: dict = CurrentUser, svc: QuestionnaireService = Depends(get_service)):
    return await svc.mine(user)


@router.put("/questionnaire")
async def save(body: AnswersIn, user: dict = CurrentUser, svc: QuestionnaireService = Depends(get_service)):
    return await svc.save(user, body.answers)


@router.post("/questionnaire/submit")
async def submit(body: AnswersIn, user: dict = CurrentUser, svc: QuestionnaireService = Depends(get_service)):
    return await svc.submit(user, body.answers)


@router.get("/admin/questionnaire/{user_id}")
async def admin_one(user_id: str, _: dict = Admin, svc: QuestionnaireService = Depends(get_service)):
    return await svc.for_admin(user_id)
