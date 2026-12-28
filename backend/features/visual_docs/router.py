"""HTTP layer for Visual Builder documents: parse the request, call the service, return its dict."""
from __future__ import annotations

from fastapi import APIRouter, Depends, File, UploadFile
from fastapi.responses import Response

from core.deps import user_dep

from .schemas import BrandIn, DocIn, ExportIn, IdeasIn
from .service import VisualDocService

router = APIRouter(prefix="/visual-docs", tags=["visual-builder"])
CurrentUser = Depends(user_dep())
TYPES = {"pptx": "application/vnd.openxmlformats-officedocument.presentationml.presentation", "pdf": "application/pdf"}


def get_service() -> VisualDocService:
    return VisualDocService()


Service = Depends(get_service)


@router.get("")
async def listing(user: dict = CurrentUser, svc: VisualDocService = Service):
    return await svc.listing(user)


@router.get("/starters")
async def starters(user: dict = CurrentUser, svc: VisualDocService = Service):
    return await svc.start(user)


@router.post("")
async def create(body: DocIn, user: dict = CurrentUser, svc: VisualDocService = Service):
    return await svc.create(user, body.title, body.blocks)


@router.post("/import")
async def import_file(file: UploadFile = File(...), user: dict = CurrentUser, svc: VisualDocService = Service):
    return await svc.import_file(user, file)


@router.put("/brand")
async def save_brand(body: BrandIn, user: dict = CurrentUser, svc: VisualDocService = Service):
    return await svc.save_brand(user, body)


@router.post("/export")
async def export(body: ExportIn, user: dict = CurrentUser, svc: VisualDocService = Service):
    return Response(await svc.export(user, body), media_type=TYPES[body.kind], headers={"Cache-Control": "no-store"})


@router.get("/{doc_id}")
async def detail(doc_id: str, user: dict = CurrentUser, svc: VisualDocService = Service):
    return await svc.detail(user, doc_id)


@router.put("/{doc_id}")
async def save(doc_id: str, body: DocIn, user: dict = CurrentUser, svc: VisualDocService = Service):
    return await svc.save(user, doc_id, body.title, body.blocks)


@router.delete("/{doc_id}")
async def remove(doc_id: str, user: dict = CurrentUser, svc: VisualDocService = Service):
    return await svc.remove(user, doc_id)


@router.post("/{doc_id}/ideas")
async def ideas(doc_id: str, body: IdeasIn, user: dict = CurrentUser, svc: VisualDocService = Service):
    return await svc.ideas(user, doc_id, body)
