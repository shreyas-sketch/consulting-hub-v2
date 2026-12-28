"""Practice in Pictures: drawn from saved answers only, open to free accounts on the event day, never blocked by the AI."""
from conftest import qa_login, run

import llm
from features.practice import pictures
from features.visual_docs.spec import clean_visual

SCORES = {"diagnosis": 8, "offer": 4, "acquisition": 2, "pricing": 3, "delivery": 7, "visibility": 5}
SNAP = {"experiences": ["Pricing", "Sales"], "enjoy": [0], "industry": "pharma", "years": 18}


def _fill(c):
    assert c.post("/api/start/snapshot", json=SNAP).status_code == 200
    assert c.post("/api/readiness", json={"scores": SCORES, "potential": 9}).status_code == 200
    assert c.put("/api/start/goal", json={"monthly_goal_inr": 200000, "fee_inr": 50000}).status_code == 200


def test_nothing_saved_says_what_to_do_first(client):
    qa_login(client, plan="free")
    d = client.get("/api/practice").json()
    assert d["pictures"] == [] and [m["key"] for m in d["missing"]] == ["niche", "readiness", "goal"]
    assert client.post("/api/practice/method").json()["detail"]["code"] == "need_niche"


def test_five_pictures_from_their_answers_on_the_event_day(client, monkeypatch):
    monkeypatch.setenv("EVENT_DAY", "1")
    qa_login(client, plan="free")
    _fill(client)
    d = client.get("/api/practice").json()
    assert [p["key"] for p in d["pictures"]] == ["who", "today", "numbers", "method", "bridge"] and d["missing"] == []
    by = {p["key"]: p["visual"] for p in d["pictures"]}
    assert by["today"]["data"]["series"][0]["values"] == [8, 4, 2, 3, 7, 5]
    assert [i["value"] for i in by["numbers"]["data"]["items"]] == ["48", "16", "4"]
    assert "not a promise" in by["numbers"]["data"]["note"]
    assert "4 clients" in by["bridge"]["data"]["after"] and "₹2,00,000" in by["bridge"]["data"]["after"]
    assert [g["key"] for g in d["gaps"]] == ["offer", "clients", "pricing", "visibility"]           # the four lowest
    assert d["program"]["in_program"] is False and d["program"]["label"]
    for p in d["pictures"]:                                      # each one is a visual the Visual Builder could keep
        v = {**p["visual"], "style": "desk"}
        assert clean_visual(v)["data"]["title"] == v["data"]["title"]


def test_missing_answers_leave_pictures_out(client):
    qa_login(client, plan="free")
    client.post("/api/start/snapshot", json=SNAP)
    d = client.get("/api/practice").json()
    assert [p["key"] for p in d["pictures"]] == ["who", "method", "bridge"]
    assert [m["key"] for m in d["missing"]] == ["readiness", "goal"] and len(d["gaps"]) >= 2


def test_the_questionnaire_shapes_the_bridge(client, mdb):
    u = qa_login(client, plan="free")["user"]
    client.post("/api/start/snapshot", json=SNAP)
    run(mdb.questionnaires.insert_one({"_id": u["id"], "answers": {"situation": "job", "experience": "15_25", "salary": "20l_35l", "income_goal": "2l_5l", "have": ["fee"]}}))
    d = client.get("/api/practice").json()
    b = d["pictures"][-1]["visual"]["data"]
    assert b["before"] == "In a full-time job, 15 to 25 years of experience" and b["after"] == "My goal: ₹2 lakh to ₹5 lakh a month"
    assert "pricing" not in [g["key"] for g in d["gaps"]]        # they said they have a fee
    assert "20 lakh to" not in str(d)                            # the salary answer is never shown


def test_method_is_written_once_for_a_niche(client, mdb, monkeypatch):
    qa_login(client, plan="free")
    _fill(client)
    calls = []
    real = llm.complete_json

    async def count(**kw):
        calls.append(kw["task"])
        return await real(**kw)
    monkeypatch.setattr(llm, "complete_json", count)
    a = client.post("/api/practice/method").json()
    assert client.post("/api/practice/method").json() == a and calls == ["practice_method"]
    d = client.get("/api/practice").json()
    assert d["method_ready"] and d["pictures"][3] == a


def test_a_busy_or_wrong_ai_never_blocks_the_show(client, monkeypatch):
    qa_login(client, plan="free")
    _fill(client)

    async def down(**kw):
        raise llm.LLMError("busy")

    async def boast(**kw):
        return {"title": "Grow 300% in 30 Days", "items": [{"label": "Win", "detail": "", "icon": "star"}] * 4}
    for bad in (down, boast):
        monkeypatch.setattr(llm, "complete_json", bad)
        r = client.post("/api/practice/method")
        assert r.status_code == 200 and r.json()["visual"]["data"]["note"].startswith("A starting point")
    assert client.get("/api/practice").json()["method_ready"] is False         # tried again next time


def test_program_button_setting(client):
    qa_login(client, role="admin")
    r = client.post("/api/admin/settings", json={"program_button": {"title": "Join us", "label": "Book a call", "link": "https://example.com/join"}})
    assert r.status_code == 200, r.text
    assert client.post("/api/admin/settings", json={"program_button": {"link": "javascript:alert(1)"}}).status_code == 400
    qa_login(client, plan="free")
    client.post("/api/start/snapshot", json=SNAP)
    assert client.get("/api/practice").json()["program"] == {"in_program": False, "title": "Join us", "label": "Book a call", "link": "https://example.com/join"}
    qa_login(client, plan="l1")
    client.post("/api/start/snapshot", json=SNAP)
    assert client.get("/api/practice").json()["program"] == {"in_program": True}


def test_long_answers_are_cut_at_a_word():
    s = pictures.cut("Family run pharmaceutical distributors " * 5, 60)
    assert len(s) <= 60 and s.endswith("…") and " pharm…" not in s


def test_level_scores_have_no_weakest():
    assert "level" in pictures.today({"scores": {k: 5 for k in SCORES}, "total": 30})["say"]
