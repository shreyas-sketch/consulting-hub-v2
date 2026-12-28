"""A drawn scene (sent by the app) → PowerPoint or PDF.

PowerPoint: every shape is a native, recolourable shape and every text an editable text box; one slide per visual.
PDF: vector, with the fonts embedded; one page per visual, the size of the visual.
"""
from __future__ import annotations

import io
import math
import re

from pptx import Presentation
from pptx.enum.shapes import MSO_CONNECTOR, MSO_SHAPE
from pptx.enum.text import MSO_ANCHOR, MSO_AUTO_SIZE, PP_ALIGN
from pptx.oxml import parse_xml
from pptx.oxml.ns import nsdecls, qn
from pptx.util import Pt
from reportlab.lib.colors import HexColor
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfgen import canvas as rl_canvas

from .. import deck_layout as dl
from ..deck_render import _e, _geom_xml, _hex, _no_style, _pptx_bg, _rgb
from ..deck_shapes import _place, parse_path, path_item

SLIDE = (960.0, 540.0)                      # points: 13.33 x 7.5 inches
PPTX_FONT = {"sans": "Manrope", "serif": "Newsreader", "hand": "Kalam"}
PDF_FONT = {("sans", 400): "Manrope-Regular", ("sans", 700): "Manrope-Bold", ("serif", 400): "Newsreader-Regular", ("serif", 700): "Newsreader-SemiBold",
            ("hand", 400): "Kalam-Regular", ("hand", 700): "Kalam-Bold"}
ALIGN = {"start": PP_ALIGN.LEFT, "middle": PP_ALIGN.CENTER, "end": PP_ALIGN.RIGHT}


class NoGlyph(ValueError):
    pass


class BadPath(ValueError):
    pass


def _font(font: str, weight: int) -> str:
    name = PDF_FONT[(font, weight)]
    if name not in pdfmetrics.getRegisteredFontNames():
        pdfmetrics.registerFont(TTFont(name, str(dl.FONT_DIR / f"{name}.ttf")))
    return name


def _cmds(it, ox: float, oy: float, k: float) -> dict:
    try:
        cmds = parse_path(it.d)
    except (ValueError, IndexError, ZeroDivisionError, OverflowError):
        raise BadPath("path")
    if not cmds or cmds[0][0] != "M":
        raise BadPath("path")
    return path_item(_place(cmds, ox + it.x * k, oy + it.y * k, it.k * k), fill="#000000" if it.fill else None, sw=it.sw * k)


# ------------------------------------------------------------------ PowerPoint ----
def _xml(s: str):
    """An XML snippet as an element; the namespace goes on its first tag."""
    return parse_xml(re.sub(r"^<([\w:]+)", rf"<\1 {nsdecls('a')}", s))


def _solid(color: str, op: float) -> str:
    a = f'<a:alpha val="{int(op * 100000)}"/>' if op < 1 else ""
    return f'<a:solidFill><a:srgbClr val="{_hex(color)}">{a}</a:srgbClr></a:solidFill>'


def _outline(it, w: float) -> str:
    dash = '<a:prstDash val="dash"/>' if it.dash else ""
    return f'<a:ln w="{int(_e(w))}" cap="{"flat" if it.dash else "rnd"}">{_solid(it.stroke, it.op)}{dash}<a:round/></a:ln>'


def _path_shape(slide, it, ox: float, oy: float, k: float) -> None:
    """One native shape for each path, a straight line as a real line."""
    p = _cmds(it, ox, oy, k)
    d = p["d"]
    if it.fill or len(d) != 2 or d[1][0] != "L":
        _native(slide.shapes, it, p)
        return
    line = slide.shapes.add_connector(MSO_CONNECTOR.STRAIGHT, *(_e(v) for v in (*d[0][1:], *d[1][1:])))
    style = line._element.find(qn("p:style"))
    if style is not None:
        line._element.remove(style)
    line._element.spPr.append(_xml(_outline(it, p["sw"])))


def _strokes(geom: str) -> str:
    """Each stroke of an icon as its own path of the shape: previews and other slide apps leave some out otherwise."""
    head, body, tail = re.fullmatch(r"(.*<a:pathLst>)(.*)(</a:pathLst>.*)", geom, re.S).groups()
    tag, cmds = re.fullmatch(r"(<a:path [^>]*>)(.*)</a:path>", body, re.S).groups()
    return head + "".join(f"{tag}{c}</a:path>" for c in re.split(r"(?=<a:moveTo>)", cmds) if c) + tail


def _native(shapes, it, p: dict) -> None:
    x, y, w, h, geom = _geom_xml(p)
    sp = shapes.add_shape(MSO_SHAPE.RECTANGLE, _e(x), _e(y), _e(w), _e(h))
    _no_style(sp)
    pr = sp._element.spPr
    prst = pr.find(qn("a:prstGeom"))
    prst.addprevious(parse_xml(geom if it.fill else _strokes(geom)))
    pr.remove(prst)
    if not it.fill:
        fill = "<a:noFill/>"
    elif isinstance(it.fill, str):
        fill = _solid(it.fill, it.op)
    else:
        alpha = f'<a:alpha val="{int(it.op * 100000)}"/>' if it.op < 1 else ""
        stops = "".join(f'<a:gs pos="{pos}"><a:srgbClr val="{_hex(c)}">{alpha}</a:srgbClr></a:gs>' for pos, c in ((0, it.fill.from_), (100000, it.fill.to)))
        fill = f'<a:gradFill rotWithShape="1"><a:gsLst>{stops}</a:gsLst><a:lin ang="{int((it.fill.angle % 360) * 60000)}" scaled="0"/></a:gradFill>'
    pr.append(_xml(fill))
    pr.append(_xml(_outline(it, p["sw"]) if it.stroke and it.sw else "<a:ln><a:noFill/></a:ln>"))


def _text_shape(slide, it, ox: float, oy: float, k: float) -> None:
    # Room to spare on the open side(s): a viewer without this font, or that ignores "don't wrap", still keeps the lines
    pad = it.size * 0.6 + it.w * 0.12
    w = it.w + pad * (2 if it.anchor == "middle" else 1)
    x = it.x - w / 2 if it.anchor == "middle" else it.x - w if it.anchor == "end" else it.x
    top = it.y - it.size * 0.98
    tb = slide.shapes.add_textbox(_e(ox + x * k), _e(oy + top * k), _e(w * k), _e(len(it.lines) * it.lh * k))
    tf = tb.text_frame
    tf.word_wrap = False                                 # lines break where the app broke them, whatever font is installed
    tf.auto_size = MSO_AUTO_SIZE.NONE
    tf.margin_top = tf.margin_bottom = tf.margin_left = tf.margin_right = 0
    tf.vertical_anchor = MSO_ANCHOR.TOP
    p = tf.paragraphs[0]
    p.alignment = ALIGN[it.anchor]
    p.line_spacing = Pt(round(it.lh * k, 2))
    for i, line in enumerate(it.lines):
        if i:
            p.add_line_break()
        r = p.add_run()
        r.text = "".join(c for c in line if c >= " ")
        f = r.font
        f.name, f.size, f.bold = PPTX_FONT[it.font], Pt(round(it.size * k, 1)), it.weight == 700
        f.color.rgb = _rgb(it.fill)


def to_pptx(scenes: list, title: str, author: str) -> bytes:
    prs = Presentation()
    W, H = SLIDE
    prs.slide_width, prs.slide_height = _e(W), _e(H)
    for sc in scenes:
        slide = prs.slides.add_slide(prs.slide_layouts[6])
        if sc.bg:
            _pptx_bg(slide, {"color": sc.bg})
        k = min(W / sc.w, H / sc.h)
        ox, oy = (W - sc.w * k) / 2, (H - sc.h * k) / 2
        for it in sc.items:
            (_path_shape if it.t == "path" else _text_shape)(slide, it, ox, oy, k)
    cp = prs.core_properties
    cp.title, cp.author, cp.last_modified_by = title, author, author
    cp.subject = cp.keywords = cp.comments = cp.category = ""
    buf = io.BytesIO()
    prs.save(buf)
    return buf.getvalue()


# ------------------------------------------------------------------ PDF ----
def _pdf_path(c, it, H: float, k: float) -> None:
    item = _cmds(it, 0, 0, k)

    def trace():
        p = c.beginPath()
        for cmd in item["d"]:
            if cmd[0] == "M":
                p.moveTo(cmd[1], H - cmd[2])
            elif cmd[0] == "L":
                p.lineTo(cmd[1], H - cmd[2])
            elif cmd[0] == "C":
                p.curveTo(cmd[1], H - cmd[2], cmd[3], H - cmd[4], cmd[5], H - cmd[6])
            else:
                p.close()
        return p
    c.saveState()
    c.setFillAlpha(it.op)
    c.setStrokeAlpha(it.op)
    if it.fill and not isinstance(it.fill, str):
        x0, y0, x1, y1 = item["bbox"]
        a = math.radians(it.fill.angle)
        c.saveState()
        c.clipPath(trace(), stroke=0, fill=0)
        c.linearGradient(x0, H - y0, x0 + (x1 - x0) * math.cos(a), H - (y0 + (y1 - y0) * math.sin(a)), [HexColor(it.fill.from_), HexColor(it.fill.to)], extend=True)
        c.restoreState()
    elif it.fill:
        c.setFillColor(HexColor(it.fill), alpha=it.op)
        c.drawPath(trace(), stroke=0, fill=1)
    if it.stroke and it.sw:
        c.setStrokeColor(HexColor(it.stroke), alpha=it.op)
        c.setLineWidth(it.sw * k)
        c.setLineJoin(1)
        c.setLineCap(0 if it.dash else 1)
        if it.dash:
            c.setDash([it.sw * k * 3, it.sw * k * 3])
        c.drawPath(trace(), stroke=1, fill=0)
    c.restoreState()


def _pdf_text(c, it, H: float, k: float) -> None:
    name = _font(it.font, it.weight)
    glyphs = pdfmetrics.getFont(name).face.charToGlyph
    c.setFillColor(HexColor(it.fill))
    c.setFont(name, it.size * k)
    draw = {"start": c.drawString, "middle": c.drawCentredString, "end": c.drawRightString}[it.anchor]
    for i, line in enumerate(it.lines):
        if any(ord(ch) not in glyphs for ch in line):
            raise NoGlyph(line)
        draw(it.x * k, H - (it.y + i * it.lh) * k, line)


def to_pdf(scenes: list, title: str, author: str) -> bytes:
    k = 0.75                                              # 96 px = 72 pt
    buf = io.BytesIO()
    c = rl_canvas.Canvas(buf, pageCompression=1)
    c.setTitle(title)
    c.setAuthor(author)
    c.setCreator("Consultant's Desk")
    c.setProducer("Consultant's Desk")
    for sc in scenes:
        W, H = sc.w * k, sc.h * k
        c.setPageSize((W, H))
        if sc.bg:
            c.setFillColor(HexColor(sc.bg))
            c.rect(0, 0, W, H, stroke=0, fill=1)
        for it in sc.items:
            (_pdf_path if it.t == "path" else _pdf_text)(c, it, H, k)
        c.showPage()
    c.save()
    return buf.getvalue()
