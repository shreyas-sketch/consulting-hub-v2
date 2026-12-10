"""The 11 questions of the event questionnaire, word for word from the One-Day Consulting Event brief (9 Dec 2026), plus
question 3, the annual salary (added 10 Dec 2026; shown in the Direction Report's starting point by code, never sent to the AI). Questionnaires sent
before it was added show it as not answered.

Answers are stored by option `value`, never by label, so the wording can change later without touching saved answers.
Kinds:
    one   tap one option
    many  tick any options (at least one); `none` is the "None of these yet" option, which can't be ticked with others
    line  one short line of typing
"""
from __future__ import annotations

from typing import Optional

LINE_MIN, LINE_MAX = 2, 120

QUESTIONS: list[dict] = [
    {"key": "situation", "kind": "one", "title": "Your current situation", "options": [
        ("job", "In a full-time job"),
        ("retired", "Retired or about to retire"),
        ("between", "Between jobs"),
        ("consulting", "Already consulting or freelancing"),
        ("business", "Running my own business"),
    ]},
    {"key": "experience", "kind": "one", "title": "Your years of work experience", "options": [
        ("under_10", "Under 10"),
        ("10_15", "10 to 15"),
        ("15_25", "15 to 25"),
        ("25_plus", "25+"),
    ]},
    {"key": "salary", "kind": "one", "title": "Your current annual salary",
     "hint": "Before tax. It goes in your Consulting Direction Report. Only you, your coach and the event team see it.", "options": [
        ("under_10l", "Under ₹10 lakh"),
        ("10l_20l", "₹10 lakh to ₹20 lakh"),
        ("20l_35l", "₹20 lakh to ₹35 lakh"),
        ("35l_50l", "₹35 lakh to ₹50 lakh"),
        ("50l_1cr", "₹50 lakh to ₹1 crore"),
        ("1cr_plus", "₹1 crore+"),
        ("no_salary", "Not drawing a salary right now"),
        ("rather_not", "I'd rather not say"),
    ]},
    {"key": "industry_role", "kind": "line", "title": "Your industry and your role", "placeholder": "Pharma, Sales Head"},
    {"key": "known_for", "kind": "line", "title": "What are you best known for at work?",
     "placeholder": "Turning around loss-making branches"},
    {"key": "paid_before", "kind": "one", "title": "Have you ever been paid for consulting?", "options": [
        ("never", "Never"),
        ("once_twice", "Once or twice"),
        ("regularly", "Regularly"),
    ]},
    {"key": "why", "kind": "one", "title": "Why consulting?", "options": [
        ("alongside_job", "Income alongside my job"),
        ("replace_job", "Replace my job income"),
        ("after_retirement", "A career after retirement"),
        ("freedom", "Freedom over my time"),
    ]},
    {"key": "income_goal", "kind": "one", "title": "Monthly consulting income you want a year from now", "options": [
        ("50k_1l", "₹50,000 to ₹1 lakh"),
        ("1l_2l", "₹1 lakh to ₹2 lakh"),
        ("2l_5l", "₹2 lakh to ₹5 lakh"),
        ("5l_plus", "₹5 lakh+"),
    ]},
    {"key": "first_client", "kind": "one", "title": "When do you want your first paying client?", "options": [
        ("30_days", "Within 30 days"),
        ("3_months", "Within 3 months"),
        ("6_months", "Within 6 months"),
        ("1_year", "Within a year"),
    ]},
    {"key": "have", "kind": "many", "title": "Which of these do you already have?", "hint": "Tick all that apply.",
     "none": "none", "options": [
         ("niche", "A clear niche: who I help and with what"),
         ("diagnose", "A method to diagnose a business problem"),
         ("proposal", "A proposal I can send to a client"),
         ("fee", "A fee I'm confident quoting"),
         ("client_target", "A clear number of clients I'm aiming for"),
         ("first_clients", "A list of people who could be my first clients"),
         ("conversation", "A way to open a first client conversation"),
         ("linkedin", "A LinkedIn profile that shows me as a consultant"),
         ("website_deck", "A website or deck for my practice"),
         ("none", "None of these yet"),
     ]},
    {"key": "blocker", "kind": "one", "title": "What has stopped you from starting so far?", "options": [
        ("where_to_start", "I don't know where to start"),
        ("niche", "I'm not sure of my niche"),
        ("get_clients", "I don't know how to get clients"),
        ("will_pay", "I'm not sure anyone will pay me"),
        ("no_time", "No time alongside my job"),
    ]},
]

BY_KEY: dict[str, dict] = {q["key"]: q for q in QUESTIONS}
KEYS: tuple[str, ...] = tuple(BY_KEY)
DONE_MESSAGE = "Done. Your coach will share your blueprint with you before the event."


def option_values(q: dict) -> set[str]:
    return {v for v, _ in q.get("options", [])}


def label_for(q: dict, value: str) -> Optional[str]:
    return dict(q.get("options", [])).get(value)


def public() -> list[dict]:
    """The questions as the screen needs them."""
    out = []
    for n, q in enumerate(QUESTIONS, 1):
        row = {"n": n, "key": q["key"], "kind": q["kind"], "title": q["title"]}
        if q.get("options"):
            row["options"] = [{"value": v, "label": lbl} for v, lbl in q["options"]]
        for k in ("placeholder", "hint", "none"):
            if q.get(k):
                row[k] = q[k]
        if q["kind"] == "line":
            row["max_length"] = LINE_MAX
        out.append(row)
    return out
