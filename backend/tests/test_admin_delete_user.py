"""Admin › Members › Delete this account: the person and everything they made go; nobody else's data is touched;
payment records stay; admins, coaches and yourself can't be deleted; DELETE must be typed."""
from conftest import qa_login, run

import state
from billing import l2 as l2_billing

SITE = {"slug": "delete-me-site", "answers": {"what_you_do": "I help grocery chains cut wastage.", "services": "Review - ₹1 lakh",
                                              "proof": "", "about": "18 years in retail.", "email": "r@example.com",
                                              "phone": "+91 98111 00001", "linkedin": "", "city": "Pune", "booking_url": ""}}


def _seed(uid: str, tag: str) -> None:
    d = state.db()

    async def go():
        await d.readiness.insert_one({"user_id": uid, "score": 60, "tag": tag})
        await d.snapshots.insert_one({"user_id": uid, "tag": tag})
        await d.events.insert_one({"user_id": uid, "name": "snapshot_run", "tag": tag})
        await d.goals.insert_one({"_id": uid, "tag": tag})
        await d.questionnaires.insert_one({"_id": uid, "status": "submitted", "tag": tag})
        await d.blobs.insert_one({"user_id": uid, "kind": "logo", "tag": tag})
        await d.subscriptions.insert_one({"_id": f"sub_{tag}", "user_id": uid, "plan": "member", "status": "cancelled"})
    run(go())


def _count(uid: str) -> int:
    d = state.db()

    async def go():
        n = 0
        for c in await d.list_collection_names():
            if c not in ("subscriptions", "billing_events"):
                n += await d[c].count_documents({"$or": [{"user_id": uid}, {"_id": uid}]})
        return n
    return run(go())


def test_admin_deletes_a_person_and_everything_they_made(client):
    me = qa_login(client, phone="9822200011")
    uid = me["user"]["id"]
    assert client.post("/api/my-website/build", json=SITE).status_code == 200
    client.post("/api/auth/logout")
    other = qa_login(client, phone="9822200012")["user"]["id"]
    client.post("/api/auth/logout")
    _seed(uid, "gone")
    _seed(other, "kept")
    site = run(state.db().hosted_sites.find_one({"user_id": uid}))
    run(state.db().site_enquiries.insert_one({"id": "e1", "site_id": site["id"], "name": "Lead"}))
    assert _count(uid) > 5

    qa_login(client, role="admin")
    assert client.post(f"/api/admin/users/{uid}/delete", json={"confirm": "delete"}).status_code == 400
    r = client.post(f"/api/admin/users/{uid}/delete", json={"confirm": "DELETE"})
    assert r.status_code == 200, r.text
    assert r.json()["deleted"] and r.json()["records"] > 5
    assert client.get(f"/api/admin/users/{uid}").status_code == 404
    assert client.post(f"/api/admin/users/{uid}/delete", json={"confirm": "DELETE"}).status_code == 404

    d = state.db()
    assert _count(uid) == 0
    assert run(d.users.find_one({"phone": "9822200011"})) is None
    assert run(d.site_enquiries.count_documents({"site_id": site["id"]})) == 0
    assert run(d.subscriptions.count_documents({"user_id": uid})) == 1          # payment records stay
    assert _count(other) >= 6                                                     # nobody else touched
    assert run(d.goals.find_one({"_id": other}))["tag"] == "kept"
    ev = run(d.events.find_one({"name": "admin_user_deleted"}))
    assert ev and "phone" not in (ev.get("props") or {})
    client.post("/api/auth/logout")

    again = qa_login(client, phone="9822200011")                                 # same number: a fresh start
    assert again["user"]["id"] != uid


def test_deleted_person_is_logged_out(client):
    uid = qa_login(client, phone="9822200021")["user"]["id"]
    cookies = dict(client.cookies)
    client.post("/api/auth/logout")
    qa_login(client, role="admin")
    assert client.post(f"/api/admin/users/{uid}/delete", json={"confirm": "DELETE"}).status_code == 200
    client.cookies.clear()
    for k, v in cookies.items():
        client.cookies.set(k, v)
    assert client.get("/api/auth/me").status_code == 401


def test_admins_coaches_and_self_cannot_be_deleted(client):
    admin = qa_login(client, role="admin")["user"]["id"]
    r = client.post(f"/api/admin/users/{admin}/delete", json={"confirm": "DELETE"})
    assert r.status_code == 400 and r.json()["detail"]["code"] == "self"
    client.post("/api/auth/logout")
    coach = str(run(state.db().users.insert_one({"phone": "9822200031", "name": "Coach", "role": "coach",
                                                  "status": "active"})).inserted_id)
    qa_login(client, role="admin")
    r = client.post(f"/api/admin/users/{coach}/delete", json={"confirm": "DELETE"})
    assert r.status_code == 409 and r.json()["detail"]["code"] == "staff"
    client.post("/api/auth/logout")
    member = qa_login(client, phone="9822200032")["user"]["id"]
    client.post("/api/auth/logout")
    assert client.post(f"/api/admin/users/{member}/delete", json={"confirm": "DELETE"}).status_code == 401
    qa_login(client, phone="9822200033")
    assert client.post(f"/api/admin/users/{member}/delete", json={"confirm": "DELETE"}).status_code == 403


def test_nothing_deleted_when_billing_cannot_be_stopped(client, monkeypatch):
    uid = qa_login(client, phone="9822200041")["user"]["id"]
    client.post("/api/auth/logout")
    run(state.db().subscriptions.insert_one({"_id": "sub_live", "user_id": uid, "plan": "member", "status": "active"}))

    async def refuse(*a, **k):
        return False
    monkeypatch.setattr(l2_billing, "stop_renewal", refuse)
    qa_login(client, role="admin")
    r = client.post(f"/api/admin/users/{uid}/delete", json={"confirm": "DELETE"})
    assert r.status_code == 409 and r.json()["detail"]["code"] == "billing"
    assert client.get(f"/api/admin/users/{uid}").status_code == 200
