"""Event questionnaire: 10 questions every event attendee answers straight after sign-up (One-Day Consulting Event
brief, 1.2). The answers are what the pre-event blueprint, the coach view and Akshat's live screen are built from.

Layout as features/cases/ (see docs/ARCHITECTURE.md); there is no AI here, so no prompts.py.

    questions.py   the 10 questions and their options (stored by value, shown by label)
    router.py      HTTP only
    service.py     the rules: when it is due, checking answers, submit once
    repository.py  the only code that queries `questionnaires`
    schemas.py     request body and response mappers
"""
from growth import events

from .questions import QUESTIONS
from .router import router
from .service import FLAG, QuestionnaireService

events.register("questionnaire_started", "Event questionnaire: first answer saved")
events.register("questionnaire_submitted", "Event questionnaire: all 10 answers sent")

__all__ = ["router", "QUESTIONS", "QuestionnaireService", "FLAG"]
