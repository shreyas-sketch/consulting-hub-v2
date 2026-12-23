"""Rules for the event questionnaire. No HTTP here.

- It is due (the app opens it straight after sign-up and won't let the attendee past it) for a free account that
  hasn't submitted, while Admin › Switches › "Event questionnaire" is on. Paid members and the team are never sent
  to it, except a paid member an admin has reset: they start over from it like a new sign-up.
- Every answer is saved as it is given (a refresh or a dropped connection loses nothing).
- All 10 answers are needed to submit. The attendee submits once; after that nobody can change the answers.
"""
from __future__ import annotations

import re
from typing import Any, Optional

import plans
from core import flags
from core.errors import Conflict, InvalidInput
from growth import events

from . import schemas
from .questions import BY_KEY, DONE_MESSAGE, KEYS, LINE_MAX, LINE_MIN, QUESTIONS, option_values, public
from .repository import AlreadySubmitted, QuestionnaireRepository

FLAG = "EVENT_QUESTIONNAIRE"
_SPACES = re.compile(r"\s+")


def clean(key: str, value: Any) -> Any:
    """One answer, checked and tidied. Raises InvalidInput (code = the question's key) with a plain sentence."""
    q = BY_KEY.get(key)
    if q is None:
        raise InvalidInput("That question isn't on the form.", code="unknown_question")
    if q["kind"] == "line":
        v = _SPACES.sub(" ", value).strip() if isinstance(value, str) else ""
        if len(v) < LINE_MIN:
            raise InvalidInput(f"Answer this one: {q['title'].rstrip('?')}.", code=key)
        if len(v) > LINE_MAX:
            raise InvalidInput(f"Keep it to one short line (up to {LINE_MAX} letters).", code=key)
        return v
    allowed = option_values(q)
    if q["kind"] == "one":
        if not isinstance(value, str) or value not in allowed:
            raise InvalidInput(f"Choose one answer: {q['title'].rstrip('?')}.", code=key)
        return value
    # many
    picked = [value] if isinstance(value, str) else value if isinstance(value, list) else []
    picked = list(dict.fromkeys(x for x in picked if isinstance(x, str)))          # keep order, drop repeats
    if not picked or any(x not in allowed for x in picked):
        raise InvalidInput("Tick at least one.", code=key)
    none = q.get("none")
    if none in picked and len(picked) > 1:
        raise InvalidInput('"None of these yet" can\'t be ticked with the others.', code=key)
    return [v for v, _ in q["options"] if v in picked]                              # in the form's order


class QuestionnaireService:
    def __init__(self, repo: Optional[QuestionnaireRepository] = None) -> None:
        self.repo = repo or QuestionnaireRepository()

    @property
    def db(self):
        return self.repo.db

    async def is_due(self, user: dict, doc: Optional[dict]) -> bool:
        if not flags.is_on(FLAG) or (user.get("role") or "user") != "user":      # team and coaches never
            return False
        if schemas.status_of(doc) == "submitted":
            return False
        if user.get("reset_at"):
            return True
        return (await plans.effective_plan(self.db, user))["plan"] == "free"

    async def mine(self, user: dict) -> dict:
        doc = await self.repo.get(str(user["_id"]))
        return {"questions": public(), "done_message": DONE_MESSAGE,
                **schemas.mine(doc, due=await self.is_due(user, doc))}

    async def save(self, user: dict, answers: dict) -> dict:
        """Saves the answers given so far. An empty text box or an empty tick list clears that answer."""
        good, cleared = {}, []
        for key, value in answers.items():
            if key not in BY_KEY:
                continue                      # an old screen's question: ignore, don't fail the save
            if value in ("", [], None) or (isinstance(value, str) and not value.strip()):
                cleared.append(key)
                continue
            good[key] = clean(key, value)
        uid = str(user["_id"])
        first = await self.repo.get(uid) is None
        try:
            doc = await self.repo.save_draft(uid, good, cleared)
        except AlreadySubmitted:
            raise Conflict("You've already sent your answers.", code="already_submitted") from None
        if first:
            await events.track(self.db, "questionnaire_started", user_id=uid)
        return schemas.mine(doc, due=await self.is_due(user, doc))

    async def submit(self, user: dict, answers: dict) -> dict:
        missing = [q for q in QUESTIONS if answers.get(q["key"]) in (None, "", [])]
        if missing:
            n = KEYS.index(missing[0]["key"]) + 1
            raise InvalidInput(f"Answer question {n} first: {missing[0]['title'].rstrip('?')}.", code=missing[0]["key"],
                               missing=[q["key"] for q in missing])
        final = {k: clean(k, answers[k]) for k in KEYS}
        uid = str(user["_id"])
        try:
            doc = await self.repo.submit(uid, final)
        except AlreadySubmitted:
            raise Conflict("You've already sent your answers.", code="already_submitted") from None
        await events.track(self.db, "questionnaire_submitted", user_id=uid,
                           props={k: final[k] for k in KEYS if BY_KEY[k]["kind"] != "line"})
        from ..coaching import direction  # the coach's Consulting Direction Report, written in the background
        direction.after_submit(self.db, uid)
        return {**schemas.mine(doc, due=False), "done_message": DONE_MESSAGE}

    async def for_admin(self, user_id: str) -> dict:
        return schemas.for_admin(await self.repo.get(user_id))
