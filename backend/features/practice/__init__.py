"""Practice in Pictures: the practice a person built today, drawn for them with nothing to type.

    router.py      HTTP only
    service.py     gathers what they saved; the one AI call ("how I work"), kept once made
    pictures.py    saved answers → five visuals and the gaps between today and their goal (plain rules, no AI)
    repository.py  practice_methods, and reads of what the other tools saved

Four of the five pictures use no AI, so a full room can open this in the same minute.
"""
from .router import router

__all__ = ["router"]
