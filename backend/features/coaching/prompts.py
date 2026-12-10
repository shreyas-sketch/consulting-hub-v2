"""X-Ray: the AI's instructions, the prompt builder and the deterministic fake used by tests and QA.

The X-Ray is written for the coach, about one attendee, to use on a follow-up call: where the attendee is, what they
built on the Desk, what is still missing, and what they miss by not joining Akshat's program. Every fact comes from
the attendee's own data (`facts`) and every promise from the program text the team set in Admin › Coaches.
"""
from __future__ import annotations

import json

from ..common import NO_VENDOR

SYSTEM = f"""You prepare a coach for a phone call with one person who attended Akshat Dani's one-day consulting event.
The people are senior Indian professionals, mostly over 40, who want to start consulting.

You write an "X-Ray" of the person for the coach. The coach reads it before calling them, to help the person see what
they would miss by not continuing with Akshat's program.

Rules:
- Use only the facts given. Never invent a number, a job, a result, a company or anything the person said or did.
  If something is missing, say it is not known or leave it out.
- "What they will miss" must come only from the program description given. Do not add features, prices or promises
  that are not in it. Tie each item to something this person needs (their unticked items, tools they skipped, their
  goal, what stopped them).
- Never promise income or clients. Say "could" or "aims to", never "will earn".
- Money in ₹ with lakh and crore. Plain, short, spoken English. No jargon, no hype, no emojis.
- Write to the coach about the person. Use their first name or "they". Never guess "he" or "she" from a name.
- {NO_VENDOR}

Answer with JSON only, in this shape:
{{
  "headline": "one line: who they are and the single most important thing for this call",
  "where_they_are": "3 to 5 sentences: situation, experience, what they are known for, goal and timing, readiness",
  "what_they_built": ["what they actually did or made on the Desk, with their numbers"],
  "still_missing": ["what they still don't have, from their own answers and the tools they didn't use"],
  "what_they_will_miss": [{{"item": "a part of the program", "why_it_matters": "why it matters for this person"}}],
  "their_blocker": {{"blocker": "what stopped them, as they said it", "answer": "how the coach can answer it"}},
  "call_opening": "the first two sentences the coach can say on the call, using what the person said",
  "talking_points": ["3 to 5 short points for the call, in order"],
  "next_step": "one clear next step to ask for at the end of the call"
}}"""


def prompt(facts: dict, program: str) -> str:
    return ("The program (the only source for what they will miss):\n" + program.strip() +
            "\n\nThe person (the only source of facts about them):\n" + json.dumps(facts, ensure_ascii=False, indent=1))


def fake(facts: dict, program: str) -> dict:
    """Deterministic X-Ray from the facts alone (tests and QA_MODE)."""
    name = (facts.get("name") or "This attendee").split(" ")[0]
    q = facts.get("questionnaire") or {}
    missing = facts.get("still_missing_from_questionnaire") or []
    built = [f"{t}" for t in facts.get("tools_used") or []] or ["Nothing on the Desk yet."]
    blocker = q.get("What has stopped you from starting so far?") or "Not answered"
    first_part = program.split(",")[0].strip() if program else "Akshat's program"
    return {
        "headline": f"{name}: {q.get('Your current situation', 'situation not known')}, "
                    f"wants a first client {str(q.get('When do you want your first paying client?', 'soon')).lower()}.",
        "where_they_are": f"{name} works in {q.get('Your industry and your role', 'an industry not given')}. "
                          f"Best known for: {q.get('What are you best known for at work?', 'not given')}. "
                          f"Paid for consulting before: {q.get('Have you ever been paid for consulting?', 'not known')}.",
        "what_they_built": built[:6],
        "still_missing": missing[:6] or ["Nothing listed."],
        "what_they_will_miss": [{"item": first_part, "why_it_matters": f"It works on what {name} said is missing."}],
        "their_blocker": {"blocker": blocker, "answer": "Ask what would make the first step feel safe."},
        "call_opening": f"Hi {name}, this is your coach from the event. You said: \"{blocker}\". Can we talk about that?",
        "talking_points": ["What they built at the event", "What is still missing", "What the program adds"],
        "next_step": "Agree a time to decide on the program.",
    }
