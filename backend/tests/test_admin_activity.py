"""Admin › Activity: participants per activity, who has and hasn't done one, CSV, sign-up window, team excluded."""
from datetime import timedelta

from conftest import login, qa_login, run

from growth import events
from growth.clock import utcnow
from state import db


def _track(name, uid, **props):
    run(events.track(db(), name, user_id=uid, props=props or None))


def _setup(client):
    a = login(client, "9811100101", "Asha")["user"]["id"]
    client.post("/api/auth/logout")
    b = login(client, "9811100102", "Bala")["user"]["id"]
    client.post("/api/auth/logout")
    c = login(client, "9811100103", "Chitra")["user"]["id"]
    client.post("/api/auth/logout")
    _track("readiness_done", a)
    _track("readiness_done", a)                       # twice still counts once
    _track("readiness_done", b)
    _track("framework_saved", a, key="market-fit", correct=True)
    _track("framework_saved", b, key="growth-compass", correct=False)
    _track("plan_of_action_made", a)
    return a, b, c


def _rows(d):
    return {r["key"]: r["users"] for r in d["rows"]}


def test_counts_per_activity(client):
    a, b, c = _setup(client)
    admin = qa_login(client, role="admin")["user"]["id"]
    _track("readiness_done", admin)                   # the team doesn't count
    d = client.get("/api/admin/activity").json()
    assert d["participants"] == 3 and d["did_any"] == 2 and d["did_everything"] == 0
    rows = _rows(d)
    assert rows["readiness"] == 2 and rows["case_market_fit"] == 1 and rows["case_growth"] == 1
    assert rows["case_concentration"] == 0 and rows["plan"] == 1 and rows["li_posts"] == 0
    assert next(r for r in d["rows"] if r["key"] == "readiness")["pct"] == 67
    assert [r["key"] for r in d["rows"]][:3] == ["questionnaire", "readiness", "niche"]


def test_who_has_and_hasnt(client):
    a, b, c = _setup(client)
    qa_login(client, role="admin")
    did = client.get("/api/admin/activity/people", params={"key": "readiness"}).json()
    assert {r["name"] for r in did["items"]} == {"Asha", "Bala"} and all(r["at"] for r in did["items"])
    nope = client.get("/api/admin/activity/people", params={"key": "readiness", "done": "false"}).json()
    assert [r["name"] for r in nope["items"]] == ["Chitra"]
    found = client.get("/api/admin/activity/people", params={"key": "readiness", "q": "bal"}).json()
    assert [r["name"] for r in found["items"]] == ["Bala"]
    assert client.get("/api/admin/activity/people", params={"key": "nope"}).status_code == 400


def test_csv_and_window(client):
    a, b, c = _setup(client)
    run(db().users.update_one({"phone": "+919811100103"}, {"$set": {"created_at": utcnow() - timedelta(days=5)}}))
    qa_login(client, role="admin")
    r = client.get("/api/admin/activity.csv")
    lines = r.text.strip().splitlines()
    assert r.status_code == 200 and lines[0].startswith("Name,Phone,Signed up (IST),Answered the questionnaire,Readiness Score")
    asha = next(x for x in lines if x.startswith("Asha"))
    assert asha.endswith(",3")                        # readiness, market fit, plan of action
    today = (utcnow() + timedelta(hours=5, minutes=30)).date().isoformat()
    d = client.get("/api/admin/activity", params={"start": today, "end": today}).json()
    assert d["participants"] == 2                     # Chitra signed up 5 days ago
    assert client.get("/api/admin/activity", params={"start": today, "end": "2020-01-01"}).status_code == 400


def test_members_cant_see_it(client):
    qa_login(client)
    assert client.get("/api/admin/activity").status_code in (401, 403)


# ---------------------------------------------------------------------------------------------- team viewers ----
def test_team_viewer_sees_activity_only(client):
    a, b, c = _setup(client)
    qa_login(client, role="admin")
    r = client.post("/api/admin/viewers", json={"name": "Neha", "phone": "98111 00200"})
    assert r.status_code == 200 and r.json()["phone"] == "+919811100200" and not r.json()["switched"]
    assert client.post("/api/admin/viewers", json={"name": "Neha", "phone": "9811100200"}).status_code == 409
    vid = r.json()["id"]
    client.post("/api/auth/logout")

    me = login(client, "9811100200", "Neha")             # logs in with an OTP like everyone else
    assert me["user"]["role"] == "viewer"
    assert client.get("/api/admin/activity").json()["participants"] == 3      # the viewer isn't counted
    assert client.get("/api/admin/activity/people", params={"key": "readiness"}).status_code == 200
    assert client.get("/api/admin/activity.csv").status_code == 200
    for path in ("/api/admin/users", "/api/admin/pulse", "/api/admin/viewers", f"/api/admin/users/{a}"):
        assert client.get(path).status_code == 403, path
    assert client.post(f"/api/admin/users/{a}/tools", json={"feature": "presentation", "open": True}).status_code == 403
    client.post("/api/auth/logout")

    qa_login(client, role="admin")
    assert [v["name"] for v in client.get("/api/admin/viewers").json()["items"]] == ["Neha"]
    assert client.delete(f"/api/admin/viewers/{vid}").status_code == 200
    u = run(db().users.find_one({"phone": "+919811100200"}))
    assert u["status"] == "revoked"                       # removed: login refuses revoked accounts
    assert client.get("/api/admin/viewers").json()["items"][0]["active"] is False


def test_member_account_switched_and_given_back(client):
    a, b, c = _setup(client)
    qa_login(client, role="admin")
    r = client.post("/api/admin/viewers", json={"name": "Asha (team)", "phone": "9811100101"})
    assert r.status_code == 200 and r.json()["switched"]
    assert client.get("/api/admin/activity").json()["participants"] == 2
    client.delete(f"/api/admin/viewers/{a}")
    assert client.get("/api/admin/activity").json()["participants"] == 3
    admin_phone = "9000000002"
    assert client.post("/api/admin/viewers", json={"name": "x", "phone": admin_phone}).status_code == 409
