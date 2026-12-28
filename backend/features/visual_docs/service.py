"""Rules for Visual Builder documents: one set of ideas uses one visual; everything after that (layouts, styles, edits,
exports) is free."""
from __future__ import annotations

import json
import logging
import re
import uuid
from typing import Optional

from fastapi import UploadFile
from starlette.concurrency import run_in_threadpool

import indexes
import llm
import plans
from core.errors import BadRequest, Conflict, NotFound, PayloadTooLarge
from growth import events
from growth.clock import utcnow

from .. import docs as reader
from ..common import as_list, run_metered, text
from ..practice.pictures import method_key
from ..program_button import program_for
from . import export, prompts, schemas
from .repository import VisualDocRepository
from .spec import SpecError, clean_idea, clean_visual, given_numbers
from .starters import starters

log = logging.getLogger("tools")
indexes.register("visual_docs", [("user_id", 1), ("updated_at", -1)])
indexes.register("visual_sets", [("user_id", 1), ("doc_id", 1), ("at", -1)])

events.register("visual_saved", "Saved an image from the Visual Builder reveal — client", client=True)

FEATURE = "visuals"
MAX_DOCS = 200
MAX_DOC_BYTES = 2_000_000
TEXT_MAX = 12_000
IMPORT_WORDS = 12_000


def clean_blocks(raw: list) -> list[dict]:
    out, seen = [], set()
    for b in raw:
        bid = b.get("id")
        if not isinstance(bid, str) or not re.fullmatch(r"[a-z0-9]{1,16}", bid) or bid in seen:
            raise BadRequest("This page couldn't be saved: a part of it has no name.", code="bad_block")
        seen.add(bid)
        if b.get("type") == "text":
            out.append({"id": bid, "type": "text", "text": str(b.get("text") or "").replace("\x00", "")[:TEXT_MAX]})
        elif b.get("type") == "visual":
            try:
                row = {"id": bid, "type": "visual", "visual": clean_visual(b.get("visual"))}
            except SpecError as e:
                raise BadRequest(f"This visual can't be saved: {e}.", code="bad_visual")
            if isinstance(b.get("from"), str) and re.fullmatch(r"[a-z0-9]{1,16}", b["from"]):
                row["from"] = b["from"]
            out.append(row)
        else:
            raise BadRequest("This page couldn't be saved: it has a part we don't know.", code="bad_block")
    if len(json.dumps(out)) > MAX_DOC_BYTES:
        raise PayloadTooLarge("This page is too long to save. Move part of it to a new page.")
    return out


_ITEM = re.compile(r"\s*(?:[-•*▪●]|\d{1,2}[.)])\s+")


def paragraphs(data: bytes, filename: str) -> list[str]:
    """An uploaded file as paragraphs, using Doc Reader's readers (and its checks and messages). The items of a list
    stay together in one paragraph: a list is usually what the member wants drawn as one picture."""
    checked = reader.read_file(data, filename)
    kind = checked["kind"]
    raw = reader._docx_text(data) if kind == "docx" else "\n\n".join(reader._pdf_pages(data)) if kind == "pdf" else reader._decode(data)
    lines = [" ".join(x.split()) for x in raw.replace("\r\n", "\n").replace("\x00", " ").split("\n")]
    # Lines broken at the page edge are joined. In Word every line is a paragraph; in a text file without a single
    # empty line, too.
    wrapped = kind == "pdf" or (kind != "docx" and any(a and not b and c for a, b, c in zip(lines, lines[1:], lines[2:])))
    out: list[str] = []
    prev = ""                                             # "" after a gap, else "item" or "line"
    for x in lines:
        if not x:
            prev = "" if prev != "item" else "gap"
            continue
        item = _ITEM.match(x)
        head = kind == "md" and x.startswith("#")
        body = reader.strip_markdown(_ITEM.sub("", x, count=1) if item else x) if kind == "md" else _ITEM.sub("", x, count=1) if item else x
        body = body.strip()
        if item and prev in ("item", "gap"):
            out[-1] += "\n• " + body
        elif item:
            out.append("• " + body)
        elif wrapped and not head and (prev == "item" or (prev == "line" and not (kind == "pdf" and re.search(r"[.!?:]$", out[-1])))):
            out[-1] += " " + body
        else:
            out.append(body)
        prev = "item" if item or (prev == "item" and wrapped and not head) else "" if head else "line"
    kept, words = [], 0
    for p in out:
        words += len(p.split())
        if not p.strip() or words > IMPORT_WORDS or len(kept) >= 300:
            continue
        kept.append(p[:TEXT_MAX])
    return kept


class VisualDocService:
    def __init__(self, repo: Optional[VisualDocRepository] = None):
        self.repo = repo or VisualDocRepository()

    async def _open(self, user: dict) -> str:
        await plans.require(self.repo.db, user, FEATURE)
        return str(user["_id"])

    async def _doc(self, uid: str, doc_id: str) -> dict:
        d = await self.repo.get(uid, doc_id)
        if not d:
            raise NotFound("Page not found.")
        return d

    # ---- pages ----
    async def listing(self, user: dict) -> dict:
        uid = await self._open(user)
        return {"items": [schemas.row(d) for d in await self.repo.listing(uid)], "brand": schemas.brand(await self.repo.brand(uid))}

    async def start(self, user: dict) -> dict:
        """What the first screen offers: texts from their own answers, the name for "Make it mine", the program button."""
        uid = await self._open(user)
        o = await self.repo.option(uid)
        m = await self.repo.method(method_key(uid, o)) if o else None
        return {"starters": starters(o, m), "me": {"name": text(user.get("name"), 60), "title": text((o or {}).get("title"), 80)},
                "program": await program_for(self.repo.db, user)}

    async def _create(self, uid: str, title: str, blocks: list[dict]) -> dict:
        if await self.repo.count(uid) >= MAX_DOCS:
            raise Conflict(f"You can keep {MAX_DOCS} pages. Delete one you don't need.", code="cap")
        now = utcnow()
        d = {"_id": uuid.uuid4().hex, "user_id": uid, "title": text(title, 120), "blocks": blocks, "at": now, "updated_at": now}
        await self.repo.add(d)
        return schemas.full(d, [])

    async def create(self, user: dict, title: str, blocks: list) -> dict:
        uid = await self._open(user)
        return await self._create(uid, title, clean_blocks(blocks))

    async def detail(self, user: dict, doc_id: str) -> dict:
        uid = await self._open(user)
        d = await self._doc(uid, doc_id)
        return {**schemas.full(d, await self.repo.sets(uid, doc_id)), "brand": schemas.brand(await self.repo.brand(uid))}

    async def save(self, user: dict, doc_id: str, title: str, blocks: list) -> dict:
        uid = await self._open(user)
        if not await self.repo.save(uid, doc_id, text(title, 120), clean_blocks(blocks)):
            raise NotFound("Page not found.")
        return {"ok": True}

    async def remove(self, user: dict, doc_id: str) -> dict:
        uid = await self._open(user)
        await self._doc(uid, doc_id)
        await self.repo.remove(uid, doc_id)
        return {"ok": True}

    async def import_file(self, user: dict, file: UploadFile) -> dict:
        uid = await self._open(user)
        name = file.filename or ""
        reader.kind_of(name)                              # wrong type: refuse before reading the bytes
        data = await file.read(reader.MAX_BYTES + 1)
        parts = await run_in_threadpool(paragraphs, data, name)
        return await self._create(uid, reader.title_from(name), [{"id": f"p{i}", "type": "text", "text": p} for i, p in enumerate(parts)])

    # ---- ideas (the one step that uses AI) ----
    async def ideas(self, user: dict, doc_id: str, body: schemas.IdeasIn) -> dict:
        uid = await self._open(user)
        await self._doc(uid, doc_id)
        want = body.want or ""
        given = given_numbers(body.text)
        if want in ("chart", "numbers") and len(given) < 2:
            raise BadRequest("This text has no numbers to draw. Pick text with two or more numbers in it.", code="need_numbers")

        async def work(plan: str) -> dict:
            raw = await llm.complete_json(task="visual_ideas", system=prompts.SYSTEM, prompt=prompts.build(body.text, body.before, body.after, want, body.quick),
                                          fake=lambda: prompts.fake(body.text, want), model="strong", max_tokens=6000)
            good = []
            for idea in as_list(raw.get("ideas") if isinstance(raw, dict) else None)[:8]:
                try:
                    good.append(clean_idea(idea, given))
                except SpecError as e:
                    log.info("visual idea dropped: %s", e)
            if not good:
                raise llm.LLMError("visual ideas: none passed the checks")
            row = {"_id": uuid.uuid4().hex, "user_id": uid, "doc_id": doc_id, "block_id": body.block_id, "text": body.text, "want": want, "ideas": good, "at": utcnow()}
            await self.repo.add_set(row)
            await events.track(self.repo.db, "visual_made", user_id=uid, props={"kind": good[0]["family"], "ideas": len(good)})
            return schemas.idea_set(row)
        return await run_metered(self.repo.db, user, FEATURE, work, retry=True)

    # ---- brand and export ----
    async def save_brand(self, user: dict, body: schemas.BrandIn) -> dict:
        uid = await self._open(user)
        await self.repo.save_brand(uid, {**body.model_dump(), "name": text(body.name, 40) or "My brand"})
        return schemas.brand(await self.repo.brand(uid))

    async def export(self, user: dict, body: schemas.ExportIn) -> bytes:
        await self._open(user)
        draw = export.to_pptx if body.kind == "pptx" else export.to_pdf
        try:
            return await run_in_threadpool(draw, body.scenes, text(body.title, 200) or "Visual", text(user.get("name"), 100))
        except export.NoGlyph:
            raise BadRequest("This visual has letters the PDF fonts don't have.", code="glyphs")
        except export.BadPath:
            raise BadRequest("This visual couldn't be exported.", code="bad_scene")
