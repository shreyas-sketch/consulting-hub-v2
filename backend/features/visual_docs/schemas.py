"""Request bodies and response shapes for Visual Builder documents."""
from __future__ import annotations

from typing import Annotated, Any, Literal, Optional

from pydantic import BaseModel, Field

from util import iso

from .prompts import FAMILIES

Hex = Annotated[str, Field(pattern=r"^#[0-9a-fA-F]{6}$")]
BlockId = Field(..., pattern=r"^[a-z0-9]{1,16}$")


class DocIn(BaseModel):
    title: str = Field("", max_length=200)
    blocks: list[dict[str, Any]] = Field(default_factory=list, max_length=400)


class IdeasIn(BaseModel):
    block_id: str = BlockId
    text: str = Field(..., min_length=12, max_length=6000)
    before: str = Field("", max_length=1500)
    after: str = Field("", max_length=1500)
    quick: bool = False                                         # the reveal: fewer ideas, so a full room waits less
    want: Optional[Literal[tuple(FAMILIES)]] = None            # type: ignore[valid-type]


class BrandIn(BaseModel):
    name: str = Field("My brand", max_length=40)
    colors: list[Hex] = Field(..., min_length=1, max_length=6)
    bg: Hex = "#ffffff"
    font: Literal["sans", "serif", "hand"] = "sans"
    look: Literal["tint", "solid", "gradient", "outline"] = "solid"


class Fill(BaseModel):
    from_: Hex = Field(..., alias="from")
    to: Hex
    angle: float = Field(90, ge=-360, le=360)


Num = Field(..., ge=-20000, le=20000, allow_inf_nan=False)


class PathItem(BaseModel):
    t: Literal["path"]
    d: str = Field(..., max_length=30000, pattern=r"^[MLHVCSQTAZmlhvcsqtaz0-9eE\s,.+-]+$")
    x: float = Field(0, ge=-20000, le=20000, allow_inf_nan=False)          # placed at (x, y), scaled by k (icons)
    y: float = Field(0, ge=-20000, le=20000, allow_inf_nan=False)
    k: float = Field(1, gt=0, le=200, allow_inf_nan=False)
    fill: Optional[Hex | Fill] = None
    stroke: Optional[Hex] = None
    sw: float = Field(0, ge=0, le=400, allow_inf_nan=False)
    dash: bool = False
    op: float = Field(1, ge=0, le=1, allow_inf_nan=False)


class TextItem(BaseModel):
    t: Literal["text"]
    x: float = Num
    y: float = Num
    w: float = Field(..., ge=0, le=20000, allow_inf_nan=False)
    lines: list[str] = Field(..., min_length=1, max_length=40)
    size: float = Field(..., gt=0, le=400, allow_inf_nan=False)
    lh: float = Field(..., gt=0, le=800, allow_inf_nan=False)
    weight: Literal[400, 700] = 400
    font: Literal["sans", "serif", "hand"] = "sans"
    fill: Hex
    anchor: Literal["start", "middle", "end"] = "start"


class SceneIn(BaseModel):
    w: float = Field(..., ge=50, le=12000, allow_inf_nan=False)
    h: float = Field(..., ge=50, le=12000, allow_inf_nan=False)
    bg: Optional[Hex] = None
    items: list[PathItem | TextItem] = Field(..., max_length=3000)


class ExportIn(BaseModel):
    kind: Literal["pptx", "pdf"]
    title: str = Field("Visual", max_length=200)
    scenes: list[SceneIn] = Field(..., min_length=1, max_length=40)


def row(d: dict) -> dict:
    visuals = [b["visual"] for b in d["blocks"] if b["type"] == "visual"]
    return {"id": d["_id"], "title": d["title"], "visuals": len(visuals), "cover": visuals[0] if visuals else None, "updated_at": iso(d["updated_at"])}


def idea_set(s: dict) -> dict:
    return {"id": s["_id"], "block_id": s["block_id"], "text": s["text"], "want": s.get("want"), "ideas": s["ideas"], "at": iso(s["at"])}


def full(d: dict, sets: list[dict]) -> dict:
    return {"id": d["_id"], "title": d["title"], "blocks": d["blocks"], "sets": [idea_set(s) for s in sets], "updated_at": iso(d["updated_at"])}


def brand(b: Optional[dict]) -> Optional[dict]:
    return {k: b[k] for k in ("name", "colors", "bg", "font", "look")} if b else None
