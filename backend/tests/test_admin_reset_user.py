"""Admin › Users › Reset this account: everything they made and every count goes, old sessions end and the questionnaire
opens again, on the same account with the same plan, payments and coach. Nobody else is touched; RESET must be typed."""
from conftest import login, qa_login, run
from test_admin_delete_user import SITE
from test_coaching import FULL

import state

SNAP = {"experiences": ["Supply chain"], "industry": "FMCG"}


def _member(client, phone, plan="free"):
    uid = qa_login(client, phone=phone, plan=plan)["user"]["id"]
    assert client.post("/api/start/snapshot", json=SNAP).status_code == 200
    assert client.put("/api/start/goal", json={"monthly_goal_inr": 300000, "fee_inr": 50000}).status_code == 200
    cookies = dict(client.cookies)
    client.cookies.clear()
    return uid, cookies


def _as(client, cookies):
    client.cookies.clear()
    client.cookies.update(cookies)


def test_starting_fresh_removes_the_work_and_keeps_the_account(client):
    uid, theirs = _member(client, "9822300021", plan="member")
    other, others = _member(client, "9822300022")
    _as(client, theirs)
    assert client.post("/api/my-website/build", json=SITE).status_code == 200
    plan = client.get("/api/me/plan").json()["plan"]
    d = state.db()
    site = run(d.hosted_sites.find_one({"user_id": uid}))
    run(d.site_enquiries.insert_one({"id": "e1", "site_id": site["id"], "name": "Lead"}))
    run(d.subscriptions.insert_one({"_id": "sub_old", "user_id": uid, "plan": "member", "status": "cancelled"}))
    run(d.support_tickets.insert_one({"_id": "t1", "user_id": uid, "status": "open"}))
    run(d.users.update_one({"phone": "+919822300021"}, {"$set": {"coach_id": "c1", "coach_calls": {"debrief": {"by": "c1"}}}}))
    run(d.events.insert_one({"_id": "pay", "user_id": uid, "name": "payment_captured"}))
    client.cookies.clear()

    qa_login(client, role="admin")
    url = f"/api/admin/users/{uid}/reset"
    assert client.post(url, json={}).status_code == 422
    assert client.post(url, json={"confirm": "reset"}).status_code == 400
    assert run(d.snapshots.count_documents({"user_id": uid})) == 1                      # nothing gone yet
    assert client.post(url, json={"confirm": "RESET"}).status_code == 200

    for coll in ("snapshots", "goals", "usage", "hosted_sites"):
        assert run(d[coll].count_documents({"$or": [{"user_id": uid}, {"_id": uid}]})) == 0, coll
    assert run(d.site_enquiries.count_documents({"site_id": site["id"]})) == 0
    assert run(d.subscriptions.count_documents({"user_id": uid})) == 1
    assert run(d.support_tickets.count_documents({"user_id": uid})) == 1
    names = {e["name"] for e in run(d.events.find({"user_id": uid}).to_list(100))}
    assert {"payment_captured", "admin_user_reset"} <= names and not names & {"snapshot_run", "goal_saved"}
    row = run(d.users.find_one({"phone": "+919822300021"}))
    assert row["coach_id"] == "c1" and "coach_calls" not in row

    _as(client, theirs)                                                                 # signed out everywhere
    assert client.get("/api/auth/me").status_code == 401
    assert client.post("/api/auth/refresh").status_code == 401
    client.cookies.clear()
    login(client, phone="9822300021", name=None)                                        # same number, same account
    assert client.get("/api/auth/me").json()["user"]["id"] == uid
    assert client.get("/api/me/plan").json()["plan"] == plan == "member"
    assert all(x["used"] == 0 for x in client.get("/api/me/plan").json()["limits"].values())
    q = client.get("/api/questionnaire").json()
    assert q["due"] is True and q["status"] == "not_started" and q["answers"] == {}      # a paid member too, after a reset
    s = client.get("/api/start").json()
    assert s["snapshot"] is None and s["goal"] is None
    assert client.post("/api/start/snapshot", json=SNAP).status_code == 200
    assert client.post("/api/questionnaire/submit", json={"answers": FULL}).status_code == 200
    assert client.get("/api/questionnaire").json()["due"] is False                      # answered once: not asked again
    assert client.post("/api/auth/refresh").status_code == 200
    _as(client, others)                                                                 # nobody else signed out or touched
    assert client.get("/api/start").json()["snapshot"]


def test_who_can_reset_whom(client):
    uid, theirs = _member(client, "9822300031")
    body = {"confirm": "RESET"}
    _as(client, theirs)
    assert client.post(f"/api/admin/users/{uid}/reset", json=body).status_code == 403
    client.cookies.clear()
    assert client.post(f"/api/admin/users/{uid}/reset", json=body).status_code == 401
    admin = qa_login(client, role="admin")["user"]["id"]
    r = client.post(f"/api/admin/users/{admin}/reset", json=body)
    assert r.status_code == 409 and r.json()["detail"]["code"] == "staff"
    assert client.post("/api/admin/users/000000000000000000000000/reset", json=body).status_code == 404
