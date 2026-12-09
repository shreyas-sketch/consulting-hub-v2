"""Request bodies and response shapes for the questionnaire (never raw Mongo documents)."""
from __future__ import annotations

from typing import Optional, Union

from pydantic import BaseModel, Field

from util import iso

from .questions import BY_KEY, QUESTIONS, label_for

Answer = Union[str, list[str]]


class AnswersIn(BaseModel):
    # Shape only; the rules (known options, one line of text, "None of these yet" alone) are checked in the service.
    answers: dict[str, Answer] = Field(default_factory=dict, max_length=20)


def status_of(doc: Optional[dict]) -> str:
    """not_started | in_progress | submitted (the coach view shows the same three)."""
    if not doc:
        return "not_started"
    if doc.get("status") == "submitted":
        return "submitted"
    return "in_progress" if doc.get("answers") else "not_started"


def mine(doc: Optional[dict], *, due: bool) -> dict:
    return {"status": status_of(doc), "due": due, "answers": (doc or {}).get("answers") or {},
            "submitted_at": iso((doc or {}).get("submitted_at"))}


def readable(answers: dict) -> list[dict]:
    """Every question with the answer in words, for admin (and later the coach view and the blueprint)."""
    out = []
    for n, q in enumerate(QUESTIONS, 1):
        v = answers.get(q["key"])
        if q["kind"] == "line":
            words = v or None
        elif q["kind"] == "many":
            words = [label_for(q, x) or x for x in v] if isinstance(v, list) else None
        else:
            words = label_for(q, v) or v if v else None
        out.append({"n": n, "key": q["key"], "title": q["title"], "value": v, "answer": words})
    return out


def for_admin(doc: Optional[dict]) -> dict:
    """Read-only. `blocker` (question 10) is set apart: it is the coach's opening point on the call."""
    answers = (doc or {}).get("answers") or {}
    blocker = answers.get("blocker")
    return {"status": status_of(doc), "started_at": iso((doc or {}).get("started_at")),
            "submitted_at": iso((doc or {}).get("submitted_at")), "questions": readable(answers),
            "blocker": label_for(BY_KEY["blocker"], blocker) if blocker else None}
