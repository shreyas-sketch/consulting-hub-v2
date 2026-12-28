"""Texts to begin with, put together from what the member saved (no AI, nothing added), so nobody faces an empty box."""
from __future__ import annotations

from typing import Optional

from ..practice.pictures import DEFAULT_METHOD


def _end(s: str) -> str:
    s = " ".join((s or "").split()).rstrip(" .")
    return f"{s[:1].upper()}{s[1:]}." if s else ""


def starters(o: Optional[dict], method: Optional[dict]) -> list[dict]:
    if not o:
        return []
    steps = [x for x in (method or DEFAULT_METHOD)["items"] if x.get("label")]
    walk = " ".join(_end(f"{n}. {x['label']}: {x['detail'][:1].lower()}{x['detail'][1:]}" if x.get("detail") else f"{n}. {x['label']}") for n, x in enumerate(steps, 1))
    who, problem, result = _end(o.get("who") or ""), _end(o.get("problem") or ""), _end(o.get("result") or "")
    rows = [("offer", "My offer", [_end(o.get("value_prop") or ""), who and f"Who I help: {who}", problem and f"The problem I solve: {problem}", result and f"The result they get: {result}"]),
            ("method", "How I work", [_end(f"How I work with a client on {o['niche']}"), walk]),
            ("problem", "From problem to result", [problem and f"Today: {problem}", result and f"The goal: {result}", f"How we get there: {walk}"])]
    return [{"key": k, "label": name, "text": "\n".join(x for x in parts if x)} for k, name, parts in rows if (k != "problem" or (problem and result))]
