"""The Presentation Builder and the Website tab are opened by the team: closed to every member until an admin opens
them for that person (Admin › Members) or turns on the tool's switch (Admin › Switches). Admins always have them."""
import pytest
from conftest import qa_login, run

import plans
from core import flags


@pytest.fixture(autouse=True)
def _all_sources_open(monkeypatch):
    """These tests cover the sources closed for now (notes, case, brief): they still work for decks made before."""
    from features import decks
    monkeypatch.setattr(decks, "OPEN_SOURCES", ("text", "case", "brief", "framework"))

SITE = {"slug": "rajesh-test", "answers": {"what_you_do": "I help grocery chains cut wastage.", "services": "Review - ₹1 lakh",
                                           "proof": "", "about": "18 years in retail.", "email": "r@example.com",
                                           "phone": "+91 98111 00001", "linkedin": "", "city": "Pune", "booking_url": ""}}
DECK = {"source": "text", "title": "Why Nokia failed", "notes": "Price held. Availability held. Value failed: late to smartphones.",
        "slides": 6}


def test_closed_for_members_even_on_a_paid_plan(client):
    for plan in ("free", "member", "l2"):
        me = qa_login(client, plan=plan)
        info = me["plan"]
        assert info["features"]["presentation"] is False and info["features"]["my_website"] is False
        assert set(info["team_locked"]) == {"presentation", "my_website"}
        r = client.post("/api/decks", json=DECK)
        assert r.status_code == 403 and r.json()["detail"]["code"] == "team_locked"
        assert client.post("/api/my-website/build", json=SITE).status_code == 403
        client.post("/api/auth/logout")


def test_admin_opens_a_tool_for_one_person(client):
    me = qa_login(client)                                            # a free attendee
    uid = me["user"]["id"]
    client.post("/api/auth/logout")
    qa_login(client, role="admin")
    tools = client.get(f"/api/admin/users/{uid}").json()["tools"]
    assert {t["key"]: t["open"] for t in tools} == {"presentation": False, "my_website": False}
    r = client.post(f"/api/admin/users/{uid}/tools", json={"feature": "presentation", "open": True})
    assert r.status_code == 200 and {t["key"]: t["open"] for t in r.json()["tools"]}["presentation"] is True
    client.post(f"/api/admin/users/{uid}/tools", json={"feature": "my_website", "open": True})
    assert client.post(f"/api/admin/users/{uid}/tools", json={"feature": "radar", "open": True}).status_code == 400
    client.post("/api/auth/logout")

    me = qa_login(client)
    assert me["plan"]["features"]["presentation"] and me["plan"]["features"]["my_website"] and me["plan"]["team_locked"] == []
    assert me["plan"]["limits"]["presentation"]["limit"] == plans.LIMITS["presentation"]["member"]   # a free account opened
    assert client.post("/api/decks", json=DECK).status_code == 200
    assert client.post("/api/my-website/build", json=SITE).status_code == 200
    other = qa_login(client, phone="9811100077")                     # nobody else got it
    assert other["plan"]["features"]["presentation"] is False

    client.post("/api/auth/logout")
    qa_login(client, role="admin")
    client.post(f"/api/admin/users/{uid}/tools", json={"feature": "presentation", "open": False})
    client.post("/api/auth/logout")
    qa_login(client)
    assert client.post("/api/decks", json=DECK).status_code == 403


def test_switch_opens_to_every_plan_that_includes_it(client):
    qa_login(client, role="admin")
    assert client.post("/api/decks", json=DECK).status_code == 200      # the team always has it
    run(flags.set_flag(__import__("state").db(), "PRESENTATION_FOR_ALL", True, "test"))
    run(flags.set_flag(__import__("state").db(), "WEBSITE_FOR_ALL", True, "test"))
    try:
        client.post("/api/auth/logout")
        me = qa_login(client)                                         # free: website yes (free tool), deck still a plan
        assert me["plan"]["features"]["my_website"] and not me["plan"]["features"]["presentation"] and me["plan"]["team_locked"] == []
        assert client.post("/api/decks", json=DECK).json()["detail"]["code"] == "locked"     # upgrade, not team lock
        client.post("/api/auth/logout")
        assert qa_login(client, plan="member")["plan"]["features"]["presentation"] is True
    finally:
        run(flags.set_flag(__import__("state").db(), "PRESENTATION_FOR_ALL", None, "test"))
        run(flags.set_flag(__import__("state").db(), "WEBSITE_FOR_ALL", None, "test"))
