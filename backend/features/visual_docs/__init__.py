"""Visual Builder documents: the member pastes text, picks a passage, and gets a set of ideas to draw it.

    router.py      HTTP only
    service.py     plan checks, metering, the AI call, saving
    repository.py  visual_docs, visual_sets, visual_brands
    prompts.py     the AI's instructions and the deterministic fake
    spec.py        strict checks of every idea (AI) and every saved visual (member)
    export.py      a drawn scene → PowerPoint (native shapes, editable text) or vector PDF
    schemas.py     request bodies and response shapes

The AI writes only content (words, order, icon names, numbers taken from the member's text). All drawing happens in the
app (frontend/src/app/visuals): one set of ideas gives every layout, style and colour with no further AI use.
"""
from .router import router

__all__ = ["router"]
