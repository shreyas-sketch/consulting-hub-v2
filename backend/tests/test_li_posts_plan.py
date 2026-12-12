"""LinkedIn Posts (a week of 7 value posts with images) and Plan of Action (everything done on the Desk, next steps,
order, PDF; coaches can open it)."""
import io
import zipfile
from datetime import date

import pytest
from conftest import qa_login

import llm
from features import li_posts as lp
from features import plan_action as pa

READINESS = {"scores": {"diagnosis": 7, "offer": 6, "acquisition": 5, "pricing": 4, "delivery": 6, "visibility": 3},
             "potential": 8}


def test_selling_sentences_are_removed():
    t = "Most owners miss this. DM me to fix it. Here is the check.\n\nBook a call today! Run it weekly."
    out = lp.no_selling(t)
    assert "DM me" not in out and "Book a call" not in out
    assert "Most owners miss this." in out and "Here is the check." in out and "Run it weekly." in out
    assert lp.sells("Let's work together") and not lp.sells("Work out each share")


def test_week_starts_on_a_monday():
    from datetime import datetime, timezone
    assert lp.week_start(datetime(2026, 12, 11, 6, tzinfo=timezone.utc)) == date(2026, 12, 14)   # Friday → next Monday
    assert lp.week_start(datetime(2026, 12, 14, 6, tzinfo=timezone.utc)) == date(2026, 12, 14)   # Monday → today


def test_a_week_needs_seven_posts():
    raw = lp.fake_week({}, "owners")
    raw["posts"] = raw["posts"][:6]
    with pytest.raises(llm.LLMError):
        lp.clean_week(raw, date(2026, 12, 14), "x")


def test_week_of_posts(seeded_client):
    c = seeded_client
    qa_login(c)                                                     # a free account, as on the event day
    r0 = c.post("/api/li-posts", json={})                            # no niche and no client: says what to do
    assert r0.status_code == 422 and "Niche Snapshot" in r0.text
    r = c.post("/api/li-posts", json={"target": "owners of mid-sized manufacturers"})
    assert r.status_code == 200, r.text
    w = r.json()
    assert [p["day"] for p in w["posts"]] == ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]
    assert [p["type"] for p in w["posts"]] == ["problem", "myth", "framework", "checklist", "story", "question", "view"]
    assert date.fromisoformat(w["start_date"]).weekday() == 0
    texts = [p["text"] for p in w["posts"]]
    assert len(set(texts)) == 7 or len({p["hook"] for p in w["posts"]}) == 7         # all different
    for p in w["posts"]:
        assert 3 <= len(p["hashtags"]) <= 5 and p["time"] and p["add"] and p["alt"]
        assert not lp.sells(p["text"]) and p["text"].startswith(p["hook"]) and "#" + p["hashtags"][0] in p["text"]
        img = c.get(p["files"]["image"])
        assert img.status_code == 200 and img.headers["content-type"] == "image/png" and img.content[:4] == b"\x89PNG"
        from PIL import Image
        assert Image.open(io.BytesIO(img.content)).size == (1080, 1350)
    wed = w["posts"][2]
    assert wed["format"] == "document" and c.get(wed["files"]["pdf"]).content[:4] == b"%PDF"
    z = zipfile.ZipFile(io.BytesIO(c.get(w["zip"]).content))
    names = z.namelist()
    assert sum(n.endswith(".png") for n in names) == 7 and sum(n.endswith(".pdf") for n in names) == 1 and "Posts.txt" in names

    # edit the words, tick posted, copy
    e = c.patch(f"/api/li-posts/{w['id']}/posts/1", json={"hook": "A new first line", "hashtags": ["#Ops", "MSME", "India"], "posted": True})
    assert e.status_code == 200
    mon = e.json()["posts"][0]
    assert mon["hook"] == "A new first line" and mon["hashtags"] == ["Ops", "MSME", "India"] and mon["posted"] and e.json()["posted"] == 1
    assert c.post(f"/api/li-posts/{w['id']}/posts/1/copied").status_code == 200
    assert c.get("/api/li-posts").json()["week"]["id"] == w["id"]

    # someone else can't see it
    c.post("/api/auth/logout")
    qa_login(c, phone="9876500077")
    assert c.get(w["posts"][0]["files"]["image"]).status_code == 404


def test_free_account_gets_a_week_and_one_redo(seeded_client):
    c = seeded_client
    qa_login(c)
    for _ in range(2):
        assert c.post("/api/li-posts", json={"target": "clinic owners"}).status_code == 200
    assert c.post("/api/li-posts", json={"target": "clinic owners"}).status_code == 402


def test_plan_of_action_with_everything_skipped(seeded_client):
    c = seeded_client
    me = qa_login(c)
    s = c.get("/api/plan-of-action").json()
    assert s["plan"] is None and s["done"] == 0 and len(s["have"]) == 7
    r = c.post("/api/plan-of-action", json={})
    assert r.status_code == 200, r.text
    p = r.json()
    assert all(i["value"] == pa.TODO for i in p["have"])
    assert [x["key"] for x in p["next"]] == pa.PIECE_KEYS
    assert sorted(s["key"] for s in p["steps"]) == sorted(pa.PIECE_KEYS) and [s["n"] for s in p["steps"]] == list(range(1, 9))
    pdf = c.get(p["pdf"])
    assert pdf.status_code == 200 and pdf.content[:4] == b"%PDF" and "Plan of Action" in pdf.headers["content-disposition"]
    assert me["user"]["name"] is not None


def test_plan_of_action_pulls_in_the_day(seeded_client):
    c = seeded_client
    qa_login(c)
    assert c.post("/api/readiness", json=READINESS).status_code == 200
    assert c.post("/api/li-posts", json={"target": "owners of mid-sized manufacturers"}).status_code == 200
    p = c.post("/api/plan-of-action", json={}).json()
    have = {i["key"]: i for i in p["have"]}
    assert have["readiness"]["done"] and have["readiness"]["value"] == "31 / 60"
    assert have["posts"]["done"] and "7 posts" in have["posts"]["value"]
    assert not have["brief"]["done"] and have["brief"]["value"] == pa.TODO


def test_plan_of_action_comes_out_when_the_ai_fails(seeded_client, monkeypatch):
    c = seeded_client
    qa_login(c)

    async def boom(**kw):
        raise llm.LLMError("down")
    monkeypatch.setattr(pa.llm, "complete_json", boom)
    p = c.post("/api/plan-of-action", json={}).json()
    assert p["ai"] is False and len(p["steps"]) == 8 and p["summary"]


def test_coach_and_admin_open_the_plan(seeded_client):
    c = seeded_client
    me = qa_login(c, phone="9876500055")
    uid = me["user"]["id"]
    c.post("/api/plan-of-action", json={})
    assert c.get(f"/api/coach/attendees/{uid}/plan-of-action").status_code == 403       # not a coach
    c.post("/api/auth/logout")
    qa_login(c, role="admin")
    v = c.get(f"/api/coach/attendees/{uid}/plan-of-action")
    assert v.status_code == 200 and v.json()["plan"]["steps"]
    assert c.get(f"/api/coach/attendees/{uid}/plan-of-action.pdf").content[:4] == b"%PDF"
