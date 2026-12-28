"""Event day (Admin › Switches › EVENT_DAY, on by default): every account but the team's gets only the one-day event's
tools, whatever its plan, the Presentation Builder and the Website tab included. The rest is closed on the server
(403 event_locked, no upgrade offered) and left out of the menu."""
import pytest
from conftest import qa_login

import plans
from core import flags

EVENT = {"readiness", "start", "frameworks", "linkedin", "li_posts", "brief", "plan_of_action", "practice", "visuals", "presentation", "my_website"}


@pytest.fixture
def event_on(monkeypatch):
    monkeypatch.setenv("EVENT_DAY", "1")
    monkeypatch.delenv("PRESENTATION_FOR_ALL", raising=False)
    monkeypatch.delenv("WEBSITE_FOR_ALL", raising=False)


def test_the_switch_is_on_by_default():
    assert flags.FLAGS["EVENT_DAY"][3] is True


@pytest.mark.parametrize("plan", ["free", "member", "l1", "l2"])
def test_only_the_event_tools_are_open_on_any_plan(client, event_on, plan):
    info = qa_login(client, plan=plan)["plan"]
    open_ = {f for f, ok in info["features"].items() if ok}
    assert open_ == EVENT
    assert info["event_day"] is True
    assert set(info["event_locked"]) == set(plans.FEATURE_MIN) - EVENT
    assert info["team_locked"] == []


def test_closed_tools_answer_event_locked_with_no_upgrade(client, event_on):
    qa_login(client, plan="l2")
    for r in (client.get("/api/docs/list"),
              client.post("/api/support/tickets", json={"subject": "Help with my plan", "text": "Something is wrong today."})):
        assert r.status_code == 403, r.text
        d = r.json()["detail"]
        assert d["code"] == "event_locked" and "plan_needed" not in d


def test_event_tools_still_work(client, event_on):
    qa_login(client, plan="free")
    r = client.post("/api/readiness", json={"scores": {}})
    assert not (r.status_code == 403 and r.json()["detail"]["code"] == "event_locked")
    r = client.put("/api/frameworks/market-fit/response", json={})
    assert r.status_code != 403


def test_a_free_account_can_make_a_deck_and_open_the_website_tab(client, event_on):
    info = qa_login(client, plan="free")["plan"]
    assert info["limits"]["presentation"]["limit"] == plans.LIMITS["presentation"]["member"]
    r = client.post("/api/decks", json={"source": "framework", "id": "market-fit", "slides": 8})
    assert r.status_code == 200, r.text
    assert client.get("/api/my-website").status_code == 200


def test_the_team_is_never_limited(client, event_on):
    info = qa_login(client, role="admin")["plan"]
    assert info["event_day"] is False and info["event_locked"] == []
    assert all(info["features"].values())


def test_off_the_plans_decide_again(client):
    info = qa_login(client, plan="l2")["plan"]
    assert info["event_day"] is False and info["event_locked"] == []
    assert info["features"]["doc_reader"] is True
