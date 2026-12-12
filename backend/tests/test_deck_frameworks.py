"""Presentation Builder, for now: decks only from the three frameworks in Cases. The member picks the framework (and,
when they have both, Akshat's case or their own client); the deck is a client proposal built on their proposal, else
their saved answers, else Akshat's worked case, with the framework's own picture (Venn, donut, compass) drawn exactly
from those answers."""
import pytest
from conftest import qa_login
from test_decks import _files_ok, _texts, _used
from test_frameworks import ALL, OWN, OWN_ANS

from features import deck_layout as dl
from features import decks

VISUAL = {"chart", "diagram", "grid_2x2", "big_number", "steps", "two_column", "table"}


def _proposal(c, key, own=False):
    if own:
        assert c.put(f"/api/frameworks/{key}/own", json={"case": OWN[key], "answers": OWN_ANS[key]}).status_code == 200
        r = c.post(f"/api/frameworks/{key}/own/proposal")
    else:
        assert c.put(f"/api/frameworks/{key}/response", json=ALL[key]).status_code == 200
        r = c.post(f"/api/frameworks/{key}/proposal")
    assert r.status_code == 200, r.text


def _deck(c, key, case="workshop", slides=12, **over):
    return c.post("/api/decks", json={"source": "framework", "id": key, "case": case, "slides": slides, **over})


def _choices(c, key):
    return next(f for f in c.get("/api/decks/sources").json()["frameworks"] if f["key"] == key)["choices"]


def test_sources_list_the_three_frameworks_and_what_each_deck_is_built_on(seeded_client):
    c = seeded_client
    qa_login(c, plan="member")
    src = c.get("/api/decks/sources").json()
    assert [f["key"] for f in src["frameworks"]] == ["market-fit", "concentration-risk", "growth-compass"]
    assert all([(x["case"], x["basis"]) for x in f["choices"]] == [("workshop", "akshat")] for f in src["frameworks"])
    assert src["answers"] == [] and src["briefs"] == [] and c.get("/api/decks/options").json()["sources"] == ["framework"]
    assert c.put("/api/frameworks/growth-compass/response", json=ALL["growth-compass"]).status_code == 200
    assert [x["basis"] for x in _choices(c, "growth-compass")] == ["answers"]
    _proposal(c, "growth-compass")
    _proposal(c, "growth-compass", own=True)
    gc = _choices(c, "growth-compass")
    assert [(x["case"], x["basis"]) for x in gc] == [("workshop", "proposal"), ("own", "proposal")]
    assert gc[1]["client"] and gc[0]["stale"] is False and gc[0]["at"]


def test_a_deck_is_made_without_a_proposal(seeded_client):
    """Nothing done yet: Akshat's worked case. Answers saved, no proposal: the deck writes the story from them."""
    c = seeded_client
    qa_login(c, plan="l1")                     # three decks: more than the ₹1,999 plan's two
    before = _used(c)
    r = _deck(c, "market-fit")
    assert r.status_code == 200, r.text
    venn = r.json()["deck"]["slides"][4]
    assert venn["style"] == "venn" and [i["ok"] for i in venn["items"]] == ["yes", "no", "yes"]      # Akshat: value fails
    assert venn["items"][1]["text"].startswith("Nokia didn't move to touchscreen")                 # his reason, not the question
    assert _used(c) == before + 1
    assert c.put("/api/frameworks/concentration-risk/response", json=ALL["concentration-risk"]).status_code == 200
    d = _deck(c, "concentration-risk").json()
    donut = d["deck"]["slides"][4]
    assert donut["layout"] == "chart" and [x["value"] for x in donut["points"]] == ALL["concentration-risk"]["percents"]
    assert c.get("/api/frameworks/concentration-risk").json()["mine"]["proposal"] is None              # no proposal was made
    gc = _deck(c, "growth-compass").json()["deck"]["slides"][4]
    assert gc["layout"] == "grid_2x2" and gc["cells"][gc["highlight"]]["title"].startswith("Zone 2")   # Akshat's zone


def test_bad_picks_and_closed_sources_give_the_go_back(seeded_client):
    c = seeded_client
    qa_login(c, plan="member")
    before = _used(c)
    assert _deck(c, "not-a-framework").json()["detail"]["code"] == "pick"
    r = _deck(c, "market-fit", case="own")
    assert r.status_code == 400 and r.json()["detail"]["code"] == "no_own_case"
    r = c.post("/api/decks", json={"source": "text", "title": "Old way", "notes": "Wastage is 9% against 4-5% at good stores."})
    assert r.status_code == 400 and r.json()["detail"]["code"] == "source_closed" and _used(c) == before


def test_free_account_still_sees_the_upgrade_first(seeded_client):
    qa_login(seeded_client)
    assert _deck(seeded_client, "market-fit").status_code == 403


@pytest.mark.parametrize("key", ["market-fit", "concentration-risk", "growth-compass"])
def test_deck_tells_the_proposal_with_the_framework_drawn_from_the_answers(seeded_client, key):
    c = seeded_client
    qa_login(c, plan="member")
    _proposal(c, key)
    proposal = c.get(f"/api/frameworks/{key}").json()["mine"]["proposal"]
    r = _deck(c, key)
    assert r.status_code == 200, r.text
    d = r.json()
    slides = d["deck"]["slides"]
    assert len(slides) == 12 and slides[0]["layout"] == "title" and slides[-1]["layout"] == "closing"
    assert d["title"] == proposal["title"][:120] and d["source"] == "framework" and d["ref_id"] == key
    fw_slide = slides[4]
    if key == "market-fit":
        assert fw_slide["layout"] == "diagram" and fw_slide["style"] == "venn"
        verdicts = {i["title"].split(":")[0]: i["ok"] for i in fw_slide["items"]}
        assert verdicts == {c_: ("yes" if v["verdict"] == "works" else "no") for c_, v in
                            zip(["Price", "Value", "Availability"], [ALL[key]["circles"][k] for k in ("price", "value", "availability")])}
    elif key == "concentration-risk":
        assert fw_slide["layout"] == "chart" and fw_slide["chart"] == "donut"
        assert [x["value"] for x in fw_slide["points"]] == ALL[key]["percents"] and fw_slide["highlight"] == 0
        assert "red zone" in fw_slide["note"]
    else:
        assert fw_slide["layout"] == "grid_2x2" and fw_slide["y_axis"] == "Reach" and fw_slide["x_axis"] == "Conversion"
        assert fw_slide["cells"][fw_slide["highlight"]]["title"].startswith("Zone 2")
    assert len({s["layout"] for s in slides} & VISUAL) >= 5                       # a visual deck, not walls of text
    assert sum(s["layout"] in VISUAL for s in slides) >= 8
    assert all(s.get("photo") for s in slides if s["layout"] in ("title", "closing"))
    prs, _pdf = _files_ok(c, d, 12)
    assert proposal["client"].split()[-1] in _texts(prs)
    assert not dl.clipped(d["layout"])


def test_own_client_proposal_and_slide_count(seeded_client):
    c = seeded_client
    qa_login(c, plan="member")
    _proposal(c, "concentration-risk", own=True)
    d = _deck(c, "concentration-risk", case="own", slides=8).json()
    assert len(d["deck"]["slides"]) == 8 and d["ref_id"] == "concentration-risk:own"
    six = _deck(c, "concentration-risk", case="own", slides=6).json()["deck"]["slides"]
    assert len(six) == 6 and "agenda" not in [x["layout"] for x in six] and six[-1]["layout"] == "closing"
    assert any(x["layout"] == "chart" for x in six)
    donut = next(s for s in d["deck"]["slides"] if s["layout"] == "chart")
    assert [x["label"] for x in donut["points"]] == [dl._fit_limit(s["name"], dl.LIMITS["chart_label"], False, "")
                                                    for s in OWN["concentration-risk"]["sources"]]
    assert [x["value"] for x in donut["points"]] == OWN_ANS["concentration-risk"]["percents"]


@pytest.mark.parametrize("theme", ["dark", "light"])
def test_venn_draws_three_circles_gold_for_works_and_stays_in_its_boxes(theme):
    s = decks.framework_slide("market-fit", ALL["market-fit"], {})
    filler = [{"layout": "bullets", "title": f"Point {i}", "bullets": ["a", "b", "c"]} for i in range(3)]
    deck = dl.clean_deck({"slides": [{"layout": "title", "title": "T"}, s, *filler, {"layout": "closing", "title": "C", "action": "Call"}]})
    sl = dl.layout_deck(deck, theme=theme)[1]
    circles = [i for i in sl["items"] if i["t"] == "oval" and i["w"] > 100]
    th = dl.THEMES[theme]
    assert len(circles) == 3
    want = [th["gold"] if v["verdict"] == "works" else th["muted"] for v in
            (ALL["market-fit"]["circles"][k] for k in ("price", "value", "availability"))]
    assert [c_["stroke"] for c_ in circles] == want
    assert all(c_["x"] >= dl.MX - 1 and c_["y"] + c_["h"] <= dl.BODY_BOTTOM + 1 for c_ in circles)
    assert not dl.clipped([sl])
