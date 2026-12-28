"""Visual Builder pages: ideas (numbers only from the member's text), saving, import, brand, PowerPoint and PDF, plan and limit."""
import io

import pytest
from conftest import login, qa_login, run
from pptx import Presentation
from pypdf import PdfReader

import llm
from features.visual_docs import prompts
from features.visual_docs.spec import SHAPE_OF, SpecError, clean_idea, clean_visual, given_numbers

TEXT = ("Owner-led businesses stall for four reasons. Every decision waits for the owner. Data sits in notebooks. "
        "Cash is stuck in stock and 90-day credit. There is no second line of managers.")


def _used(c):
    return c.get("/api/me/plan").json()["limits"]["visuals"]["used"]


def _doc(c, text=TEXT):
    r = c.post("/api/visual-docs", json={"title": "Growth", "blocks": [{"id": "p1", "type": "text", "text": text}]})
    assert r.status_code == 200, r.text
    return r.json()


def _visual(**more):
    return {"family": "steps", "layout": "road", "style": "desk", "data": {"title": "T", "items": [{"label": "A", "icon": "users"}, {"label": "B", "icon": "nope"}]}, **more}


def test_ideas_are_varied_kept_and_use_one_visual(seeded_client):
    c = seeded_client
    qa_login(c, plan="member")
    d = _doc(c)
    r = c.post(f"/api/visual-docs/{d['id']}/ideas", json={"block_id": "p1", "text": TEXT})
    assert r.status_code == 200, r.text
    ideas = r.json()["ideas"]
    assert len({i["family"] for i in ideas}) >= 4 and all(i["shape"] == SHAPE_OF[i["family"]] for i in ideas)
    assert _used(c) == 1
    again = c.get(f"/api/visual-docs/{d['id']}").json()          # opening the options again is free
    assert again["sets"][0]["ideas"] == ideas and _used(c) == 1


@pytest.mark.parametrize("want", [f for f in SHAPE_OF if f not in ("chart", "numbers")])
def test_every_kind_can_be_asked_for(want):
    text = "Plan the visit. Call the owner. Write the proposal. Agree the price. Start the work."
    idea = clean_idea(prompts.fake(text, want)["ideas"][0], given_numbers(text))
    assert idea["family"] == want


def test_numbers_come_only_from_the_text(seeded_client, monkeypatch):
    c = seeded_client
    qa_login(c, plan="member")
    d = _doc(c)
    url = f"/api/visual-docs/{d['id']}/ideas"
    r = c.post(url, json={"block_id": "p1", "text": "Sales grew well across every region.", "want": "chart"})
    assert r.status_code == 400 and r.json()["detail"]["code"] == "need_numbers" and _used(c) == 0
    given = given_numbers("Apr 12, May 15 and four reasons, ₹1,250.5 lakh, 90-day")
    assert {12, 15, 4, 1250.5, 90} <= given
    chart = {"family": "chart", "title": "Sales", "labels": ["Apr", "May"], "series": [{"name": "Sales", "values": [12, 15]}]}
    assert clean_idea(chart, given)["data"]["series"][0]["values"] == [12, 15]
    with pytest.raises(SpecError):
        clean_idea({**chart, "series": [{"name": "Sales", "values": [12, 16]}]}, given)
    idea = clean_idea({"family": "list", "title": "Points", "items": [{"label": "One", "detail": "Saves 37% a year", "value": "37%"}, {"label": "Two"}]}, given)
    assert idea["data"]["items"][0]["detail"] == "" and idea["data"]["items"][0]["value"] == ""

    async def liar(**kw):
        return {"ideas": [{**chart, "series": [{"name": "Sales", "values": [999, 15]}]}]}
    monkeypatch.setattr(llm, "complete_json", liar)
    r = c.post(url, json={"block_id": "p1", "text": "Apr 12, May 15 were the sales."})
    assert r.status_code == 503 and r.json()["detail"]["code"] == "ai_busy" and _used(c) == 0


def test_one_bad_idea_does_not_spoil_the_rest(seeded_client, monkeypatch):
    c = seeded_client
    qa_login(c, plan="member")
    d = _doc(c)
    good = {"family": "list", "title": "Good", "items": [{"label": "A", "icon": "users"}, {"label": "B", "icon": "made-up"}]}

    async def mixed(**kw):
        return {"ideas": ["x", None, {"family": "hologram"}, {"family": "flow", "title": "T", "nodes": 3}, {"family": "matrix", "title": "T", "items": [[]]}, good]}
    monkeypatch.setattr(llm, "complete_json", mixed)
    r = c.post(f"/api/visual-docs/{d['id']}/ideas", json={"block_id": "p1", "text": TEXT})
    assert r.status_code == 200, r.text
    assert [i["data"]["title"] for i in r.json()["ideas"]] == ["Good"]
    assert r.json()["ideas"][0]["data"]["items"][1]["icon"] == "circle-check"


def test_save_keeps_the_members_touches_and_nothing_else(seeded_client):
    c = seeded_client
    qa_login(c, plan="member")
    d = _doc(c)
    v = _visual(mode="dark", look="outline", bg="#FFEECC", colors={"0": "#112233", "x": "#112233", "1": "red"}, evil="<script>",
                el=[{"id": "items.0.label", "dx": 12, "dy": 1e9, "k": 2, "fill": "#abcdef"}, {"id": "a b"}],
                extras=[{"id": "x1", "type": "text", "x": 5, "y": 6, "w": 100, "h": 20, "text": "Mine", "size": 900}, {"id": "x2", "type": "iframe"}])
    r = c.put(f"/api/visual-docs/{d['id']}", json={"title": "New", "blocks": [{"id": "p1", "type": "text", "text": "Hi"}, {"id": "v1", "type": "visual", "visual": v, "from": "p1"}]})
    assert r.status_code == 200, r.text
    got = c.get(f"/api/visual-docs/{d['id']}").json()["blocks"][1]["visual"]
    assert got["bg"] == "#ffeecc" and got["colors"] == {"0": "#112233"} and "evil" not in got
    assert got["el"] == [{"id": "items.0.label", "dx": 12, "dy": 4000, "k": 2, "fill": "#abcdef"}]
    assert len(got["extras"]) == 1 and got["extras"][0]["size"] == 80
    assert clean_visual(got) == got                              # saving again changes nothing
    row = c.get("/api/visual-docs").json()["items"][0]
    assert row["title"] == "New" and row["visuals"] == 1 and row["cover"]["layout"] == "road"
    for bad in ({"id": "v1", "type": "visual", "visual": {"family": "zzz"}}, {"id": "P 1", "type": "text"}, {"id": "a", "type": "video"}):
        assert c.put(f"/api/visual-docs/{d['id']}", json={"title": "", "blocks": [bad]}).status_code == 400
    assert c.put(f"/api/visual-docs/{d['id']}", json={"title": "", "blocks": [{"id": "a", "type": "text"}, {"id": "a", "type": "text"}]}).status_code == 400


def test_pages_are_private_and_deleted_with_their_options(seeded_client, mdb):
    c = seeded_client
    qa_login(c, plan="member")
    d = _doc(c)
    url = f"/api/visual-docs/{d['id']}"
    c.post(url + "/ideas", json={"block_id": "p1", "text": TEXT})
    qa_login(c, plan="l1")                                        # another member
    assert c.get(url).status_code == 404 and c.delete(url).status_code == 404
    assert c.put(url, json={"title": "x", "blocks": []}).status_code == 404
    assert c.post(url + "/ideas", json={"block_id": "p1", "text": TEXT}).status_code == 404
    qa_login(c, plan="member")
    assert c.delete(url).json() == {"ok": True} and c.get(url).status_code == 404
    assert run(mdb.visual_sets.count_documents({})) == 0


def test_import_keeps_paragraphs(seeded_client):
    c = seeded_client
    qa_login(c, plan="member")
    r = c.post("/api/visual-docs/import", files={"file": ("My notes.md", b"# Why growth stalls\n\nThe owner decides\neverything alone.\n\n- Cash is stuck in stock\n- No second line of managers", "text/markdown")})
    assert r.status_code == 200, r.text
    texts = [b["text"] for b in r.json()["blocks"]]
    assert texts == ["Why growth stalls", "The owner decides everything alone.", "• Cash is stuck in stock\n• No second line of managers"]
    r = c.post("/api/visual-docs/import", files={"file": ("a.txt", b"First line of the notes here.\nSecond line of the notes here.", "text/plain")})
    assert len(r.json()["blocks"]) == 2
    from docx import Document
    doc, buf = Document(), io.BytesIO()
    for p in ("First paragraph of the report here.", "", "Second paragraph of the report here."):
        doc.add_paragraph(p)
    doc.save(buf)
    r = c.post("/api/visual-docs/import", files={"file": ("r.docx", buf.getvalue(), "application/octet-stream")})
    assert [b["text"][:6] for b in r.json()["blocks"]] == ["First ", "Second"]
    assert c.post("/api/visual-docs/import", files={"file": ("x.exe", b"MZ", "application/octet-stream")}).status_code == 415
    assert _used(c) == 0


def test_brand_style(seeded_client):
    c = seeded_client
    qa_login(c, plan="member")
    assert c.get("/api/visual-docs").json()["brand"] is None
    body = {"name": "Rao Advisory", "colors": ["#0a7c6e", "#f4b400"], "bg": "#ffffff", "font": "serif", "look": "outline"}
    assert c.put("/api/visual-docs/brand", json=body).json() == body
    assert c.get(f"/api/visual-docs/{_doc(c)['id']}").json()["brand"] == body
    assert c.put("/api/visual-docs/brand", json={**body, "colors": ["red"]}).status_code == 422


SCENE = {"w": 800, "h": 450, "bg": "#fbf7ee", "items": [
    {"t": "path", "d": "M10 10L200 10L200 100L10 100Z", "fill": "#1d4ed8", "stroke": "#111111", "sw": 2, "op": 0.5},
    {"t": "path", "d": "M300 50C320 20 360 20 380 50Z", "fill": {"from": "#ff0000", "to": "#00ff00", "angle": 45}, "sw": 0},
    {"t": "path", "d": "M10 200L300 200", "stroke": "#111111", "sw": 3, "dash": True},
    {"t": "path", "d": "M16 7h6v6M22 7l-8.5 8.5-5-5L2 17", "x": 400, "y": 200, "k": 2, "stroke": "#0a7c6e", "sw": 3},
    {"t": "text", "x": 400, "y": 300, "w": 200, "lines": ["Profit grew", "₹40 lakh & more"], "size": 20, "lh": 26, "weight": 700, "font": "serif", "fill": "#222222", "anchor": "middle"}]}


def test_powerpoint_is_native_and_editable(seeded_client):
    c = seeded_client
    qa_login(c, plan="member")
    r = c.post("/api/visual-docs/export", json={"kind": "pptx", "title": "Growth", "scenes": [SCENE, {**SCENE, "bg": None}]})
    assert r.status_code == 200, r.text[:300]
    prs = Presentation(io.BytesIO(r.content))
    assert len(prs.slides) == 2
    shapes = list(prs.slides[0].shapes)
    assert len(shapes) == 5 and not any(s.shape_type == 13 for s in shapes)       # 13 = picture
    assert "₹40 lakh & more" in shapes[4].text_frame.text
    run_ = shapes[4].text_frame.paragraphs[0].runs[0]
    assert run_.font.name == "Newsreader" and run_.font.bold
    xml = shapes[1]._element.xml
    assert shapes[3]._element.xml.count("<a:path ") == 2                          # an icon: one shape, each stroke a path of it
    assert "gradFill" in xml and "custGeom" in xml and "prstDash" in shapes[2]._element.xml and 'alpha val="50000"' in shapes[0]._element.xml
    assert _used(c) == 0


def test_pdf_fonts_have_their_own_names():
    """Two weights under one name are mixed up by PDF readers."""
    from features.visual_docs.export import PDF_FONT, _font, pdfmetrics
    names = [pdfmetrics.getFont(_font(*k)).face.name for k in PDF_FONT]
    assert len(set(names)) == len(PDF_FONT)


def test_pdf_is_vector_with_real_text(seeded_client):
    c = seeded_client
    qa_login(c, plan="member")
    r = c.post("/api/visual-docs/export", json={"kind": "pdf", "title": "Growth", "scenes": [SCENE]})
    assert r.status_code == 200 and r.content[:5] == b"%PDF-"
    page = PdfReader(io.BytesIO(r.content)).pages[0]
    assert "₹40 lakh & more" in page.extract_text() and float(page.mediabox.width) == 600
    hindi = {**SCENE, "items": [{**SCENE["items"][4], "lines": ["विकास"]}]}
    r = c.post("/api/visual-docs/export", json={"kind": "pdf", "scenes": [hindi]})
    assert r.status_code == 400 and r.json()["detail"]["code"] == "glyphs"


@pytest.mark.parametrize("item", [
    {"t": "path", "d": "M0 0<script>", "fill": "#111111"}, {"t": "path", "d": "M0 0L5 5", "fill": "url(#x)"}, {"t": "image", "href": "http://x"},
    {"t": "path", "d": "L5", "fill": "#111111"}, {"t": "path", "d": "M", "fill": "#111111"}])
def test_export_refuses_anything_that_is_not_a_drawing(seeded_client, item):
    c = seeded_client
    qa_login(c, plan="member")
    for kind in ("pptx", "pdf"):
        r = c.post("/api/visual-docs/export", json={"kind": kind, "scenes": [{"w": 100, "h": 100, "items": [item]}]})
        assert r.status_code in (400, 422), (kind, r.status_code)


def test_plan_and_limit(seeded_client, monkeypatch):
    c = seeded_client
    login(c)                                                     # a free account: open, 3 visuals for life
    assert c.get("/api/visual-docs").status_code == 200
    assert c.get("/api/me/plan").json()["limits"]["visuals"] == {"used": 0, "limit": 3, "once": True}
    assert c.post("/api/visual-docs/export", json={"kind": "pdf", "scenes": [SCENE]}).status_code == 200
    qa_login(c, plan="member")
    d = _doc(c)
    url = f"/api/visual-docs/{d['id']}/ideas"

    async def down(**kw):
        raise llm.LLMError("down")
    with monkeypatch.context() as m:
        m.setattr(llm, "complete_json", down)
        assert c.post(url, json={"block_id": "p1", "text": TEXT}).status_code == 503 and _used(c) == 0
    for _ in range(10):
        assert c.post(url, json={"block_id": "p1", "text": TEXT}).status_code == 200
    r = c.post(url, json={"block_id": "p1", "text": TEXT})
    assert r.status_code == 402 and r.json()["detail"]["code"] == "limit"
    assert c.put(f"/api/visual-docs/{d['id']}", json={"title": "Still saves", "blocks": []}).status_code == 200


def test_the_event_start_screen_uses_their_own_answers(client, monkeypatch):
    monkeypatch.setenv("EVENT_DAY", "1")
    qa_login(client, plan="free")
    d = client.get("/api/visual-docs/starters").json()
    assert d["starters"] == [] and d["program"]["in_program"] is False and d["me"]["title"] == ""
    client.post("/api/start/snapshot", json={"experiences": ["Pricing"], "enjoy": [0], "industry": "pharma", "years": 18})
    d = client.get("/api/visual-docs/starters").json()
    assert [s["key"] for s in d["starters"]] == ["offer", "method", "problem"]
    offer = d["starters"][0]["text"]
    assert "Who I help: Owner-led pharma firms" in offer and "None" not in str(d["starters"]) and ".." not in str(d["starters"])
    assert d["me"]["title"] == "Pricing Consultant for Pharma"
    client.post("/api/practice/method")                          # their own steps, once written, are used here too
    assert "Meet the owner" in client.get("/api/visual-docs/starters").json()["starters"][1]["text"]
    page = _doc(client, offer)
    r = client.post(f"/api/visual-docs/{page['id']}/ideas", json={"block_id": "p1", "text": offer, "quick": True})
    assert r.status_code == 200 and r.json()["ideas"]


def test_quick_asks_for_fewer_ideas():
    assert "Give 4 ideas" in prompts.build(TEXT, "", "", "", True) and "Give 6 ideas" in prompts.build(TEXT, "", "", "")
    assert "Give 3 ideas of this kind" in prompts.build(TEXT, "", "", "steps", True)


def test_signature_is_kept_and_cut():
    v = clean_visual(_visual(sign={"name": "Asha Rao", "title": "x" * 200, "phone": "9"}))
    assert v["sign"]["name"] == "Asha Rao" and len(v["sign"]["title"]) <= 80 and set(v["sign"]) == {"name", "title"}
    assert "sign" not in clean_visual(_visual(sign={"name": " "})) and "sign" not in clean_visual(_visual(sign="x"))
