"""Presentation Builder engine: vector shapes for slide visuals: icons, rings, arcs and diagram outlines.

Every visual is a "path" item: {"t": "path", "d": [["M", x, y], ["L", x, y], ["C", x1, y1, x2, y2, x, y], ["Z"]],
"fill", "stroke", "sw", "cap"} in slide points (960 x 540). Only absolute M / L / C / Z are emitted, so the three
renderers (PowerPoint custom geometry, PDF paths, SVG in the app) draw exactly the same outline.

Icons: 64 line icons from Lucide (ISC licence, assets/deck_icons.LICENSE), the same set the app uses, read from
assets/deck_icons.json (made from lucide-react's icon nodes). They are drawn as strokes on a 24-unit grid, scaled to
the size asked for. ICONS lists the names the AI may use; pick_icon() chooses one from a phrase when the AI gave none.
"""
from __future__ import annotations

import json
import math
import re
from functools import lru_cache
from pathlib import Path
from typing import Optional

ICON_FILE = Path(__file__).resolve().parent.parent / "assets" / "deck_icons.json"


def _r(v: float) -> float:
    return round(float(v), 2)


# ------------------------------------------------------------------ SVG path → absolute M / L / C / Z ----
_TOK = re.compile(r"[MmLlHhVvCcSsQqTtAaZz]|[-+]?(?:\d*\.\d+|\d+\.?)(?:[eE][-+]?\d+)?")


def _arc_to_cubic(x1, y1, rx, ry, phi, large, sweep, x2, y2) -> list:
    """SVG elliptical arc (endpoint form) as cubic Béziers: [[cx1, cy1, cx2, cy2, x, y], ...]."""
    if rx == 0 or ry == 0 or (x1 == x2 and y1 == y2):
        return [[x1, y1, x2, y2, x2, y2]]
    rx, ry = abs(rx), abs(ry)
    cp, sp = math.cos(math.radians(phi)), math.sin(math.radians(phi))
    dx, dy = (x1 - x2) / 2, (y1 - y2) / 2
    x1p, y1p = cp * dx + sp * dy, -sp * dx + cp * dy
    lam = (x1p / rx) ** 2 + (y1p / ry) ** 2
    if lam > 1:
        rx, ry = rx * math.sqrt(lam), ry * math.sqrt(lam)
    num = rx * rx * ry * ry - rx * rx * y1p * y1p - ry * ry * x1p * x1p
    den = rx * rx * y1p * y1p + ry * ry * x1p * x1p
    co = math.sqrt(max(0.0, num / den)) if den else 0.0
    if large == sweep:
        co = -co
    cxp, cyp = co * rx * y1p / ry, -co * ry * x1p / rx
    cx, cy = cp * cxp - sp * cyp + (x1 + x2) / 2, sp * cxp + cp * cyp + (y1 + y2) / 2

    def ang(ux, uy, vx, vy):
        a = math.atan2(ux * vy - uy * vx, ux * vx + uy * vy)
        return a

    t1 = ang(1, 0, (x1p - cxp) / rx, (y1p - cyp) / ry)
    dt = ang((x1p - cxp) / rx, (y1p - cyp) / ry, (-x1p - cxp) / rx, (-y1p - cyp) / ry)
    if not sweep and dt > 0:
        dt -= 2 * math.pi
    elif sweep and dt < 0:
        dt += 2 * math.pi
    n = max(1, int(math.ceil(abs(dt) / (math.pi / 2) - 1e-9)))
    step = dt / n
    k = 4 / 3 * math.tan(step / 4)
    out = []
    for i in range(n):
        a1, a2 = t1 + i * step, t1 + (i + 1) * step
        e1x, e1y = math.cos(a1), math.sin(a1)
        e2x, e2y = math.cos(a2), math.sin(a2)
        p = [(e1x - k * e1y, e1y + k * e1x), (e2x + k * e2y, e2y - k * e2x), (e2x, e2y)]
        out.append([v for px, py in p for v in (cx + rx * px * cp - ry * py * sp, cy + rx * px * sp + ry * py * cp)])
    return out


def parse_path(d: str) -> list:
    """An SVG path string as absolute commands [["M", x, y] | ["L", x, y] | ["C", ...6] | ["Z"]]."""
    toks = _TOK.findall(d)
    out: list = []
    i, cmd = 0, ""
    x = y = sx = sy = 0.0
    lc = lq = None                    # last cubic / quadratic control point, for S and T

    def num():
        nonlocal i
        v = float(toks[i])
        i += 1
        return v

    while i < len(toks):
        if re.match(r"[A-Za-z]", toks[i]):
            cmd = toks[i]
            i += 1
            if cmd in "Zz":
                out.append(["Z"])
                x, y = sx, sy
                lc = lq = None
                continue
        rel = cmd.islower()
        c = cmd.upper()
        ox, oy = (x, y) if rel else (0.0, 0.0)
        if c == "M":
            x, y = ox + num(), oy + num()
            sx, sy = x, y
            out.append(["M", x, y])
            cmd = "l" if rel else "L"          # further pairs are line-tos
            lc = lq = None
        elif c == "L":
            x, y = ox + num(), oy + num()
            out.append(["L", x, y])
            lc = lq = None
        elif c == "H":
            x = (x if rel else 0.0) + num()
            out.append(["L", x, y])
            lc = lq = None
        elif c == "V":
            y = (y if rel else 0.0) + num()
            out.append(["L", x, y])
            lc = lq = None
        elif c == "C":
            x1, y1, x2, y2, ex, ey = ox + num(), oy + num(), ox + num(), oy + num(), ox + num(), oy + num()
            out.append(["C", x1, y1, x2, y2, ex, ey])
            lc, lq, x, y = (x2, y2), None, ex, ey
        elif c == "S":
            x1, y1 = (2 * x - lc[0], 2 * y - lc[1]) if lc else (x, y)
            x2, y2, ex, ey = ox + num(), oy + num(), ox + num(), oy + num()
            out.append(["C", x1, y1, x2, y2, ex, ey])
            lc, lq, x, y = (x2, y2), None, ex, ey
        elif c in "QT":
            if c == "Q":
                qx, qy = ox + num(), oy + num()
            else:
                qx, qy = (2 * x - lq[0], 2 * y - lq[1]) if lq else (x, y)
            ex, ey = ox + num(), oy + num()
            out.append(["C", x + 2 / 3 * (qx - x), y + 2 / 3 * (qy - y), ex + 2 / 3 * (qx - ex), ey + 2 / 3 * (qy - ey), ex, ey])
            lq, lc, x, y = (qx, qy), None, ex, ey
        elif c == "A":
            rx, ry, phi, large, sweep = num(), num(), num(), num(), num()
            ex, ey = ox + num(), oy + num()
            for seg in _arc_to_cubic(x, y, rx, ry, phi, int(large), int(sweep), ex, ey):
                out.append(["C", *seg])
            x, y = ex, ey
            lc = lq = None
        else:
            i += 1
    return out


def _ellipse(cx, cy, rx, ry) -> list:
    k = 0.5522847498
    return [["M", cx + rx, cy], ["C", cx + rx, cy + k * ry, cx + k * rx, cy + ry, cx, cy + ry],
            ["C", cx - k * rx, cy + ry, cx - rx, cy + k * ry, cx - rx, cy], ["C", cx - rx, cy - k * ry, cx - k * rx, cy - ry, cx, cy - ry],
            ["C", cx + k * rx, cy - ry, cx + rx, cy - k * ry, cx + rx, cy], ["Z"]]


def _element(tag: str, a: dict) -> list:
    f = lambda k, d=0.0: float(a.get(k, d))  # noqa: E731
    if tag == "path":
        return parse_path(a["d"])
    if tag == "circle":
        return _ellipse(f("cx"), f("cy"), f("r"), f("r"))
    if tag == "ellipse":
        return _ellipse(f("cx"), f("cy"), f("rx"), f("ry"))
    if tag == "line":
        return [["M", f("x1"), f("y1")], ["L", f("x2"), f("y2")]]
    if tag == "polyline":
        pts = [float(v) for v in re.findall(r"[-+]?\d*\.?\d+", a["points"])]
        return [["M", pts[0], pts[1]]] + [["L", pts[i], pts[i + 1]] for i in range(2, len(pts) - 1, 2)]
    if tag == "rect":
        x, y, w, h = f("x"), f("y"), f("width"), f("height")
        r = min(f("rx", a.get("ry", 0)), w / 2, h / 2)
        if not r:
            return [["M", x, y], ["L", x + w, y], ["L", x + w, y + h], ["L", x, y + h], ["Z"]]
        return parse_path(f"M{x + r} {y}H{x + w - r}A{r} {r} 0 0 1 {x + w} {y + r}V{y + h - r}A{r} {r} 0 0 1 {x + w - r} {y + h}"
                          f"H{x + r}A{r} {r} 0 0 1 {x} {y + h - r}V{y + r}A{r} {r} 0 0 1 {x + r} {y}Z")
    return []


@lru_cache(maxsize=1)
def _icons() -> dict:
    raw = json.loads(ICON_FILE.read_text(encoding="utf-8"))
    return {name: [c for tag, a in els for c in _element(tag, a)] for name, els in raw.items()}


ICONS: tuple = tuple(sorted(json.loads(ICON_FILE.read_text(encoding="utf-8"))))


def _place(cmds: list, x: float, y: float, scale: float) -> list:
    out = []
    for c in cmds:
        if c[0] == "Z":
            out.append(["Z"])
        else:
            pts = c[1:]
            out.append([c[0], *[_r(x + v * scale) if i % 2 == 0 else _r(y + v * scale) for i, v in enumerate(pts)]])
    return out


def path_item(d: list, *, fill: Optional[str] = None, stroke: Optional[str] = None, sw: float = 0.0,
              cap: str = "flat") -> dict:
    xs = [v for c in d if c[0] != "Z" for v in c[1::2]]
    ys = [v for c in d if c[0] != "Z" for v in c[2::2]]
    return {"t": "path", "d": [[c[0], *[_r(v) for v in c[1:]]] for c in d], "fill": fill, "stroke": stroke, "sw": _r(sw),
            "cap": cap, "bbox": [_r(min(xs)), _r(min(ys)), _r(max(xs)), _r(max(ys))] if xs else [0, 0, 0, 0]}


def icon(name: str, x: float, y: float, size: float, color: str, weight: float = 2.0) -> Optional[dict]:
    """A line icon in a size x size box at (x, y). The stroke keeps Lucide's proportions (2 units of 24)."""
    cmds = _icons().get(name)
    if not cmds:
        return None
    scale = size / 24.0
    return path_item(_place(cmds, x, y, scale), stroke=color, sw=max(0.9, weight * scale), cap="round")


# ------------------------------------------------------------------ circles, rings and wedges ----
def arc_points(cx, cy, r, a0, a1) -> list:
    """Cubic segments along a circle from angle a0 to a1 (degrees, 0 = 12 o'clock, clockwise when a1 > a0). Built
    straight from the angles (at most 90 degrees a segment), so a near-full circle is as exact as a short arc."""
    span = a1 - a0
    n = max(1, int(math.ceil(abs(span) / 90.0 - 1e-9)))
    step = math.radians(span / n)
    k = 4 / 3 * math.tan(step / 4)
    out = []
    for i in range(n):
        t1 = math.radians(a0 + span * i / n - 90)
        t2 = t1 + step
        c1, s1, c2, s2 = math.cos(t1), math.sin(t1), math.cos(t2), math.sin(t2)
        out.append([cx + r * (c1 - k * s1), cy + r * (s1 + k * c1), cx + r * (c2 + k * s2), cy + r * (s2 - k * c2),
                    cx + r * c2, cy + r * s2])
    return out


def _pt(cx, cy, r, a):
    t = math.radians(a - 90)
    return cx + r * math.cos(t), cy + r * math.sin(t)


def wedge(cx, cy, r_out, r_in, a0, a1) -> list:
    """A ring segment (donut slice) from a0 to a1 degrees, as a closed path. r_in = 0 gives a pie slice."""
    a1 = min(a1, a0 + 359.99)
    d = [["M", *_pt(cx, cy, r_out, a0)]] + [["C", *s] for s in arc_points(cx, cy, r_out, a0, a1)]
    if r_in > 0:
        d.append(["L", *_pt(cx, cy, r_in, a1)])
        d += [["C", *s] for s in arc_points(cx, cy, r_in, a1, a0)]
    else:
        d.append(["L", cx, cy])
    return d + [["Z"]]


def arc_line(cx, cy, r, a0, a1) -> list:
    """An open arc (for cycle diagrams), as a stroke path."""
    return [["M", *_pt(cx, cy, r, a0)]] + [["C", *s] for s in arc_points(cx, cy, r, a0, a1)]


def polygon(pts: list) -> list:
    return [["M", *pts[0]]] + [["L", *p] for p in pts[1:]] + [["Z"]]


# ------------------------------------------------------------------ choosing an icon from words ----
# (icon, words that suggest it). The first icon whose words appear in the phrase wins; the order puts specific
# ideas before general ones.
_KEYWORDS: list[tuple[str, tuple[str, ...]]] = [
    ("indian-rupee", ("₹", "rupee", "lakh", "crore", "fee", "price", "pricing", "revenue", "sales", "margin", "profit", "cost")),
    ("piggy-bank", ("saving", "save ", "cash", "working capital", "budget")),
    ("percent", ("%", "percent", "rate", "share")),
    ("trending-down", ("cut", "reduce", "lower", "drop", "fall", "decline", "loss", "leak")),
    ("trending-up", ("grow", "growth", "increase", "raise", "rise", "scale", "double", "more ")),
    ("target", ("goal", "target", "objective", "aim", "focus", "niche")),
    ("users", ("team", "people", "staff", "hire", "hiring", "talent", "customers", "clients", "employees")),
    ("handshake", ("partner", "deal", "agree", "relationship", "trust", "contract")),
    ("message-square", ("conversation", "talk", "feedback", "listen", "question", "ask", "call")),
    ("calendar", ("week", "month", "day", "date", "schedule", "quarter", "year", "90 days", "deadline")),
    ("clock", ("time", "hour", "slow", "fast", "delay", "speed", "late")),
    ("triangle-alert", ("risk", "problem", "issue", "challenge", "threat", "warning", "fail")),
    ("shield-check", ("safe", "secure", "compliance", "protect", "control", "quality")),
    ("lightbulb", ("idea", "insight", "found", "learn", "why", "understand", "think")),
    ("search", ("research", "review", "diagnos", "analys", "audit", "check", "find")),
    ("chart-column", ("data", "number", "metric", "measure", "track", "kpi", "report", "score")),
    ("gauge", ("performance", "efficien", "capacity", "utilis", "utiliz")),
    ("list-checks", ("plan", "steps", "process", "checklist", "priorit")),
    ("repeat", ("repeat", "weekly", "monthly", "routine", "habit", "cycle", "review")),
    ("rocket", ("launch", "start", "begin", "first", "new ")),
    ("settings", ("system", "operation", "setup", "workflow", "automat")),
    ("wrench", ("fix", "repair", "maintain", "improve")),
    ("truck", ("supply", "logistic", "deliver", "distribut", "transport", "dispatch")),
    ("package", ("stock", "inventory", "product", "order", "warehouse")),
    ("factory", ("factory", "manufactur", "plant", "production")),
    ("store", ("retail", "shop", "store", "outlet")),
    ("heart-pulse", ("health", "patient", "hospital", "clinic", "wellbeing")),
    ("graduation-cap", ("train", "school", "education", "skill", "coach", "learn")),
    ("globe", ("market", "global", "export", "online", "digital", "website")),
    ("smartphone", ("app", "mobile", "phone", "whatsapp")),
    ("award", ("result", "win", "success", "best", "proof", "award")),
    ("building-2", ("company", "business", "office", "firm", "organisation", "organization")),
    ("circle-check", ("done", "ready", "agree", "decide", "yes", "outcome")),
]
_FALLBACK = ("circle-check", "lightbulb", "target", "list-checks", "trending-up", "users")


def pick_icon(text: str, used: Optional[set] = None, i: int = 0) -> str:
    t = " " + (text or "").lower() + " "
    used = used or set()
    for name, words in _KEYWORDS:
        if name not in used and any(w in t for w in words):
            return name
    for k in range(len(_FALLBACK)):
        name = _FALLBACK[(i + k) % len(_FALLBACK)]
        if name not in used:
            return name
    return _FALLBACK[i % len(_FALLBACK)]


def icons_for(texts: list, given: Optional[list] = None) -> list:
    """One icon per text: the AI's choice when it is a known icon, else one picked from the words, no repeats."""
    out, used = [], set()
    for i, t in enumerate(texts):
        g = (given[i] if given and i < len(given) else "") or ""
        name = g if g in ICONS and g not in used else pick_icon(t, used, i)
        used.add(name)
        out.append(name)
    return out
