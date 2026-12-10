"""The two PDFs a coach downloads for an attendee: their questionnaire, and their X-Ray.

A4, the app's colours (navy, cobalt, teal for what the AI wrote), Manrope with the ₹ sign (fonts registered by
features/deck_layout). Every text value is escaped before it reaches reportlab's mini-markup.
"""
from __future__ import annotations

import io
from typing import Iterable, Optional
from xml.sax.saxutils import escape

from reportlab.lib import colors
from reportlab.lib.enums import TA_LEFT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.platypus import KeepTogether, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

from ..deck_layout import FONTS

INK, MUTED, LINE = colors.HexColor("#13213a"), colors.HexColor("#56657d"), colors.HexColor("#d7e0ec")
COBALT, TEAL, NAVY = colors.HexColor("#1d4ed8"), colors.HexColor("#0f766e"), colors.HexColor("#0f2747")
COBALT_TINT = colors.HexColor("#eef2fc")

R, SB, B = FONTS["regular"], FONTS["semibold"], FONTS["bold"]
S = {
    "kicker": ParagraphStyle("kicker", fontName=SB, fontSize=9, leading=12, textColor=COBALT),
    "title": ParagraphStyle("title", fontName=B, fontSize=20, leading=25, textColor=INK, spaceAfter=2),
    "meta": ParagraphStyle("meta", fontName=R, fontSize=9, leading=13, textColor=MUTED),
    "h2": ParagraphStyle("h2", fontName=B, fontSize=12, leading=16, textColor=INK, spaceBefore=10, spaceAfter=4),
    "q": ParagraphStyle("q", fontName=R, fontSize=9, leading=12, textColor=MUTED),
    "a": ParagraphStyle("a", fontName=SB, fontSize=10.5, leading=14, textColor=INK),
    "body": ParagraphStyle("body", fontName=R, fontSize=10, leading=14.5, textColor=INK, alignment=TA_LEFT),
    "bullet": ParagraphStyle("bullet", fontName=R, fontSize=10, leading=14, textColor=INK, leftIndent=11,
                             bulletIndent=0, spaceAfter=2),
    "ai": ParagraphStyle("ai", fontName=R, fontSize=8.5, leading=12, textColor=TEAL),
    "small": ParagraphStyle("small", fontName=R, fontSize=8.5, leading=11.5, textColor=MUTED),
}


def _p(text, style: str = "body") -> Paragraph:
    return Paragraph(escape(str(text or "")).replace("\n", "<br/>"), S[style])


def _answer_words(v) -> str:
    if isinstance(v, list):
        return " · ".join(str(x) for x in v)
    return str(v) if v not in (None, "") else "Not answered"


def _footer(brand: str):
    def draw(canvas, doc):
        canvas.saveState()
        canvas.setFont(R, 8)
        canvas.setFillColor(MUTED)
        canvas.drawString(18 * mm, 10 * mm, f"{brand} · for the coach only · not for sharing")
        canvas.drawRightString(A4[0] - 18 * mm, 10 * mm, f"Page {doc.page}")
        canvas.restoreState()
    return draw


def _doc(buf, title: str) -> SimpleDocTemplate:
    return SimpleDocTemplate(buf, pagesize=A4, title=title, author="", leftMargin=18 * mm, rightMargin=18 * mm,
                             topMargin=16 * mm, bottomMargin=18 * mm)


def _header(kicker: str, title: str, meta: Iterable[str]) -> list:
    out = [_p(kicker, "kicker"), _p(title, "title")]
    m = " · ".join(x for x in meta if x)
    if m:
        out.append(_p(m, "meta"))
    out.append(Spacer(1, 4 * mm))
    return out


def _qa_table(questions: list[dict], highlight: Optional[str] = None) -> Table:
    rows, styles = [], [("VALIGN", (0, 0), (-1, -1), "TOP"), ("LINEBELOW", (0, 0), (-1, -2), 0.5, LINE),
                        ("TOPPADDING", (0, 0), (-1, -1), 5), ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
                        ("LEFTPADDING", (0, 0), (-1, -1), 4), ("RIGHTPADDING", (0, 0), (-1, -1), 4)]
    for i, q in enumerate(questions):
        rows.append([_p(f"{q['n']}. {q['title']}", "q"), _p(_answer_words(q.get("answer")), "a")])
        if highlight and q.get("key") == highlight:
            styles.append(("BACKGROUND", (0, i), (-1, i), COBALT_TINT))
    t = Table(rows, colWidths=[72 * mm, None])
    t.setStyle(TableStyle(styles))
    return t


def questionnaire_pdf(*, brand: str, person: dict, coach_name: Optional[str], q: dict) -> bytes:
    """person {name, phone, email, joined}; q = questionnaire.schemas.for_admin(...)."""
    buf = io.BytesIO()
    status = {"submitted": "Submitted", "in_progress": "Started, not sent", "not_started": "Not started"}[q["status"]]
    story = _header("Event questionnaire", person.get("name") or person.get("phone") or "Attendee",
                    [person.get("phone"), person.get("email"), f"Coach: {coach_name}" if coach_name else "",
                     f"{status}" + (f" on {q['submitted_at'][:10]}" if q.get("submitted_at") else "")])
    if q.get("blocker"):
        story += [_p("What has stopped them so far", "q"), _p(q["blocker"], "a"), Spacer(1, 3 * mm)]
    story.append(_qa_table(q["questions"], highlight="blocker"))
    _doc(buf, f"Questionnaire: {person.get('name') or ''}").build(story, onFirstPage=_footer(brand),
                                                                   onLaterPages=_footer(brand))
    return buf.getvalue()


def _bullets(items: Iterable[str]) -> list:
    return [Paragraph(escape(str(x)), S["bullet"], bulletText="•") for x in items if x]


def xray_pdf(*, brand: str, person: dict, coach_name: Optional[str], made_at: str, report: dict, facts: dict,
             questions: list[dict], activity: list[dict]) -> bytes:
    buf = io.BytesIO()
    story = _header("X-Ray", person.get("name") or person.get("phone") or "Attendee",
                    [person.get("phone"), f"Coach: {coach_name}" if coach_name else "", f"Made {made_at[:10]}"])
    story += [_p(report.get("headline"), "a"), Spacer(1, 2 * mm),
              _p("Written by AI from this person's own answers and activity. Check it before the call.", "ai")]

    def section(title: str, body: list) -> None:
        if body:
            story.append(KeepTogether([_p(title, "h2"), *body[:1]]))
            story.extend(body[1:])

    section("Where they are", [_p(report.get("where_they_are"))])
    section("What they built on the Desk", _bullets(report.get("what_they_built") or []))
    section("What is still missing", _bullets(report.get("still_missing") or []))
    miss = [f"{m.get('item')}: {m.get('why_it_matters')}" if m.get("why_it_matters") else m.get("item")
            for m in report.get("what_they_will_miss") or []]
    section("What they will miss without the program", _bullets(miss))
    b = report.get("their_blocker") or {}
    if b.get("blocker"):
        section("What has stopped them", [_p(b["blocker"], "a"), _p(b.get("answer"))])
    section("Open the call with", [_p(report.get("call_opening"))])
    section("Talking points", _bullets(report.get("talking_points") or []))
    section("Ask for", [_p(report.get("next_step"), "a")])

    # The record the X-Ray was written from, so the coach can check it.
    results = [x for x in facts.get("results_lines") or []]
    if results:
        section("Their results", _bullets(results))
    story += [_p("Their questionnaire", "h2"), _qa_table(questions, highlight="blocker")]
    if activity:
        story.append(_p("Recent activity on the Desk", "h2"))
        rows = [[_p(a["at"][:16].replace("T", " "), "small"), _p(a["text"], "body")] for a in activity[:40]]
        t = Table(rows, colWidths=[32 * mm, None])
        t.setStyle(TableStyle([("VALIGN", (0, 0), (-1, -1), "TOP"), ("LINEBELOW", (0, 0), (-1, -2), 0.4, LINE),
                               ("TOPPADDING", (0, 0), (-1, -1), 3), ("BOTTOMPADDING", (0, 0), (-1, -1), 3)]))
        story.append(t)
    _doc(buf, f"X-Ray: {person.get('name') or ''}").build(story, onFirstPage=_footer(brand), onLaterPages=_footer(brand))
    return buf.getvalue()
