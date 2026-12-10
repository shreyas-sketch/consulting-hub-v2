"""The Consulting Direction Report PDF: 4 A4 pages drawn to Sample_Consulting_Direction_Report_Rajesh_Menon.pdf.

Black text, grey labels, one gold accent, a light tint for the callouts; Inter (it has the ₹ sign; the sample's
Liberation Sans needs a fallback for it). Page 1 is the cover, drawn at fixed positions; pages 2 to 4 flow:
sections 01 and 02, then 03 and 04, then 05, each page starting a new one. Every text value is escaped.
"""
from __future__ import annotations

from io import BytesIO
from pathlib import Path
from xml.sax.saxutils import escape

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import (
    BaseDocTemplate,
    CondPageBreak,
    Flowable,
    Frame,
    KeepTogether,
    NextPageTemplate,
    PageBreak,
    PageTemplate,
    Paragraph,
    Spacer,
    Table,
    TableStyle,
)

INK, BODY, GREY, RULE = (colors.HexColor(x) for x in ("#111111", "#333333", "#555555", "#cfcfcf"))
GOLD, TINT, LIGHT = colors.HexColor("#A8842C"), colors.HexColor("#F6F3EA"), colors.HexColor("#bbbbbb")
W, H = A4
LEFT, RIGHT, TOP, BOTTOM = 20 * mm, 18.5 * mm, 20 * mm, 22 * mm
CW = W - LEFT - RIGHT

_FONT_DIR = Path(__file__).resolve().parents[2] / "assets" / "fonts"
R, SB, B = "DR-Inter", "DR-Inter-600", "DR-Inter-700"


def _fonts() -> None:
    if R in pdfmetrics.getRegisteredFontNames():
        return
    for name, w in ((R, 400), (SB, 600), (B, 700)):
        pdfmetrics.registerFont(TTFont(name, str(_FONT_DIR / f"Inter-{w}.ttf")))
    pdfmetrics.registerFontFamily(R, normal=R, bold=B, italic=R, boldItalic=B)


def _st(name, font=None, size=10.5, leading=None, color=None, **kw) -> ParagraphStyle:
    return ParagraphStyle(name, fontName=font or R, fontSize=size, leading=leading or size * 1.5, textColor=color or INK, **kw)


def _styles() -> dict:
    return {
        "intro": _st("intro", size=11.5, leading=17.5, color=colors.HexColor("#222222")),
        "sub": _st("sub", size=10, leading=14, color=GREY),
        "kv_k": _st("kv_k", size=9.6, leading=13.5, color=GREY),
        "kv_v": _st("kv_v", font=B, size=10.5, leading=14.5),
        "lead": _st("lead", font=B, size=13.5, leading=19),
        "body": _st("body", size=10.5, leading=16),
        "box_t": _st("box_t", font=B, size=13, leading=17),
        "box_t_gold": _st("box_t_gold", font=B, size=13, leading=17, color=GOLD),
        "box_s": _st("box_s", size=9.6, leading=13.5, color=colors.HexColor("#444444")),
        "small": _st("small", size=9.6, leading=14, color=colors.HexColor("#444444")),
        "bullet": _st("bullet", size=10.5, leading=15.5, leftIndent=4.5 * mm, bulletIndent=0.5 * mm, spaceAfter=1.4 * mm),
        "fee_big": _st("fee_big", font=B, size=25, leading=29),
        "fee_v": _st("fee_v", font=B, size=12.5, leading=16),
        "fee_s": _st("fee_s", size=9.2, leading=13, color=colors.HexColor("#444444")),
        "callout": _st("callout", font=B, size=12.5, leading=18),
        "fine": _st("fine", size=8, leading=11.5, color=GREY),
        "close": _st("close", font=B, size=15, leading=20.5),
        "step_n": _st("step_n", font=B, size=15, leading=17, color=GOLD),
        "step_t": _st("step_t", font=B, size=11, leading=14.5),
        "note": _st("note", size=10.5, leading=16),
        "sig": _st("sig", font=B, size=10.5, leading=15),
        "fact": _st("fact", size=11, leading=15),
        "foot_v": _st("foot_v", size=10, leading=13.5),
        "c_sub": _st("c_sub", size=12.5, leading=18, color=colors.HexColor("#444444")),
        "c_role": _st("c_role", size=12.5, leading=17, color=BODY),
    }


def P(text, style: str) -> Paragraph:
    return Paragraph(text, _styles()[style])


def E(text) -> str:
    return escape(str(text or ""))


class Label(Flowable):
    """Small uppercase letter-spaced label."""

    def __init__(self, text, size=7.6, color=GREY, font=B, space=0.2):
        super().__init__()
        self.text, self.size, self.color, self.font, self.space = text.upper(), size, color, font, space

    def wrap(self, aw, ah):
        return aw, self.size * 1.6

    def draw(self):
        self.canv.saveState()          # the letter spacing must not leak into what is drawn next
        t = self.canv.beginText()
        t.setTextOrigin(0, self.size * 0.45)
        t.setFont(self.font, self.size)
        t.setCharSpace(self.space * self.size)
        t.setFillColor(self.color)
        t.textOut(self.text)
        self.canv.drawText(t)
        self.canv.restoreState()


class Heading(Flowable):
    """"01  Your starting point": a small gold number and the section title on one baseline."""

    def __init__(self, n: str, title: str):
        super().__init__()
        self.n, self.title = n, title

    def wrap(self, aw, ah):
        return aw, 16 * 1.25

    def draw(self):
        c = self.canv
        c.saveState()
        t = c.beginText()
        t.setTextOrigin(0, 4.5)
        t.setFont(B, 9.5)
        t.setCharSpace(1.9)
        t.setFillColor(GOLD)
        t.textOut(self.n)
        c.drawText(t)
        c.restoreState()
        c.setFont(B, 17)
        c.setFillColor(INK)
        c.drawString(11 * mm, 4.5, self.title)


def _plain(rows, widths, style=None) -> Table:
    t = Table(rows, colWidths=widths, hAlign="LEFT")
    t.setStyle(TableStyle([("VALIGN", (0, 0), (-1, -1), "TOP"), ("LEFTPADDING", (0, 0), (-1, -1), 0),
                           ("RIGHTPADDING", (0, 0), (-1, -1), 0), ("TOPPADDING", (0, 0), (-1, -1), 0),
                           ("BOTTOMPADDING", (0, 0), (-1, -1), 0)] + (style or [])))
    return t


def section(n: str, title: str, sub: str) -> list:
    return [Heading(n, title), Spacer(1, 1.2 * mm), P(E(sub), "sub"), Spacer(1, 4.5 * mm)]


def bullets(items) -> list:
    return [Paragraph(E(x), _styles()["bullet"], bulletText="•") for x in items]


def two_lists(left_head, left, right_head, right) -> Table:
    half = (CW - 10 * mm) / 2
    col = lambda head, items: [Label(head, color=GOLD), Spacer(1, 1.6 * mm), *bullets(items)]  # noqa: E731
    return _plain([[col(left_head, left), "", col(right_head, right)]], [half, 10 * mm, half])


def _intro(text) -> Table:
    return _plain([[P(E(text), "intro")]], [CW], [("LINEBEFORE", (0, 0), (0, 0), 3.4, GOLD), ("LEFTPADDING", (0, 0), (0, 0), 6 * mm),
                                                   ("TOPPADDING", (0, 0), (0, 0), 0.5 * mm), ("BOTTOMPADDING", (0, 0), (0, 0), 1 * mm)])


def kv(rows) -> Table:
    data = [[P(E(k), "kv_k"), P(E(v), "kv_v")] for k, v in rows]
    return _plain(data, [59 * mm, CW - 59 * mm], [
        ("LINEABOVE", (0, 0), (-1, 0), 0.8, INK), ("LINEBELOW", (0, 0), (-1, -1), 0.5, RULE),
        ("TOPPADDING", (0, 0), (-1, -1), 2.9 * mm), ("BOTTOMPADDING", (0, 0), (-1, -1), 2.9 * mm)])


def _area_boxes(d: dict) -> Table:
    bw = (CW - 10 * mm) / 2
    left = [Label("YOUR AREA  |  TODAY", color=GOLD), Spacer(1, 2 * mm), P(E(d["w"]["area_short"]), "box_t"),
            Spacer(1, 1 * mm), P("Where your experience is strongest.", "box_s")]
    t, s = d["text"]["niche_box"]
    right = [Label("YOUR NICHE  |  AT THE EVENT", color=GOLD), Spacer(1, 2 * mm), P(E(t), "box_t_gold"),
             Spacer(1, 1 * mm), P(E(s), "box_s")]
    arrow = P('<font color="#A8842C" size="14">→</font>', "body")
    tbl = Table([[left, arrow, right]], colWidths=[bw, 10 * mm, bw], hAlign="LEFT")
    tbl.setStyle(TableStyle([
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"), ("VALIGN", (0, 0), (0, 0), "TOP"), ("VALIGN", (2, 0), (2, 0), "TOP"),
        ("BOX", (0, 0), (0, 0), 0.8, INK), ("BOX", (2, 0), (2, 0), 0.6, GOLD, None, (2, 2)),
        ("LEFTPADDING", (0, 0), (0, 0), 6 * mm), ("LEFTPADDING", (2, 0), (2, 0), 6 * mm),
        ("RIGHTPADDING", (0, 0), (0, 0), 6 * mm), ("RIGHTPADDING", (2, 0), (2, 0), 6 * mm),
        ("TOPPADDING", (0, 0), (0, 0), 5 * mm), ("TOPPADDING", (2, 0), (2, 0), 5 * mm),
        ("BOTTOMPADDING", (0, 0), (0, 0), 5 * mm), ("BOTTOMPADDING", (2, 0), (2, 0), 5 * mm),
        ("LEFTPADDING", (1, 0), (1, 0), 3 * mm), ("RIGHTPADDING", (1, 0), (1, 0), 0)]))
    return tbl


def _fees(d: dict) -> list:
    big = _plain([[[P(E(d["fee_main"]), "fee_big"), Spacer(1, 1 * mm), P("a month, per client engagement", "small")],
                   P(E(d["text"]["fee_why"]), "small")]], [CW * 0.52, CW * 0.48], [
        ("BOX", (0, 0), (-1, -1), 0.8, INK), ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("LEFTPADDING", (0, 0), (0, 0), 6 * mm), ("LEFTPADDING", (1, 0), (1, 0), 6 * mm),
        ("RIGHTPADDING", (1, 0), (1, 0), 9 * mm), ("TOPPADDING", (0, 0), (-1, -1), 6 * mm),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 6 * mm), ("LINEBEFORE", (1, 0), (1, 0), 0.5, RULE)])
    cw = (CW - 2 * 6 * mm) / 3
    cells = [[Label(lbl), Spacer(1, 1.2 * mm), P(E(v), "fee_v"), Spacer(1, 1 * mm), P(E(s), "fee_s")] for lbl, v, s in d["fee_rows"]]
    rows = _plain([[cells[0], "", cells[1], "", cells[2]]], [cw, 6 * mm, cw, 6 * mm, cw], [
        ("LINEABOVE", (0, 0), (0, 0), 0.8, INK), ("LINEABOVE", (2, 0), (2, 0), 0.8, INK), ("LINEABOVE", (4, 0), (4, 0), 0.8, INK),
        ("TOPPADDING", (0, 0), (-1, -1), 3 * mm)])
    out = [big, Spacer(1, 5 * mm), rows]
    if d["clients_line"]:
        out += [Spacer(1, 5 * mm), _plain([[P(E(d["clients_line"]), "callout")]], [CW], [
            ("BACKGROUND", (0, 0), (-1, -1), TINT), ("LEFTPADDING", (0, 0), (-1, -1), 6 * mm),
            ("RIGHTPADDING", (0, 0), (-1, -1), 6 * mm), ("TOPPADDING", (0, 0), (-1, -1), 4.5 * mm),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 4.5 * mm)])]
    return out + [Spacer(1, 3.5 * mm), P(E(d["text"]["fee_disclaimer"]), "fine")]


def _steps(steps) -> Table:
    rows = [[P(f"{i:02d}", "step_n"), [P(E(t), "step_t"), Spacer(1, 1 * mm), P(E(s), "small")]] for i, (t, s) in enumerate(steps, 1)]
    return _plain(rows, [16 * mm, CW - 16 * mm], [
        ("LINEABOVE", (0, 0), (-1, 0), 0.8, INK), ("LINEBELOW", (0, 0), (-1, -1), 0.5, RULE),
        ("TOPPADDING", (0, 0), (-1, -1), 4 * mm), ("BOTTOMPADDING", (0, 0), (-1, -1), 3.8 * mm)])


def _note(d: dict) -> Table:
    sig = f"{d['coach_name']}, your coach" if d["coach_name"] else "Your coach"
    body = [Label("A NOTE FROM YOUR COACH", color=GOLD), Spacer(1, 1.8 * mm),
            *[P(E(x), "note") for x in d["note"].split("\n") if x.strip()], Spacer(1, 2.6 * mm), P(E(sig), "sig")]
    return _plain([[body]], [CW], [("BACKGROUND", (0, 0), (-1, -1), TINT), ("LEFTPADDING", (0, 0), (-1, -1), 6 * mm),
                                   ("RIGHTPADDING", (0, 0), (-1, -1), 6 * mm), ("TOPPADDING", (0, 0), (-1, -1), 5 * mm),
                                   ("BOTTOMPADDING", (0, 0), (-1, -1), 5 * mm)])


# --------------------------------------------------------------------------------------------------- cover ----
def _draw(c, flow, x, y_top, width):
    """Draws a flowable with its top at y_top (from the page's top edge); returns its height."""
    _, h = flow.wrapOn(c, width, H)
    flow.drawOn(c, x, H - y_top - h)
    return h


def _cover(c, d: dict) -> None:
    c.saveState()
    c.setFillColor(GOLD)
    c.rect(0, 0, 6 * mm, H, stroke=0, fill=1)
    x, right = 24 * mm, W - 22 * mm
    width = right - x
    c.saveState()
    t = c.beginText()
    t.setTextOrigin(x, H - 29 * mm)
    t.setFont(B, 9)
    t.setCharSpace(2.9)
    t.setFillColor(INK)
    t.textOut(d["text"]["brand"])
    t.setFont(R, 9)
    t.setCharSpace(1.1)
    t.setFillColor(GREY)
    t.textOut("   " + d["text"]["event_name"])
    c.drawText(t)
    c.restoreState()
    _draw(c, Label(d["text"]["cover_kicker"], size=9, color=GOLD, space=0.3), x, 77 * mm, width)
    c.setFillColor(INK)
    c.setFont(B, 40)
    words = d["text"]["cover_title"].split(" ")
    c.drawString(x, H - 100 * mm, words[0])
    c.drawString(x, H - 114.5 * mm, " ".join(words[1:]))
    _draw(c, P(E(d["text"]["cover_sub"]), "c_sub"), x, 121 * mm, 120 * mm)
    c.setFillColor(GOLD)
    c.rect(x, H - 149.2 * mm, 22 * mm, 1.2 * mm, stroke=0, fill=1)
    _draw(c, Label("PREPARED FOR", size=9, space=0.24), x, 160.5 * mm, width)
    c.setFillColor(INK)
    c.setFont(B, 25)
    c.drawString(x, H - 176 * mm, d["full_name"])
    if d["w"]["role_line"]:
        _draw(c, P(E(d["w"]["role_line"]), "c_role"), x, 179.5 * mm, width)
    c.setStrokeColor(INK)
    c.setLineWidth(0.6)
    c.line(x, H - 198.5 * mm, right, H - 198.5 * mm)
    col = (width - 2 * 8 * mm) / 3
    facts = [("EXPERIENCE", d["facts"]["experience_text"]), ("TODAY", d["facts"]["situation_text"])]
    if d["w"]["known_for_clean"]:
        facts.append(("KNOWN FOR", d["w"]["known_for_clean"]))
    for i, (k, v) in enumerate(facts):
        cx = x + i * (col + 8 * mm)
        _draw(c, Label(k, space=0.2), cx, 203.5 * mm, col)
        _draw(c, P(E(v), "fact"), cx, 209 * mm, col)
    c.setStrokeColor(LIGHT)
    c.line(x, H - 260 * mm, right, H - 260 * mm)
    for i, (k, v) in enumerate((("YOUR COACH", d["coach_name"] or "To be assigned"), ("EVENT DAY", d["event_date"]),
                                ("PREPARED ON", d["prepared_on"]))):
        cx = x + i * (col + 8 * mm)
        _draw(c, Label(k, space=0.2), cx, 264.5 * mm, col)
        _draw(c, P(E(v), "foot_v"), cx, 269.5 * mm, col)
    c.restoreState()


# ---------------------------------------------------------------------------------------------- the pages ----
def story(d: dict) -> list:
    w, T = d["w"], d["text"]
    out: list = [NextPageTemplate("body"), PageBreak(), _intro(T["intro"]), Spacer(1, 9 * mm)]
    out += [*section("01", *T["s1"]), kv(d["starting"]), Spacer(1, 11 * mm)]
    out += [*section("02", *T["s2"]), P(E(w["area_line"]), "lead"), Spacer(1, 3.5 * mm),
            P(E(f"{w['area_why']} {T['area_after']}"), "body"), Spacer(1, 4.5 * mm), _area_boxes(d), Spacer(1, 4.5 * mm),
            P(E(T["niche_note"]), "small"), PageBreak()]
    out += [*section("03", *T["s3"]), P(E(d["client_line"]), "lead"), Spacer(1, 5 * mm),
            two_lists("THE KIND OF COMPANIES", w["companies"], "WHAT THEY PAY A CONSULTANT FOR", w["pay_for"]),
            Spacer(1, 3 * mm), _plain([[P(f"<b>Who hires you:</b> {E(w['who_hires'])}", "body")]], [CW], [
                ("LINEABOVE", (0, 0), (-1, -1), 0.5, RULE), ("TOPPADDING", (0, 0), (-1, -1), 3.5 * mm)]),
            Spacer(1, 10 * mm), CondPageBreak(60 * mm)]
    out += [*section("04", T["s4"][0], d["fee_sub"]), KeepTogether(_fees(d)), PageBreak()]
    out += [*section("05", T["s5"], d["event_when"]), P(E(T["s5_close"]), "close"), Spacer(1, 6 * mm), _steps(d["steps"]),
            Spacer(1, 9 * mm), two_lists("WHAT TO KEEP READY", d["ready"], "BEFORE THE EVENT", T["before"]),
            Spacer(1, 8 * mm), KeepTogether(_note(d))]
    return out


def _build(d: dict) -> tuple[bytes, int]:
    _fonts()
    buf = BytesIO()

    def body(c, doc):
        c.saveState()
        c.setFont(R, 7.5)
        c.setFillColor(GREY)
        c.drawString(LEFT, 9.5 * mm, f"Consulting Direction Report | {d['full_name']}")
        c.drawRightString(W - RIGHT, 9.5 * mm, str(doc.page))
        c.restoreState()

    doc = BaseDocTemplate(buf, pagesize=A4, title=f"Consulting Direction Report: {d['full_name']}",
                          author=d["coach_name"], subject=f"Prepared for {d['full_name']}", creator=d["text"]["brand_app"])
    doc.addPageTemplates([
        PageTemplate("cover", [Frame(0, 0, W, H, id="c")], onPage=lambda c, _doc: _cover(c, d)),
        PageTemplate("body", [Frame(LEFT, BOTTOM, CW, H - TOP - BOTTOM, id="b", leftPadding=0, rightPadding=0,
                                    topPadding=0, bottomPadding=0)], onPage=body)])
    doc.build([Spacer(1, 1), *story(d)])
    data = buf.getvalue()
    return data, doc.page


def render(d: dict) -> tuple[bytes, int]:
    """(PDF bytes, pages). 4 pages; more only when the text runs long, and the coach is told."""
    return _build(d)
