"""Coaches: admin adds coaches and assigns attendees; a coach logs in by mobile code and reaches only their own
attendees (questionnaire PDF, activity, call ticks, X-Ray)."""
import io

import pytest
from conftest import login, qa_login, run
from pypdf import PdfReader

import llm

FULL = {
    "situation": "job", "experience": "15_25", "salary": "20l_35l", "industry_role": "Pharma, Sales Head",
    "known_for": "Turning around loss-making branches", "paid_before": "never", "why": "replace_job",
    "income_goal": "1l_2l", "first_client": "3_months", "have": ["proposal", "niche"], "blocker": "get_clients",
}
COACH_A, COACH_B = "9800000101", "9800000102"


def _session(client):
    return dict(client.cookies)


def _use(client, cookies):
    client.cookies.clear()
    client.cookies.update(cookies)


def _pdf_text(data: bytes) -> str:
    return "\n".join(p.extract_text() or "" for p in PdfReader(io.BytesIO(data)).pages)


@pytest.fixture
def world(client):
    """Admin, two coaches and three attendees (Asha answered the questionnaire), each with a saved session."""
    s = {}
    for name, phone in (("asha", "9811100001"), ("ravi", "9811100002"), ("meera", "9811100003")):
        client.cookies.clear()
        s[name] = login(client, phone=phone, name=name.title() + " Rao")["user"]["id"]
        s[name + "_c"] = _session(client)
        if name == "asha":
            assert client.post("/api/questionnaire/submit", json={"answers": FULL}).status_code == 200
            client.post("/api/readiness", json={"scores": {k: 6 for k in ("diagnosis", "offer", "acquisition",
                                                                          "pricing", "delivery", "visibility")},
                                                "potential": 8})
    client.cookies.clear()
    qa_login(client, role="admin")
    s["admin_c"] = _session(client)
    a = client.post("/api/admin/coaches", json={"name": "Coach Anil", "phone": COACH_A})
    b = client.post("/api/admin/coaches", json={"name": "Coach Bina", "phone": "+91 " + COACH_B})
    assert a.status_code == 200 and b.status_code == 200, (a.text, b.text)
    s["coach_a"], s["coach_b"] = a.json()["id"], b.json()["id"]
    r = client.post("/api/admin/coaches/assign", json={"user_ids": [s["asha"], s["ravi"]], "coach_id": s["coach_a"]})
    assert r.json()["assigned"] == 2
    client.post("/api/admin/coaches/assign", json={"user_ids": [s["meera"]], "coach_id": s["coach_b"]})
    for key, phone in (("coach_a_c", COACH_A), ("coach_b_c", COACH_B)):
        client.cookies.clear()
        me = login(client, phone=phone, name=None)
        assert me["user"]["role"] == "coach" and me["is_new"] is False
        s[key] = _session(client)
    return s


def test_admin_adds_coaches_and_rules_on_numbers(client, world):
    _use(client, world["admin_c"])
    d = client.get("/api/admin/coaches").json()
    by = {c["name"]: c for c in d["items"]}
    assert by["Coach Anil"]["attendees"] == 2 and by["Coach Bina"]["attendees"] == 1
    assert by["Coach Bina"]["phone"] == "+91" + COACH_B and by["Coach Anil"]["active"] is True
    assert "4-3-2-1" in d["program_offer"]
    again = client.post("/api/admin/coaches", json={"name": "Anil again", "phone": COACH_A})
    assert again.status_code == 409 and again.json()["detail"]["code"] == "already_coach"
    member = client.post("/api/admin/coaches", json={"name": "Not a coach", "phone": "9811100001"})
    assert member.status_code == 409 and member.json()["detail"]["code"] == "phone_in_use"
    bad = client.post("/api/admin/coaches", json={"name": "Bad", "phone": "12345678901"})
    assert bad.status_code == 422
    _use(client, world["asha_c"])
    assert client.get("/api/admin/coaches").status_code == 403


def test_admin_attendee_list_filters_and_bulk_assign(client, world):
    _use(client, world["admin_c"])
    all_ = client.get("/api/admin/coaches/attendees").json()
    assert all_["total"] == 3                                   # coaches and the admin aren't attendees
    asha = next(x for x in all_["items"] if x["id"] == world["asha"])
    assert asha["coach"]["name"] == "Coach Anil" and asha["questionnaire"] == "submitted"
    assert client.get(f"/api/admin/coaches/attendees?coach={world['coach_a']}").json()["total"] == 2
    assert client.get("/api/admin/coaches/attendees?coach=none").json()["total"] == 0
    assert client.get("/api/admin/coaches/attendees?q=meera").json()["total"] == 1
    # Move Ravi and Meera to Bina in one go, then take Ravi off any coach.
    r = client.post("/api/admin/coaches/assign", json={"user_ids": [world["ravi"], world["meera"]],
                                                       "coach_id": world["coach_b"]})
    assert r.json()["assigned"] == 2
    client.post("/api/admin/coaches/assign", json={"user_ids": [world["ravi"]], "coach_id": None})
    assert [x["id"] for x in client.get("/api/admin/coaches/attendees?coach=none").json()["items"]] == [world["ravi"]]
    # A coach's own id can't be "assigned" as an attendee; an unknown coach is refused.
    assert client.post("/api/admin/coaches/assign", json={"user_ids": [world["coach_b"]],
                                                          "coach_id": world["coach_a"]}).json()["assigned"] == 0
    assert client.post("/api/admin/coaches/assign", json={"user_ids": [world["ravi"]],
                                                          "coach_id": "0" * 24}).status_code == 404


def test_a_coach_sees_only_their_own_attendees(client, world):
    _use(client, world["coach_a_c"])
    me = client.get("/api/auth/me").json()
    assert me["user"]["role"] == "coach"
    assert client.get("/api/questionnaire").json()["due"] is False            # coaches aren't sent to it
    lst = client.get("/api/coach/attendees").json()
    assert {x["id"] for x in lst["items"]} == {world["asha"], world["ravi"]} and lst["coach"]["name"] == "Coach Anil"
    asha = next(x for x in lst["items"] if x["id"] == world["asha"])
    assert asha["questionnaire"] == "submitted" and "Readiness Score" in asha["tools_used"]
    # Someone else's attendee looks like it doesn't exist; asking for another coach's list gives your own.
    assert client.get(f"/api/coach/attendees/{world['meera']}").status_code == 404
    assert client.get(f"/api/coach/attendees/{world['meera']}/questionnaire.pdf").status_code == 404
    assert client.post(f"/api/coach/attendees/{world['meera']}/xray").status_code == 404
    other = client.get(f"/api/coach/attendees?coach_id={world['coach_b']}").json()
    assert {x["id"] for x in other["items"]} == {world["asha"], world["ravi"]}
    # Members can't open the coach area at all.
    _use(client, world["meera_c"])
    assert client.get("/api/coach/attendees").status_code == 403
    assert client.get(f"/api/coach/attendees/{world['meera']}").status_code == 403


def test_attendee_detail_shows_answers_results_and_activity(client, world):
    _use(client, world["coach_a_c"])
    d = client.get(f"/api/coach/attendees/{world['asha']}").json()
    assert d["attendee"]["name"] == "Asha Rao" and d["attendee"]["plan"] == "Free account"
    assert d["questionnaire"]["blocker"] == "I don't know how to get clients"
    assert d["results"]["readiness"]["total"] == 36
    texts = [a["text"] for a in d["activity"]]
    assert "Readiness Score: 36/60" in texts and "Sent the questionnaire" in texts and "Signed up" in texts
    assert not any("props" in t for t in texts)
    assert d["xray"] is None


def test_questionnaire_pdf_downloads(client, world):
    _use(client, world["coach_a_c"])
    r = client.get(f"/api/coach/attendees/{world['asha']}/questionnaire.pdf")
    assert r.status_code == 200 and r.headers["content-type"] == "application/pdf"
    assert "Asha Rao" in r.headers["content-disposition"] and r.content.startswith(b"%PDF")
    t = _pdf_text(r.content)
    assert "Asha Rao" in t and "Coach Anil" in t and "Pharma, Sales Head" in t and "₹1 lakh to ₹2 lakh" in t
    # Not answered yet still downloads, saying so.
    t2 = _pdf_text(client.get(f"/api/coach/attendees/{world['ravi']}/questionnaire.pdf").content)
    assert "Not started" in t2 and "Not answered" in t2


def test_call_ticks(client, world):
    _use(client, world["coach_a_c"])
    r = client.post(f"/api/coach/attendees/{world['asha']}/calls", json={"kind": "debrief", "done": True})
    assert r.json()["calls"]["debrief"] and r.json()["calls"]["followup"] is None
    row = next(x for x in client.get("/api/coach/attendees").json()["items"] if x["id"] == world["asha"])
    assert row["calls"]["debrief"]
    r = client.post(f"/api/coach/attendees/{world['asha']}/calls", json={"kind": "debrief", "done": False})
    assert r.json()["calls"]["debrief"] is None
    assert client.post(f"/api/coach/attendees/{world['asha']}/calls", json={"kind": "lunch", "done": True}).status_code == 422


def test_xray_is_made_from_their_data_and_downloads(client, world, monkeypatch):
    seen = {}
    real = llm.complete_json

    async def spy(**kw):
        seen.update(kw)
        return await real(**kw)

    monkeypatch.setattr(llm, "complete_json", spy)
    _use(client, world["admin_c"])
    assert client.put("/api/admin/coaches/program", json={"program_offer": "short"}).status_code == 400
    client.put("/api/admin/coaches/program", json={"program_offer": "The 4-3-2-1 program with weekly calls with Akshat."})
    _use(client, world["coach_a_c"])
    assert client.get(f"/api/coach/attendees/{world['asha']}/xray").status_code == 404
    r = client.post(f"/api/coach/attendees/{world['asha']}/xray")
    assert r.status_code == 200, r.text
    x = r.json()
    assert x["report"]["headline"] and x["report"]["what_they_will_miss"] and x["report"]["call_opening"]
    assert "weekly calls with Akshat" in seen["prompt"] and "Pharma, Sales Head" in seen["prompt"]
    assert "A clear number of clients I'm aiming for" in x["facts"]["still_missing_from_questionnaire"]
    assert "Readiness Score 36/60" in x["facts"]["results_lines"][0]
    # A double tap doesn't make (and pay for) a second one.
    assert client.post(f"/api/coach/attendees/{world['asha']}/xray").status_code == 429
    assert client.get(f"/api/coach/attendees/{world['asha']}").json()["xray"]["id"] == x["id"]
    row = next(i for i in client.get("/api/coach/attendees").json()["items"] if i["id"] == world["asha"])
    assert row["xray_at"]
    p = client.get(f"/api/coach/attendees/{world['asha']}/xray.pdf")
    assert p.status_code == 200 and p.headers["content-type"] == "application/pdf"
    t = _pdf_text(p.content)
    assert "X-Ray" in t and "Asha Rao" in t and "Their questionnaire" in t and "Readiness Score: 36/60" in t


def test_xray_ai_failure_says_busy_and_keeps_nothing(client, world, mdb, monkeypatch):
    async def broken(**kw):
        raise llm.LLMError("timeout")

    monkeypatch.setattr(llm, "complete_json", broken)
    _use(client, world["coach_a_c"])
    r = client.post(f"/api/coach/attendees/{world['ravi']}/xray")
    assert r.status_code == 503 and r.json()["detail"]["code"] == "ai_busy"
    assert run(mdb.xrays.count_documents({})) == 0


def test_xray_with_missing_parts_is_refused(client, world, monkeypatch):
    async def thin(**kw):
        return {"headline": "Hi", "where_they_are": "", "what_they_will_miss": []}

    monkeypatch.setattr(llm, "complete_json", thin)
    _use(client, world["coach_a_c"])
    assert client.post(f"/api/coach/attendees/{world['ravi']}/xray").status_code == 503


def test_switching_a_coach_off(client, world):
    _use(client, world["admin_c"])
    r = client.patch(f"/api/admin/coaches/{world['coach_b']}", json={"active": False})
    assert r.status_code == 409 and r.json()["detail"]["attendees"] == 1
    client.post("/api/admin/coaches/assign", json={"user_ids": [world["meera"]], "coach_id": None})
    r = client.patch(f"/api/admin/coaches/{world['coach_b']}", json={"active": False, "name": "Bina K"})
    assert r.json()["active"] is False and r.json()["name"] == "Bina K"
    # Nobody can be assigned to a switched-off coach, and their session stops working.
    assert client.post("/api/admin/coaches/assign", json={"user_ids": [world["meera"]],
                                                          "coach_id": world["coach_b"]}).status_code == 409
    _use(client, world["coach_b_c"])
    assert client.get("/api/coach/attendees").status_code == 403
    _use(client, world["admin_c"])
    assert client.patch(f"/api/admin/coaches/{world['coach_b']}", json={"active": True}).json()["active"] is True


def test_admin_can_open_any_attendee_and_any_coach_list(client, world):
    _use(client, world["admin_c"])
    assert client.get(f"/api/coach/attendees/{world['meera']}").status_code == 200
    lst = client.get(f"/api/coach/attendees?coach_id={world['coach_b']}").json()
    assert [x["id"] for x in lst["items"]] == [world["meera"]] and lst["coach"]["name"] == "Coach Bina"
    assert client.get("/api/coach/attendees").json()["total"] == 3          # everyone who has a coach


def test_the_list_shows_cases_proposals_and_who_made_a_plan(client, world):
    _use(client, world["asha_c"])
    r = client.put("/api/frameworks/growth-compass/response", json={"zone": 2, "fix": "offer", "actions": ["One", "Two", "Three"]})
    assert r.status_code == 200, r.text
    assert client.post("/api/frameworks/growth-compass/proposal").status_code == 200
    assert client.post("/api/plan-of-action", json={}).status_code == 200
    _use(client, world["coach_a_c"])
    rows = {x["id"]: x for x in client.get("/api/coach/attendees").json()["items"]}
    asha, ravi = rows[world["asha"]], rows[world["ravi"]]
    assert asha["tools_used"] == ["Readiness Score", "Case: Growth Compass", "Proposal", "Plan of Action"]
    assert asha["tools_total"] == 11 and asha["plan_at"] and asha["last_active"]
    assert ravi["tools_used"] == [] and ravi["plan_at"] is None


def test_the_coach_count_covers_the_same_activities_as_the_admin_page():
    from admin.activity import ACTIVITIES
    from features.coaching.schemas import TOOLS
    want = {f"{evs[0]}:{props['key']}" if props else evs[0] for _, _, group, evs, props in ACTIVITIES if group == "Event day"}
    assert set(TOOLS) == want
