"""What a visual may contain. `clean_idea` checks an AI idea against the member's text (numbers must come from it);
`clean_visual` checks what the app saves. Both keep known fields only and cut every text to length.

    shape    families                                                                    data (all have title, note)
    items    list steps growth cycle levels funnel causes outcomes numbers bridge        items [{label, detail, icon, value}], centre, before, after
    sides    compare iceberg overlap                                                     sides [{label, icon, points [{label, detail}]}], centre
    map      map                                                                         centre, branches [{label, icon, leaves [{label}]}]
    matrix   matrix                                                                      x_axis, y_axis {label, low, high}, items (exactly 4)
    flow     flow                                                                        nodes [{id, label, type}], edges [{from, to, label}]
    chart    chart                                                                       unit, labels, series [{name, values}]
"""
from __future__ import annotations

import json
import math
import re
from pathlib import Path
from typing import Any, Optional

from ..common import as_dict, as_list, strip_links, strip_providers, text
from ..visuals import numbers_in

ICONS = json.loads((Path(__file__).resolve().parents[2] / "assets" / "visual_icons.json").read_text())
ICON_SET = frozenset(ICONS)

ITEMS_MIN = {"list": 2, "steps": 3, "growth": 3, "cycle": 3, "levels": 3, "funnel": 3, "causes": 2, "outcomes": 2, "numbers": 2, "bridge": 2}
SHAPE_OF = {**{f: "items" for f in ITEMS_MIN}, "compare": "sides", "iceberg": "sides", "overlap": "sides", "map": "map",
            "matrix": "matrix", "flow": "flow", "chart": "chart"}
NODE_TYPES = ("start", "step", "decision", "end")
HEX = re.compile(r"#[0-9a-fA-F]{6}")
KEY = re.compile(r"[a-z0-9_-]{1,24}")
EL = re.compile(r"[a-z0-9_.]{1,60}")
MAX_ITEMS = 8


class SpecError(ValueError):
    pass


_WORDS = {w: n for n, w in enumerate("zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen "
                                     "sixteen seventeen eighteen nineteen twenty".split())}
_WORDS.update({w: n for n, w in zip(range(30, 101, 10), "thirty forty fifty sixty seventy eighty ninety hundred".split())})


def given_numbers(source: str) -> set[float]:
    """Every number in the member's text, in figures or in words."""
    out = {round(abs(n), 6) for n in numbers_in(re.sub(r"(?<=\d)(?=[A-Za-z%])", " ", source))}
    return out | {float(_WORDS[w]) for w in re.findall(r"[a-z]+", source.lower()) if w in _WORDS}


class Cleaner:
    """given = numbers the AI may use; None = the member's own edit (any number, and a label may be left blank)."""

    def __init__(self, given: Optional[set[float]] = None):
        self.given = given
        self.ai = given is not None

    def text(self, v: Any, n: int) -> str:
        if isinstance(v, (dict, list)):
            return ""
        s = text(v, n)
        return strip_links(strip_providers(s)).strip() if self.ai else s

    def true(self, s: str, extra: tuple = ()) -> bool:
        """No number in s that the member didn't write."""
        if not self.ai:
            return True
        return all(round(abs(n), 6) in self.given or n in extra for n in numbers_in(re.sub(r"(?<=\d)(?=[A-Za-z%])", " ", s)))

    def need(self, v: Any, n: int, what: str, extra: tuple = ()) -> str:
        s = self.text(v, n)
        if self.ai and not s:
            raise SpecError(f"{what} is empty")
        if not self.true(s, extra):
            raise SpecError(f"{what} has a number the text doesn't")
        return s

    def maybe(self, v: Any, n: int) -> str:
        s = self.text(v, n)
        return s if self.true(s) else ""

    def icon(self, v: Any) -> str:
        s = str(v or "").strip().lower().replace("_", "-").replace(" ", "-")
        return s if s in ICON_SET else "circle-check"

    def rows(self, v: Any, lo: int, hi: int, what: str, key: str = "label") -> list[dict]:
        rows = [r for r in as_list(v) if isinstance(r, dict) and (not self.ai or self.text(r.get(key), 80))][:hi]
        if len(rows) < lo:
            raise SpecError(f"{what}: need at least {lo}")
        return rows

    # ---- one method per shape ----
    def items(self, raw: dict, family: str) -> dict:
        lo = ITEMS_MIN[family] if self.ai else 2
        rows = [{"label": self.need(r.get("label"), 48, "item"), "detail": self.maybe(r.get("detail"), 120), "icon": self.icon(r.get("icon")),
                 "value": self.maybe(r.get("value"), 20)} for r in self.rows(raw.get("items"), lo, MAX_ITEMS, "items")]
        out = {"items": rows, "centre": self.maybe(raw.get("centre"), 48), "before": self.maybe(raw.get("before"), 70), "after": self.maybe(raw.get("after"), 70)}
        if self.ai and family == "bridge" and not (out["before"] and out["after"]):
            raise SpecError("bridge: needs before and after")
        if self.ai and family == "numbers" and not all(r["value"] and re.search(r"\d", r["value"]) for r in rows):
            raise SpecError("numbers: every item needs a number from the text")
        return out

    def sides(self, raw: dict, family: str) -> dict:
        hi = {"iceberg": 2, "overlap": 3}.get(family, 4)
        sides = []
        for s in self.rows(raw.get("sides"), 2, hi, "sides"):
            pts = [{"label": self.need(p.get("label"), 60, "point"), "detail": self.maybe(p.get("detail"), 110)}
                   for p in self.rows(s.get("points"), 0 if family == "overlap" or not self.ai else 1, 6, "points")]
            sides.append({"label": self.need(s.get("label"), 40, "side"), "icon": self.icon(s.get("icon")), "points": pts})
        return {"sides": sides, "centre": self.maybe(raw.get("centre"), 48)}

    def map(self, raw: dict, family: str) -> dict:
        br = [{"label": self.need(b.get("label"), 40, "branch"), "icon": self.icon(b.get("icon")),
               "leaves": [{"label": self.need(x.get("label"), 60, "leaf")} for x in self.rows(
                   [y if isinstance(y, dict) else {"label": y} for y in as_list(b.get("leaves"))], 0, 5, "leaves")]}
              for b in self.rows(raw.get("branches"), 2, MAX_ITEMS, "branches")]
        return {"centre": self.need(raw.get("centre"), 48, "centre"), "branches": br}

    def matrix(self, raw: dict, family: str) -> dict:
        out: dict = {}
        for ax in ("x_axis", "y_axis"):
            a = as_dict(raw.get(ax))
            out[ax] = {"label": self.need(a.get("label"), 24, ax), "low": self.maybe(a.get("low"), 18) or "Low", "high": self.maybe(a.get("high"), 18) or "High"}
        rows = self.rows(raw.get("items"), 4, 4, "quadrants")
        out["items"] = [{"label": self.need(r.get("label"), 40, "quadrant"), "detail": self.maybe(r.get("detail"), 120), "icon": self.icon(r.get("icon"))} for r in rows]
        return out

    def flow(self, raw: dict, family: str) -> dict:
        nodes, seen = [], set()
        for n in self.rows(raw.get("nodes"), 3, 14, "nodes"):
            nid = re.sub(r"[^A-Za-z0-9_-]", "", str(n.get("id") or ""))[:12]
            if not nid or nid in seen:
                raise SpecError("nodes: ids must be unique")
            seen.add(nid)
            nodes.append({"id": nid, "label": self.need(n.get("label"), 60, "node"), "type": n.get("type") if n.get("type") in NODE_TYPES else "step"})
        edges, pairs = [], set()
        for e in as_list(raw.get("edges"))[:40]:
            a, b = (re.sub(r"[^A-Za-z0-9_-]", "", str(as_dict(e).get(k) or ""))[:12] for k in ("from", "to"))
            if a in seen and b in seen and a != b and (a, b) not in pairs:
                pairs.add((a, b))
                edges.append({"from": a, "to": b, "label": self.maybe(e.get("label"), 24)})
        if self.ai and {x for p in pairs for x in p} != seen:
            raise SpecError("flow: a step isn't joined to the rest")
        return {"nodes": nodes, "edges": edges}

    def chart(self, raw: dict, family: str) -> dict:
        labels = [self.text(x, 28) for x in as_list(raw.get("labels"))[:12]]
        if len(labels) < 2 or (self.ai and not all(labels)):
            raise SpecError("chart: needs 2 or more labels")
        series = []
        for s in as_list(raw.get("series"))[:4]:
            vals = as_list(as_dict(s).get("values"))
            if len(vals) != len(labels):
                raise SpecError("chart: one value for each label")
            nums = []
            for v in vals:
                try:
                    f = float(str(v).replace(",", "").replace("₹", "").replace("%", "").strip())
                except ValueError:
                    raise SpecError("chart: a value is not a number")
                if isinstance(v, bool) or not math.isfinite(f) or abs(f) > 1e15:
                    raise SpecError("chart: a value is not a number")
                if self.ai and round(abs(f), 6) not in self.given:
                    raise SpecError("chart uses a number the text doesn't have")
                nums.append(f)
            series.append({"name": self.text(as_dict(s).get("name"), 32) or f"Series {len(series) + 1}", "values": nums})
        if not series:
            raise SpecError("chart: no values")
        return {"unit": self.text(raw.get("unit"), 16), "labels": labels, "series": series}

    def data(self, family: str, raw: Any) -> dict:
        if not isinstance(raw, dict):
            raise SpecError("not an object")
        out = getattr(self, SHAPE_OF[family])(raw, family)
        n = float(len(out.get("items") or out.get("sides") or out.get("branches") or []))
        return {"title": self.need(raw.get("title"), 90, "title", (n,)), "note": self.maybe(raw.get("note"), 160), **out}


def clean_idea(raw: Any, given: set[float]) -> dict:
    family = as_dict(raw).get("family")
    if family not in SHAPE_OF:
        raise SpecError("unknown family")
    return {"family": family, "shape": SHAPE_OF[family], "data": Cleaner(given).data(family, raw)}


def _num(v: Any, lo: float, hi: float, default: float = 0.0) -> float:
    if isinstance(v, bool) or not isinstance(v, (int, float)) or not math.isfinite(v):
        return default
    return round(max(lo, min(hi, float(v))), 2)


def _hex(v: Any) -> str:
    return v.lower() if isinstance(v, str) and HEX.fullmatch(v) else ""


def clean_visual(raw: Any) -> dict:
    """A visual as the member left it: content, layout, style and their own touches."""
    r = as_dict(raw)
    family = r.get("family")
    if family not in SHAPE_OF:
        raise SpecError("unknown visual")
    out: dict = {"family": family, "shape": SHAPE_OF[family], "data": Cleaner().data(family, r.get("data"))}
    for k in ("layout", "style"):
        v = r.get(k)
        if not isinstance(v, str) or not KEY.fullmatch(v):
            raise SpecError(f"{k} is missing")
        out[k] = v
    for k, allowed in (("mode", ("light", "dark")), ("look", ("tint", "solid", "gradient", "outline")), ("font", ("sans", "serif", "hand")),
                       ("size", ("auto", "wide", "square", "tall"))):
        if r.get(k) in allowed:
            out[k] = r[k]
    if _hex(r.get("bg")):
        out["bg"] = _hex(r["bg"])
    sign = {k: text(as_dict(r.get("sign")).get(k), n) for k, n in (("name", 60), ("title", 80))}
    if any(sign.values()):
        out["sign"] = sign
    colors = {k: _hex(v) for k, v in as_dict(r.get("colors")).items() if re.fullmatch(r"\d{1,2}", str(k)) and _hex(v)}
    if colors:
        out["colors"] = colors
    # Element names have dots in them ("items.0.label"), which Mongo can't take as field names in every version: a list.
    el = []
    for e in as_list(r.get("el"))[:200]:
        e = as_dict(e)
        if not isinstance(e.get("id"), str) or not EL.fullmatch(e["id"]):
            continue
        row: dict = {"id": e["id"]}
        for k, lo, hi in (("dx", -4000, 4000), ("dy", -4000, 4000), ("k", 0.3, 5)):
            if e.get(k) is not None:
                row[k] = _num(e[k], lo, hi, 1.0 if k == "k" else 0.0)
        if _hex(e.get("fill")):
            row["fill"] = _hex(e["fill"])
        if e.get("hide") is True:
            row["hide"] = True
        el.append(row)
    if el:
        out["el"] = el
    extras = []
    for x in as_list(r.get("extras"))[:40]:
        x = as_dict(x)
        if x.get("type") not in ("icon", "text", "rect", "circle", "arrow") or not re.fullmatch(r"[a-z0-9]{1,12}", str(x.get("id") or "")):
            continue
        row = {"id": x["id"], "type": x["type"], "x": _num(x.get("x"), -5000, 5000), "y": _num(x.get("y"), -5000, 5000),
               "w": _num(x.get("w"), -3000, 3000, 60), "h": _num(x.get("h"), -3000, 3000, 60)}
        if x["type"] == "icon":
            row["name"] = Cleaner().icon(x.get("name"))
        if x["type"] == "text":
            row["text"], row["size"] = text(x.get("text"), 200), _num(x.get("size"), 8, 80, 16)
        if _hex(x.get("color")):
            row["color"] = _hex(x["color"])
        extras.append(row)
    if extras:
        out["extras"] = extras
    return out
