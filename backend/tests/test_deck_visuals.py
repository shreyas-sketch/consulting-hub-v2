"""Presentation Builder visuals: icons, photos, charts from the member's own numbers, diagrams, rings and arrows,
in the preview layout, the PowerPoint file and the PDF; old decks keep their look."""
import io
import math

import pytest
from conftest import qa_login
from test_decks import TEXT, _files_ok

from features import deck_layout as dl
from features import deck_photos
from features import deck_shapes as ds
from features import decks


@pytest.fixture(autouse=True)
def _all_sources_open(monkeypatch):
    """These tests cover the sources closed for now (notes, case, brief): they still work for decks made before."""
    from features import decks
    monkeypatch.setattr(decks, "OPEN_SOURCES", ("text", "case", "brief", "framework"))


def _types(slide: dict) -> set:
    return {it["t"] for it in slide["items"]}


def test_every_icon_parses_inside_its_box():
    assert len(ds.ICONS) == 64
    for name in ds.ICONS:
        it = ds.icon(name, 10, 20, 24, "#fff")
        x0, y0, x1, y1 = it["bbox"]
        assert 9 <= x0 and x1 <= 35 and 19 <= y0 and y1 <= 45, name
        assert all(c[0] in "MLCZ" for c in it["d"])


def test_rings_stay_on_their_circles():
    for a0, a1 in ((0, 359.99), (0, 30), (90, 300)):
        for c in ds.wedge(100, 100, 50, 40, a0, a1):
            if c[0] != "Z":
                r = math.hypot(c[-2] - 100, c[-1] - 100)
                assert min(abs(r - 50), abs(r - 40), r) < 0.01, (a0, a1, c)


def test_icons_are_picked_from_the_words_without_repeats():
    names = ds.icons_for(["Saves ₹40 lakh a year", "Our team of 12", "Cut wastage", "Weekly review"])
    assert names[0] == "indian-rupee" and names[1] == "users" and len(set(names)) == 4
    assert ds.icons_for(["anything"], ["rocket"]) == ["rocket"]
    assert ds.icons_for(["anything"], ["not-an-icon"])[0] in ds.ICONS


def test_new_text_deck_is_visual(seeded_client):
    c = seeded_client
    qa_login(c, plan="member")
    d = c.post("/api/decks", json={**TEXT, "slides": 14}).json()
    deck = d["deck"]
    assert deck["v"] == 2
    lays = [s["layout"] for s in deck["slides"]]
    assert "chart" in lays and "diagram" in lays
    photos = [s["photo"] for s in deck["slides"] if s["layout"] in ("title", "section", "closing")]
    assert len(photos) == 3 and len(set(photos)) == 3 and set(photos) <= deck_photos.CODES
    bullets = next(s for s in deck["slides"] if s["layout"] == "bullets")
    assert len(bullets["icons"]) == len(bullets["bullets"]) and set(bullets["icons"]) <= set(ds.ICONS)
    assert all(st["icon"] in ds.ICONS for s in deck["slides"] if s["layout"] == "steps" for st in s["steps"])
    chart = next(s for s in deck["slides"] if s["layout"] == "chart")
    nums = decks.material_numbers(TEXT["notes"])
    assert all(p["value"] in nums for p in chart["points"])          # only the member's own figures
    assert dl.clipped(d["layout"]) == []
    kinds = set().union(*(_types(sl) for sl in d["layout"]))
    assert {"path", "image"} <= kinds
    steps_slide = d["layout"][lays.index("steps")]
    assert sum(1 for it in steps_slide["items"] if it["t"] == "tri") >= 2  # arrows join the steps
    prs, pdf = _files_ok(c, d, 14)
    pics = [sh for s in prs.slides for sh in s.shapes if sh.shape_type == 13]          # MSO_SHAPE_TYPE.PICTURE
    assert len(pics) == 3
    xml = b"".join(s._element.xml.encode() for s in prs.slides)
    assert b"custGeom" in xml and b"cubicBezTo" in xml


def test_chart_with_numbers_not_in_the_material_becomes_a_table_to_fill():
    m = {"title": "T", "text": "Wastage is 9% against 5% at good stores.", "presenter": ""}
    raw = {"slides": [
        {"layout": "title", "title": "A deck"},
        {"layout": "chart", "title": "Made-up numbers", "chart": "column", "unit": "%",
         "points": [{"label": "Us", "value": 9}, {"label": "Them", "value": 37}]},
        {"layout": "chart", "title": "Real numbers", "chart": "bar", "unit": "%",
         "points": [{"label": "Us", "value": 9}, {"label": "Good stores", "value": "5%"}]},
        {"layout": "bullets", "title": "Points", "bullets": ["a b c", "d e f", "g h i"]},
        {"layout": "quote", "quote": "Something said"},
        {"layout": "closing", "title": "Next", "action": "Call"}]}
    deck = decks.check_ai(raw, m)
    t = deck["slides"][1]
    assert t["layout"] == "table" and t["rows"] == [["Us", "[add figure]"], ["Them", "[add figure]"]]
    assert deck["slides"][2]["layout"] == "chart" and [p["value"] for p in deck["slides"][2]["points"]] == [9, 5]


@pytest.mark.parametrize("bad", [
    {"points": [{"label": "A", "value": "n/a"}, {"label": "B", "value": 2}]},
    {"points": [{"label": "A", "value": 1}]},
    {"chart": "donut", "points": [{"label": "A", "value": 0}, {"label": "B", "value": 0}]},
])
def test_bad_charts_are_refused(bad):
    with pytest.raises(dl.BadDeck):
        dl.clean_slide({"layout": "chart", "title": "x", **bad}, strict=True)


def test_chart_numbers_read_like_indian_figures():
    assert dl.chart_value(40, "%") == "40%"
    assert dl.chart_value(1250000, "₹") == "12.5 L" and dl.chart_value(123456789, "") == "12.3 cr"
    assert dl.chart_value(12345, "days") == "12,345" and dl.chart_value(7.25, "") == "7.25"


def test_photo_route_and_options(seeded_client):
    c = seeded_client
    r = c.get("/api/decks/photo/ws02")
    assert r.status_code == 200 and r.headers["content-type"] == "image/jpeg" and r.content[:2] == b"\xff\xd8"
    assert c.get("/api/decks/photo/nope").status_code == 404
    opts = c.get("/api/decks/options").json()
    assert len(opts["photos"]) == len(deck_photos.library()) and "portrait" not in str(opts["photos"]).lower()
    assert opts["icons"] == list(ds.ICONS) and {"chart", "diagram"} <= set(opts["layouts"])


def test_member_can_change_photo_chart_and_numbers(seeded_client):
    c = seeded_client
    qa_login(c, plan="member")
    d = c.post("/api/decks", json={**TEXT, "slides": 8}).json()
    slides = d["deck"]["slides"]
    other = next(code for code in sorted(deck_photos.CODES) if code != slides[0]["photo"])
    slides[0]["photo"] = other
    ci = next(i for i, s in enumerate(slides) if s["layout"] == "chart")
    slides[ci]["chart"] = "donut"
    slides[ci]["points"][0]["value"] = 12
    e = c.patch(f"/api/decks/{d['id']}", json={"slides": slides})
    assert e.status_code == 200, e.text
    new = e.json()["deck"]
    assert new["v"] == 2 and new["slides"][0]["photo"] == other and new["slides"][ci]["chart"] == "donut"
    assert new["slides"][ci]["points"][0]["value"] == 12
    slides = new["slides"]
    slides[0]["photo"] = ""                                         # no photo: the plain cover
    slides[ci]["points"][0]["value"] = ""
    r = c.patch(f"/api/decks/{d['id']}", json={"slides": slides})
    assert r.status_code == 400 and "number" in r.json()["detail"]["msg"]
    slides[ci]["points"][0]["value"] = 3
    new = c.patch(f"/api/decks/{d['id']}", json={"slides": slides}).json()
    assert "image" not in _types(new["layout"][0])


def test_old_decks_keep_their_look():
    """A deck made before visuals (no v, no icons, no photos) lays out with no icons, photos, rings or arrows."""
    m = {"source": "text", "title": "T", "audience": "A", "presenter": "", "author": "",
         "data": {"notes": "Wastage is 9% against 5%. Saves ₹40 lakh."}}
    raw = decks.fake_deck(m, 8)
    old = dl.clean_deck({"slides": [s for s in raw["slides"] if s["layout"] not in ("chart", "diagram")][:8]})
    assert "v" not in old
    for sl in dl.layout_deck(old):
        assert not _types(sl) & {"path", "image"}, sl["layout"]


def test_missing_photo_draws_a_plain_panel():
    from features.deck_render import render_pdf, render_pptx
    s = dl.clean_slide({"layout": "title", "title": "A title", "photo": "ws02"})
    sl = [dl.layout_slide(s, v=2)]
    from pptx import Presentation
    prs = Presentation(io.BytesIO(render_pptx(sl, title="t", author="a", notes=[""], photos={})))
    assert not [sh for sh in prs.slides[0].shapes if sh.shape_type == 13]
    assert render_pdf(sl, title="t", author="a", photos={}).startswith(b"%PDF")
