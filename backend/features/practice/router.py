"""HTTP layer for Practice in Pictures."""
from __future__ import annotations

from fastapi import APIRouter, Depends

from core.deps import user_dep

from .service import PracticeService

router = APIRouter(prefix="/practice", tags=["practice"])
CurrentUser = Depends(user_dep())


def get_service() -> PracticeService:
    return PracticeService()


Service = Depends(get_service)


@router.get("")
async def mine(user: dict = CurrentUser, svc: PracticeService = Service):
    return await svc.mine(user)


@router.post("/method")
async def method(user: dict = CurrentUser, svc: PracticeService = Service):
    return await svc.method(user)
