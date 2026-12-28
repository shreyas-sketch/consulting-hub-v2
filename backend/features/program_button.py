"""The program button that ends an event activity (Practice in Pictures, Visual Builder): the team's words and link from
Admin › Settings, or nothing to sell for someone already in the program."""
from __future__ import annotations

import appsettings
import plans


async def program_for(db, user: dict) -> dict:
    if (await plans.effective_plan(db, user))["plan"] in ("l1", "l2"):
        return {"in_program": True}
    return {"in_program": False, **(await appsettings.get(db))["program_button"]}
