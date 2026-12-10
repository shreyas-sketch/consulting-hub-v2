"""Coaches: Admin adds coaches and assigns attendees to them; each coach logs in with their mobile number and sees
their own attendees, each one's questionnaire (PDF), activity on the Desk, two call ticks and an AI-written X-Ray PDF
for the follow-up call (One-Day Consulting Event brief, "Coach view").

Layout as features/cases/ (see docs/ARCHITECTURE.md):

    router.py      HTTP only, plus who may call what (admin / coach)
    service.py     the rules: coach accounts, assigning, a coach reaches only their own attendees, the X-Ray
    repository.py  the only code that queries coach fields on `users`, and `xrays`
    prompts.py     the X-Ray's instructions and its deterministic fake
    schemas.py     request bodies, response mappers, activity in plain words
    pdf.py         the questionnaire and X-Ray PDFs
    direction*.py  the Consulting Direction Report: rules, Claude's lines and checks, the PDF
"""
from growth import events

from .router import router
from .service import CoachingService

events.register("coach_added", "Admin added a coach")
events.register("coach_assigned", "Admin assigned attendees to a coach (props.coach_id, n)")
events.register("coach_call_ticked", "Coach ticked a call (props.kind debrief|followup, done)")
events.register("xray_made", "Coach made an X-Ray for an attendee")
events.register("report_written", "A coach wrote an attendee's Consulting Direction Report again (props.source ai|standard)")
events.register("report_edited", "Coach edited the written parts of a Consulting Direction Report (props.fields)")
events.register("report_shared", "Coach marked a Consulting Direction Report as shared with the attendee")

__all__ = ["router", "CoachingService"]
