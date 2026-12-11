"""Presentation Builder: photos for the title, section and closing slides.

The library is the Website tab's curated photo set (features/hosted_sites/engine/photo_library.json, Unsplash photos
free to use), without the portraits: a deck never shows a stranger's face as if it were the presenter. A slide names
a photo by its short code ("ws02"); the AI picks one from the list in its prompt, or pick() chooses one from the
slide's words.

Bytes: fetched once from images.unsplash.com at 1400 px and kept in Mongo (deck_photos {_id: code, data, at}), so
every later deck, edit and preview reuses them. When the AI is in fake mode (tests and QA, no network) a soft
gradient in the photo's mood stands in. A photo that can't be fetched is drawn as a plain panel: a deck never fails
for a picture.
"""
from __future__ import annotations

import io
import json
import logging
from functools import lru_cache
from pathlib import Path
from typing import Optional

import llm
from growth.clock import utcnow

log = logging.getLogger("decks")

LIBRARY_FILE = Path(__file__).resolve().parent / "hosted_sites" / "engine" / "photo_library.json"
URL = "https://images.unsplash.com/photo-{id}?w=1400&q=72&fm=jpg&fit=crop&auto=format"
_SKIP = {"portrait", "portrait-standin"}
_MOOD = {"dark": ("#1E2230", "#3A3F52"), "cool": ("#2E3A4A", "#8FA3B8"), "light": ("#D9D4C7", "#F4F1EA"),
         "warm": ("#5A4632", "#C9A27A")}


@lru_cache(maxsize=1)
def library() -> list[dict]:
    rows = json.loads(LIBRARY_FILE.read_text(encoding="utf-8"))
    return [r for r in rows if not (set(r["tags"].split(",")) & _SKIP)]


@lru_cache(maxsize=1)
def by_code() -> dict:
    return {r["code"]: r for r in library()}


CODES: frozenset = frozenset(r["code"] for r in library())


def prompt_list() -> str:
    """One line per photo for the AI: code, tags and what it shows."""
    return "\n".join(f"- {r['code']}: {r['alt']} ({r['tags']})" for r in library())


# words in a slide or niche → library tags
_TAGS = [
    (("factory", "manufactur", "plant", "production", "industr"), ("industry", "factory", "workshop")),
    (("health", "hospital", "clinic", "patient", "pharma", "medical"), ("healthcare",)),
    (("retail", "shop", "store", "fmcg", "consumer"), ("retail",)),
    (("food", "restaurant", "hotel", "hospitality"), ("food",)),
    (("finance", "bank", "loan", "fund", "invest", "cash", "₹", "revenue", "profit"), ("finance", "chart", "data")),
    (("energy", "power", "solar"), ("energy",)),
    (("tech", "software", "digital", "it ", "app", "data"), ("tech", "data")),
    (("team", "people", "hiring", "culture", "talent"), ("team", "meeting", "conversation")),
    (("plan", "strategy", "roadmap", "next step", "agree"), ("notebook-pen", "desk", "meeting")),
    (("india", "city", "market"), ("india-city", "india-architecture")),
    (("growth", "journey", "future"), ("journey", "nature", "city")),
]


def pick(text: str, used: Optional[set] = None, salt: int = 0) -> str:
    """A photo for a slide from its words (and the deck's topic), never one already used in the deck."""
    used = used or set()
    t = " " + (text or "").lower() + " "
    want: list[str] = []
    for words, tags in _TAGS:
        if any(w in t for w in words):
            want += list(tags)
    want += ["workspace", "meeting", "desk", "architecture", "texture"]
    for tag in want:
        hits = [r["code"] for r in library() if tag in r["tags"].split(",") and r["code"] not in used]
        if hits:
            return hits[salt % len(hits)]
    free = [r["code"] for r in library() if r["code"] not in used] or [r["code"] for r in library()]
    return free[salt % len(free)]


def _stand_in(code: str) -> bytes:
    """A soft diagonal gradient in the photo's mood (fake mode: tests and QA have no network)."""
    from PIL import Image, ImageDraw
    a, b = _MOOD.get(by_code().get(code, {}).get("mood", "dark"), _MOOD["dark"])
    ca, cb = [tuple(int(h[i:i + 2], 16) for i in (1, 3, 5)) for h in (a, b)]
    w, h = 420, 280
    img = Image.new("RGB", (w, h))
    px = ImageDraw.Draw(img)
    for x in range(w):
        t = x / (w - 1)
        px.line([(x, 0), (x, h)], fill=tuple(int(ca[i] + (cb[i] - ca[i]) * t) for i in range(3)))
    out = io.BytesIO()
    img.save(out, "JPEG", quality=80)
    return out.getvalue()


async def _download(code: str) -> Optional[bytes]:
    import httpx
    row = by_code().get(code)
    if not row:
        return None
    try:
        async with httpx.AsyncClient(timeout=15.0, follow_redirects=True) as c:
            r = await c.get(URL.format(id=row["id"]))
        if r.status_code == 200 and r.headers.get("content-type", "").startswith("image/") and len(r.content) > 2000:
            return r.content
        log.warning("deck photo %s: HTTP %s", code, r.status_code)
    except Exception as e:  # noqa: BLE001 — a missing picture never stops a deck
        log.warning("deck photo %s not fetched: %s", code, e)
    return None


async def get(db, code: str) -> Optional[bytes]:
    if code not in CODES:
        return None
    if llm.mode() == "fake":
        return _stand_in(code)
    doc = await db.deck_photos.find_one({"_id": code})
    if doc and doc.get("data"):
        return bytes(doc["data"])
    data = await _download(code)
    if data:
        await db.deck_photos.update_one({"_id": code}, {"$set": {"data": data, "at": utcnow()}}, upsert=True)
    return data


def codes_in(deck: dict) -> list[str]:
    return sorted({s.get("photo") for s in deck.get("slides", []) if s.get("photo") in CODES})


async def for_deck(db, deck: dict) -> dict:
    """{code: bytes} for every photo the deck uses (missing ones are left out)."""
    out = {}
    for code in codes_in(deck):
        data = await get(db, code)
        if data:
            out[code] = data
    return out
